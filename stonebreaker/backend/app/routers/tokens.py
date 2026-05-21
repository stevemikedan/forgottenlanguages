from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.models import TokenOccurrence, Dictionary, Post
from app.schemas.tokens import (
    TokenFrequency, TokenOccurrence as TokenOccurrenceSchema,
    TokenContext, UnmappedToken, TokenCompare,
)
from app.services.dictionary_service import get_token_context

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.get("/frequency/{variant}", response_model=List[TokenFrequency])
async def token_frequency(
    variant: str,
    min_count: int = Query(1, ge=1, description="Minimum occurrence count"),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Get token frequency table for a variant, sorted by count descending."""
    # Get token frequencies
    freq_result = await db.execute(
        select(
            TokenOccurrence.token,
            func.count(TokenOccurrence.id).label("count"),
        )
        .where(TokenOccurrence.variant == variant)
        .group_by(TokenOccurrence.token)
        .having(func.count(TokenOccurrence.id) >= min_count)
        .order_by(func.count(TokenOccurrence.id).desc())
        .limit(limit)
    )
    freq_rows = freq_result.all()

    # Get dictionary mappings for these tokens
    tokens = [row[0] for row in freq_rows]
    dict_result = await db.execute(
        select(Dictionary).where(
            Dictionary.variant == variant,
            Dictionary.conlang.in_(tokens) if tokens else Dictionary.conlang == "",
        )
    )
    dict_map = {e.conlang: e for e in dict_result.scalars().all()}

    return [
        TokenFrequency(
            token=row[0],
            count=row[1],
            mapped=row[0] in dict_map,
            english_mapping=dict_map[row[0]].english if row[0] in dict_map else None,
            mapping_confidence=dict_map[row[0]].confidence if row[0] in dict_map else None,
        )
        for row in freq_rows
    ]


@router.get("/unmapped/{variant}", response_model=List[UnmappedToken])
async def unmapped_tokens(
    variant: str,
    min_count: int = Query(3, ge=1, description="Minimum occurrence count"),
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Get high-frequency unmapped tokens for a variant."""
    # Get all dictionary tokens for this variant
    dict_result = await db.execute(
        select(Dictionary.conlang).where(Dictionary.variant == variant)
    )
    mapped_tokens = set(row[0] for row in dict_result.all())

    # Get token frequencies
    freq_result = await db.execute(
        select(
            TokenOccurrence.token,
            func.count(TokenOccurrence.id).label("count"),
        )
        .where(TokenOccurrence.variant == variant)
        .group_by(TokenOccurrence.token)
        .having(func.count(TokenOccurrence.id) >= min_count)
        .order_by(func.count(TokenOccurrence.id).desc())
        .limit(limit * 3)  # Fetch more to account for filtering
    )
    freq_rows = freq_result.all()

    # Filter out mapped tokens
    unmapped = []
    for row in freq_rows:
        if row[0] not in mapped_tokens:
            # Get sample contexts for this token
            context_result = await db.execute(
                select(
                    TokenOccurrence,
                    Post.title.label("post_title"),
                )
                .join(Post, TokenOccurrence.post_id == Post.id)
                .where(
                    TokenOccurrence.variant == variant,
                    TokenOccurrence.token == row[0],
                )
                .limit(3)
            )
            sample_rows = context_result.all()
            sample_contexts = [
                TokenContext(
                    post_id=sr[0].post_id,
                    post_title=sr[1],
                    section_id=sr[0].section_id,
                    position=sr[0].position,
                    context_before=sr[0].context_before,
                    token_raw=sr[0].token_raw,
                    context_after=sr[0].context_after,
                    english_mapping=sr[0].english_mapping,
                )
                for sr in sample_rows
            ]

            unmapped.append(UnmappedToken(
                token=row[0],
                count=row[1],
                sample_contexts=sample_contexts,
            ))

            if len(unmapped) >= limit:
                break

    return unmapped


@router.get("/compare", response_model=TokenCompare)
async def compare_token(
    token: str = Query(..., description="Token to compare across variants"),
    db: AsyncSession = Depends(get_db),
):
    """Compare a token's usage across all variants."""
    # Get counts per variant
    freq_result = await db.execute(
        select(
            TokenOccurrence.variant,
            func.count(TokenOccurrence.id).label("count"),
        )
        .where(TokenOccurrence.token == token)
        .group_by(TokenOccurrence.variant)
        .order_by(func.count(TokenOccurrence.id).desc())
    )
    variant_counts = {row[0]: row[1] for row in freq_result.all()}

    # Get dictionary mappings per variant
    dict_result = await db.execute(
        select(Dictionary).where(Dictionary.conlang == token)
    )
    dict_entries = dict_result.scalars().all()

    english_mappings = {}
    mapped_in = []
    for entry in dict_entries:
        english_mappings[entry.variant] = entry.english
        mapped_in.append(entry.variant)

    return TokenCompare(
        token=token,
        variants=variant_counts,
        mapped_in=mapped_in,
        english_mappings=english_mappings,
    )


@router.get("/{variant}/{token}", response_model=TokenOccurrenceSchema)
async def get_token_occurrences(
    variant: str,
    token: str,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Get all occurrences of a token with surrounding context."""
    contexts = await get_token_context(variant, token, db, limit=limit)

    if not contexts:
        raise HTTPException(
            status_code=404,
            detail=f"No occurrences of token '{token}' found in variant '{variant}'"
        )

    # Check for dictionary mapping
    dict_result = await db.execute(
        select(Dictionary).where(
            Dictionary.variant == variant,
            Dictionary.conlang == token,
        )
    )
    dict_entry = dict_result.scalar_one_or_none()

    # Get total count
    count_result = await db.execute(
        select(func.count(TokenOccurrence.id)).where(
            TokenOccurrence.variant == variant,
            TokenOccurrence.token == token,
        )
    )
    total_count = count_result.scalar() or 0

    return TokenOccurrenceSchema(
        token=token,
        variant=variant,
        occurrences=[TokenContext(**c) for c in contexts],
        total_count=total_count,
        mapped=dict_entry is not None,
        english_mapping=dict_entry.english if dict_entry else None,
    )
