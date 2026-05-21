from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import Post, PostSection, TokenOccurrence, Dictionary
from app.schemas.schemas import PostOut
from app.services.scraper import (
    fetch_post_urls_from_label,
    fetch_post_urls_from_feed,
    fetch_post_html,
    extract_post_metadata,
)
from app.services.parser import parse_post_html, tokenize_conlang, normalize_token
from datetime import datetime

router = APIRouter()


@router.get("")
def list_posts(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    posts = db.query(Post).order_by(Post.date.desc()).offset(skip).limit(limit).all()
    result = []
    for p in posts:
        total = len(p.sections)
        conlang = sum(1 for s in p.sections if s.section_type == "conlang")
        decoded = sum(1 for s in p.sections if s.section_type == "conlang" and s.decoded_text)
        result.append({
            "id": p.id,
            "url": p.url,
            "title": p.title,
            "date": str(p.date) if p.date else None,
            "author": p.author,
            "labels": p.labels or [],
            "parsed_at": str(p.parsed_at) if p.parsed_at else None,
            "section_count": total,
            "conlang_sections": conlang,
            "decode_progress": decoded / conlang if conlang > 0 else None,
        })
    return result


@router.get("/{post_id}")
def get_post(post_id: int, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return {
        "id": post.id,
        "url": post.url,
        "title": post.title,
        "date": str(post.date) if post.date else None,
        "author": post.author,
        "labels": post.labels or [],
        "parsed_at": str(post.parsed_at) if post.parsed_at else None,
        "sections": [
            {
                "id": s.id,
                "section_order": s.section_order,
                "section_type": s.section_type,
                "raw_text": s.raw_text,
                "decoded_text": s.decoded_text,
                "confidence": s.confidence,
                "notes": s.notes,
            }
            for s in sorted(post.sections, key=lambda x: x.section_order)
        ],
    }


@router.get("/{post_id}/decoded")
def get_decoded_post(post_id: int, db: Session = Depends(get_db)):
    """Return post with dictionary applied to conlang sections."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    # Build dictionary lookup
    dict_entries = db.query(Dictionary).filter(Dictionary.variant == "ladd").all()
    dict_map = {}
    for entry in dict_entries:
        key = normalize_token(entry.conlang)
        if key not in dict_map or entry.confidence > dict_map[key]["confidence"]:
            dict_map[key] = {
                "english": entry.english,
                "confidence": entry.confidence,
                "signal": entry.signal,
                "id": entry.id,
            }

    sections = []
    for section in sorted(post.sections, key=lambda s: s.section_order):
        s_dict = {
            "id": section.id,
            "section_order": section.section_order,
            "section_type": section.section_type,
            "raw_text": section.raw_text,
            "tokens": [],
        }

        if section.section_type == "conlang":
            tokens = tokenize_conlang(section.raw_text)
            decoded_tokens = []
            confidences = []
            for i, tok in enumerate(tokens):
                norm = normalize_token(tok)
                if norm in dict_map:
                    decoded_tokens.append({
                        "original": tok,
                        "decoded": dict_map[norm]["english"],
                        "confidence": dict_map[norm]["confidence"],
                        "signal": dict_map[norm]["signal"],
                        "dict_id": dict_map[norm]["id"],
                        "mapped": True,
                    })
                    confidences.append(dict_map[norm]["confidence"])
                else:
                    decoded_tokens.append({
                        "original": tok,
                        "decoded": None,
                        "confidence": 0,
                        "signal": None,
                        "dict_id": None,
                        "mapped": False,
                    })
            s_dict["tokens"] = decoded_tokens
            s_dict["decoded_text"] = " ".join(
                t["decoded"] if t["mapped"] else t["original"]
                for t in decoded_tokens
            )
            s_dict["confidence"] = (
                sum(confidences) / len(confidences) if confidences else 0
            )
            s_dict["mapped_ratio"] = (
                sum(1 for t in decoded_tokens if t["mapped"]) / len(decoded_tokens)
                if decoded_tokens else 0
            )
        else:
            s_dict["decoded_text"] = section.raw_text

        sections.append(s_dict)

    return {
        "id": post.id,
        "url": post.url,
        "title": post.title,
        "date": str(post.date) if post.date else None,
        "author": post.author,
        "labels": post.labels,
        "sections": sections,
    }


def _ingest_posts(db_url: str):
    """Background task to ingest posts from FL."""
    import asyncio
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session as SyncSession

    eng = create_engine(db_url)
    session = SyncSession(eng)

    async def _run():
        # Label page scraping is more reliable than feed (feed is throttled to ~11)
        posts_data = await fetch_post_urls_from_label(max_pages=25)
        if not posts_data:
            posts_data = await fetch_post_urls_from_feed()

        for post_data in posts_data:
            # Skip if already ingested
            existing = session.query(Post).filter(Post.url == post_data["url"]).first()
            if existing:
                continue

            html = await fetch_post_html(post_data["url"])
            if not html:
                continue

            metadata = extract_post_metadata(html)

            post = Post(
                url=post_data["url"],
                title=post_data.get("title") or metadata.get("title"),
                date=post_data.get("date") or metadata.get("date"),
                author=metadata.get("author"),
                labels=metadata.get("labels", []),
                raw_html=html,
                parsed_at=datetime.utcnow(),
            )
            session.add(post)
            session.flush()

            # Parse sections
            sections_data = parse_post_html(html)
            for s in sections_data:
                section = PostSection(
                    post_id=post.id,
                    section_order=s["section_order"],
                    section_type=s["section_type"],
                    raw_text=s["raw_text"],
                )
                session.add(section)
                session.flush()

                # Index tokens for conlang sections
                if s["section_type"] == "conlang":
                    tokens = tokenize_conlang(s["raw_text"])
                    for pos, tok in enumerate(tokens):
                        norm = normalize_token(tok)
                        if not norm or len(norm) < 2:
                            continue
                        # Build context (±5 tokens)
                        start = max(0, pos - 5)
                        end = min(len(tokens), pos + 6)
                        context = " ".join(tokens[start:end])

                        occurrence = TokenOccurrence(
                            token=norm,
                            variant="ladd",
                            post_id=post.id,
                            section_id=section.id,
                            position=pos,
                            context=context,
                        )
                        session.add(occurrence)

            session.commit()
            print(f"Ingested: {post.title}")

    asyncio.run(_run())
    session.close()


@router.post("/ingest")
def ingest_posts(background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Trigger ingestion of Ladd cryptolect posts from FL blog."""
    from app.database import DATABASE_URL
    background_tasks.add_task(_ingest_posts, DATABASE_URL)
    return {"status": "ingestion_started", "message": "Background ingestion of Ladd cryptolect posts has started."}
