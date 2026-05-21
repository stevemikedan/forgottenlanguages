"""
LLM-powered decode endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from typing import Optional
from app.database import get_db
from app.models.models import Post, PostSection, Dictionary, TokenOccurrence
from app.services.parser import tokenize_conlang, normalize_token
from app.services.llm import gap_fill_decode, stone_match, bulk_propose_mappings, morphological_analysis

router = APIRouter()


# ── Schemas ─────────────────────────────────────────────────────

class GapFillRequest(BaseModel):
    post_id: int
    section_id: Optional[int] = None  # If None, decode all conlang sections


class StoneMatchRequest(BaseModel):
    post_id: int


class BulkProposeRequest(BaseModel):
    min_count: int = 5  # Minimum corpus frequency for tokens to propose
    limit: int = 20     # Max tokens to propose at once


class AcceptMappingRequest(BaseModel):
    conlang: str
    english: str
    confidence: float
    signal: str = "context"
    notes: Optional[str] = None


# ── Helpers ─────────────────────────────────────────────────────

def _build_dict_map(db: Session) -> dict:
    """Build conlang -> english lookup from dictionary."""
    entries = db.query(Dictionary).filter(Dictionary.variant == "ladd").all()
    dmap = {}
    for e in entries:
        key = normalize_token(e.conlang)
        if key not in dmap or e.confidence > dmap[key]["confidence"]:
            dmap[key] = {"english": e.english, "confidence": e.confidence, "signal": e.signal, "id": e.id}
    return dmap


def _decode_section_tokens(raw_text: str, dict_map: dict) -> list[dict]:
    """Tokenize and apply dictionary to a section."""
    tokens = tokenize_conlang(raw_text)
    result = []
    for tok in tokens:
        norm = normalize_token(tok)
        if norm in dict_map:
            result.append({
                "original": tok,
                "decoded": dict_map[norm]["english"],
                "confidence": dict_map[norm]["confidence"],
                "mapped": True,
            })
        else:
            result.append({
                "original": tok,
                "decoded": None,
                "confidence": 0,
                "mapped": False,
            })
    return result


# ── Endpoints ───────────────────────────────────────────────────

@router.post("/gap-fill")
def decode_gap_fill(req: GapFillRequest, db: Session = Depends(get_db)):
    """Use LLM to fill in unknown words in partially decoded sections."""
    post = db.query(Post).filter(Post.id == req.post_id).first()
    if not post:
        raise HTTPException(404, "Post not found")

    dict_map = _build_dict_map(db)

    # Gather English context from the post
    english_sections = [
        s.raw_text for s in post.sections
        if s.section_type in ("english", "bibliography")
    ]
    context_english = " ".join(english_sections)[:1000]

    # Get target sections
    if req.section_id:
        sections = [s for s in post.sections if s.id == req.section_id and s.section_type == "conlang"]
    else:
        sections = [s for s in post.sections if s.section_type == "conlang"]

    if not sections:
        raise HTTPException(400, "No conlang sections found")

    results = []
    for section in sections:
        decoded_tokens = _decode_section_tokens(section.raw_text, dict_map)

        # Skip if fully mapped already
        unmapped = sum(1 for t in decoded_tokens if not t["mapped"] and not _is_punct(t["original"]))
        if unmapped == 0:
            results.append({
                "section_id": section.id,
                "status": "fully_mapped",
                "decoded_text": " ".join(t.get("decoded") or t["original"] for t in decoded_tokens),
                "proposed_mappings": [],
            })
            continue

        try:
            llm_result = gap_fill_decode(
                raw_text=section.raw_text,
                decoded_tokens=decoded_tokens,
                context_english=context_english,
                post_title=post.title or "",
            )
        except Exception as e:
            results.append({
                "section_id": section.id,
                "status": "error",
                "error": str(e),
                "proposed_mappings": [],
            })
            continue

        results.append({
            "section_id": section.id,
            "status": "decoded",
            "full_translation": llm_result.get("full_translation", ""),
            "proposed_mappings": llm_result.get("mappings", []),
        })

    return {"post_id": req.post_id, "results": results}


@router.post("/stone-match")
def decode_stone_match(req: StoneMatchRequest, db: Session = Depends(get_db)):
    """Try to identify the English source text for a post."""
    post = db.query(Post).filter(Post.id == req.post_id).first()
    if not post:
        raise HTTPException(404, "Post not found")

    dict_map = _build_dict_map(db)

    # Build partially decoded paragraphs
    decoded_paragraphs = []
    bibliography = []
    for section in sorted(post.sections, key=lambda s: s.section_order):
        if section.section_type == "conlang":
            tokens = _decode_section_tokens(section.raw_text, dict_map)
            decoded = " ".join(
                f"[{t['decoded']}]" if t["mapped"] else t["original"]
                for t in tokens
            )
            decoded_paragraphs.append(decoded)
        elif section.section_type == "bibliography":
            bibliography.append(section.raw_text)

    if not decoded_paragraphs:
        raise HTTPException(400, "No conlang sections to analyze")

    try:
        result = stone_match(
            decoded_paragraphs=decoded_paragraphs,
            post_title=post.title or "",
            labels=post.labels or [],
            bibliography=bibliography,
        )
    except Exception as e:
        raise HTTPException(500, f"LLM error: {str(e)}")

    return {"post_id": req.post_id, **result}


@router.post("/bulk-propose")
def decode_bulk_propose(req: BulkProposeRequest, db: Session = Depends(get_db)):
    """Propose mappings for the top unmapped high-frequency tokens."""
    dict_map = _build_dict_map(db)
    mapped_tokens = set(dict_map.keys())

    # Get high-frequency unmapped tokens
    freq = db.query(
        TokenOccurrence.token,
        func.count(TokenOccurrence.id).label("c"),
    ).filter(
        TokenOccurrence.variant == "ladd",
    ).group_by(
        TokenOccurrence.token,
    ).having(
        func.count(TokenOccurrence.id) >= req.min_count,
    ).order_by(
        func.count(TokenOccurrence.id).desc()
    ).all()

    # Filter to unmapped, skip punctuation
    unmapped = []
    for token, count in freq:
        if token not in mapped_tokens and not _is_punct(token) and len(token) > 1:
            unmapped.append((token, count))
        if len(unmapped) >= req.limit:
            break

    if not unmapped:
        return {"proposed": [], "message": "No unmapped tokens above frequency threshold"}

    # Gather contexts for each token
    token_contexts = {}
    for token, count in unmapped:
        occs = db.query(TokenOccurrence).filter(
            TokenOccurrence.token == token,
        ).limit(5).all()
        token_contexts[token] = [o.context for o in occs if o.context]

    # Build existing mappings for reference
    existing = {k: v["english"] for k, v in dict_map.items()}

    try:
        proposals = bulk_propose_mappings(token_contexts, existing)
    except Exception as e:
        raise HTTPException(500, f"LLM error: {str(e)}")

    return {
        "proposed": proposals,
        "tokens_analyzed": len(unmapped),
    }


@router.post("/morphology")
def decode_morphology(db: Session = Depends(get_db)):
    """Analyze morphological patterns to derive new mappings from known ones."""
    dict_map = _build_dict_map(db)
    existing = {k: v["english"] for k, v in dict_map.items()}

    # Get a sample of unmapped tokens
    freq = db.query(TokenOccurrence.token).filter(
        TokenOccurrence.variant == "ladd",
    ).group_by(TokenOccurrence.token).having(
        func.count(TokenOccurrence.id) >= 3,
    ).order_by(func.count(TokenOccurrence.id).desc()).limit(200).all()

    unmapped = [t[0] for t in freq if t[0] not in dict_map and not _is_punct(t[0]) and len(t[0]) > 1]

    try:
        result = morphological_analysis(existing, unmapped[:100])
    except Exception as e:
        raise HTTPException(500, f"LLM error: {str(e)}")

    return result


@router.post("/accept")
def accept_mapping(req: AcceptMappingRequest, db: Session = Depends(get_db)):
    """Accept an LLM-proposed mapping into the dictionary."""
    norm = normalize_token(req.conlang)

    existing = db.query(Dictionary).filter(
        Dictionary.variant == "ladd",
        Dictionary.conlang == norm,
        Dictionary.english == req.english.lower().strip(),
    ).first()

    if existing:
        existing.confidence = max(existing.confidence, req.confidence)
        if req.notes:
            existing.notes = req.notes
        db.commit()
        return {"status": "updated", "id": existing.id}

    entry = Dictionary(
        variant="ladd",
        conlang=norm,
        english=req.english.lower().strip(),
        confidence=req.confidence,
        signal=req.signal,
        notes=req.notes or "LLM-proposed",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"status": "created", "id": entry.id}


def _is_punct(s: str) -> bool:
    import re
    return bool(re.match(r'^[^\w]+$', s))
