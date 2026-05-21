import datetime as dt
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Post, PostSection, PostVariant, TokenOccurrence, Variant
from app.schemas.posts import (
    PostResponse, PostDetail, PostListResponse, SectionResponse,
    SectionNote, PostDecodedResponse, DecodedSectionResponse,
    TokenDetail, TokenMapEntry,
    IngestRequest, IngestResponse,
)
from app.services.ingestion import (
    scrape_variant_posts, ingest_post, apply_dictionary_to_post,
    tokenize_section,
)
from app.services.dictionary_service import apply_dictionary_to_section
from app.config import get_settings

router = APIRouter(prefix="/posts", tags=["posts"])
settings = get_settings()


@router.get("", response_model=PostListResponse)
async def list_posts(
    variant: Optional[str] = Query(None, description="Filter by variant name"),
    date_from: Optional[dt.date] = Query(None, description="Filter posts from this date"),
    date_to: Optional[dt.date] = Query(None, description="Filter posts to this date"),
    min_progress: Optional[float] = Query(None, ge=0, le=1, description="Minimum decode progress"),
    max_progress: Optional[float] = Query(None, ge=0, le=1, description="Maximum decode progress"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List posts with optional filters and pagination."""
    query = select(Post)
    count_query = select(func.count(Post.id))

    # Apply filters
    conditions = []

    if variant:
        # Join with post_variants to filter by variant
        query = query.join(PostVariant, Post.id == PostVariant.post_id)
        count_query = count_query.join(PostVariant, Post.id == PostVariant.post_id)
        conditions.append(PostVariant.variant == variant)

    if date_from:
        conditions.append(Post.date >= date_from)
    if date_to:
        conditions.append(Post.date <= date_to)
    if min_progress is not None:
        conditions.append(Post.decode_progress >= min_progress)
    if max_progress is not None:
        conditions.append(Post.decode_progress <= max_progress)

    if conditions:
        query = query.where(and_(*conditions))
        count_query = count_query.where(and_(*conditions))

    # Get total count
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Get paginated results
    query = query.order_by(Post.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    posts = result.scalars().all()

    return PostListResponse(
        posts=[PostResponse.model_validate(p) for p in posts],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{post_id}", response_model=PostDetail)
async def get_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a single post with all its sections."""
    result = await db.execute(
        select(Post)
        .options(
            selectinload(Post.sections),
            selectinload(Post.variants),
        )
        .where(Post.id == post_id)
    )
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return PostDetail(
        id=post.id,
        url=post.url,
        title=post.title,
        date=post.date,
        author=post.author,
        labels=post.labels,
        parsed_at=post.parsed_at,
        decode_progress=post.decode_progress,
        has_citations=post.has_citations,
        detected_variant=post.detected_variant,
        created_at=post.created_at,
        sections=[SectionResponse.model_validate(s) for s in post.sections],
        variants=[v.variant for v in post.variants],
    )


@router.get("/{post_id}/decoded", response_model=PostDecodedResponse)
async def get_decoded_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get post with dictionary applied to all conlang sections."""
    result = await db.execute(
        select(Post)
        .options(
            selectinload(Post.sections),
            selectinload(Post.variants),
        )
        .where(Post.id == post_id)
    )
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    # Determine the variant(s) for this post
    variant_names = [v.variant for v in post.variants]
    default_variant = variant_names[0] if variant_names else None

    decoded_sections = []
    post_token_map: dict[str, TokenMapEntry] = {}

    for section in post.sections:
        if section.section_type == "conlang" and default_variant:
            variant = section.variant or default_variant
            decode_result = await apply_dictionary_to_section(section, variant, db)

            # Build per-section token details
            section_tokens = [
                TokenDetail(**td) for td in decode_result["tokens"]
            ]

            # Collect dict_entries into post-level token_map
            for conlang, entry in decode_result["dict_entries"].items():
                if conlang not in post_token_map:
                    post_token_map[conlang] = TokenMapEntry(
                        english=entry.english,
                        confidence=entry.confidence,
                        signal_type=entry.signal,
                        id=entry.id,
                    )

            decoded_sections.append(DecodedSectionResponse(
                id=section.id,
                section_order=section.section_order,
                section_type=section.section_type,
                variant=variant,
                raw_text=section.raw_text,
                decoded_text=decode_result["decoded_text"],
                ai_approximation=section.ai_approximation,
                confidence=section.confidence,
                mapped_count=decode_result["mapped_count"],
                total_tokens=decode_result["total_tokens"],
                tokens=section_tokens,
                gloss_text=decode_result["gloss_text"],
            ))
        else:
            decoded_sections.append(DecodedSectionResponse(
                id=section.id,
                section_order=section.section_order,
                section_type=section.section_type,
                variant=section.variant,
                raw_text=section.raw_text,
                decoded_text=section.decoded_text or section.raw_text,
                ai_approximation=section.ai_approximation,
                confidence=section.confidence,
            ))

    return PostDecodedResponse(
        id=post.id,
        url=post.url,
        title=post.title,
        decode_progress=post.decode_progress,
        sections=decoded_sections,
        token_map=post_token_map,
    )


@router.post("/ingest", response_model=IngestResponse)
async def ingest_posts(
    request: IngestRequest,
    db: AsyncSession = Depends(get_db),
):
    """Trigger ingestion of posts from the FL blog."""
    errors = []
    posts_ingested = 0

    if request.variant_label == "all":
        # Get all registered variants
        variants_result = await db.execute(select(Variant))
        variants = variants_result.scalars().all()
        variant_labels = [v.fl_label for v in variants]
    else:
        variant_labels = [request.variant_label]

    for label in variant_labels:
        try:
            scraped = await scrape_variant_posts(
                label,
                settings.FL_BASE_URL,
                max_posts=request.max_posts,
            )

            for url, html in scraped:
                try:
                    post = await ingest_post(url, html, db)
                    if post:
                        posts_ingested += 1
                except Exception as e:
                    errors.append(f"Error ingesting {url}: {str(e)}")

        except Exception as e:
            errors.append(f"Error scraping label '{label}': {str(e)}")

    status = "completed" if not errors else "completed_with_errors"
    message = f"Ingested {posts_ingested} posts from {len(variant_labels)} variant(s)"
    if errors:
        message += f" with {len(errors)} error(s)"

    return IngestResponse(
        status=status,
        message=message,
        posts_ingested=posts_ingested,
        errors=errors,
    )


@router.post("/{post_id}/sections/{section_id}/note", response_model=SectionResponse)
async def add_section_note(
    post_id: int,
    section_id: int,
    note: SectionNote,
    db: AsyncSession = Depends(get_db),
):
    """Add or update a note/approximation on a section."""
    result = await db.execute(
        select(PostSection).where(
            PostSection.id == section_id,
            PostSection.post_id == post_id,
        )
    )
    section = result.scalar_one_or_none()

    if not section:
        raise HTTPException(status_code=404, detail="Section not found")

    if note.notes is not None:
        section.notes = note.notes
    if note.ai_approximation is not None:
        section.ai_approximation = note.ai_approximation
    if note.confidence is not None:
        section.confidence = note.confidence

    await db.flush()
    return SectionResponse.model_validate(section)
