from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.models import Variant, Post, PostVariant, Dictionary, TokenOccurrence
from app.schemas.variants import VariantResponse, VariantDetail, VariantListResponse
from app.schemas.posts import PostResponse, PostListResponse

router = APIRouter(prefix="/variants", tags=["variants"])


@router.get("", response_model=VariantListResponse)
async def list_variants(
    db: AsyncSession = Depends(get_db),
):
    """List all variants with stats."""
    result = await db.execute(
        select(Variant).order_by(Variant.name)
    )
    variants = result.scalars().all()

    return VariantListResponse(
        variants=[VariantResponse.model_validate(v) for v in variants],
        total=len(variants),
    )


@router.get("/{name}", response_model=VariantDetail)
async def get_variant(
    name: str,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed information about a variant."""
    result = await db.execute(
        select(Variant).where(Variant.name == name)
    )
    variant = result.scalar_one_or_none()

    if not variant:
        raise HTTPException(status_code=404, detail=f"Variant '{name}' not found")

    # Get top tokens by frequency
    token_result = await db.execute(
        select(
            TokenOccurrence.token,
            func.count(TokenOccurrence.id).label("count"),
            TokenOccurrence.english_mapping,
        )
        .where(TokenOccurrence.variant == name)
        .group_by(TokenOccurrence.token, TokenOccurrence.english_mapping)
        .order_by(func.count(TokenOccurrence.id).desc())
        .limit(20)
    )
    top_tokens = [
        {
            "token": row[0],
            "count": row[1],
            "english_mapping": row[2],
        }
        for row in token_result.all()
    ]

    # Get recent posts
    posts_result = await db.execute(
        select(Post)
        .join(PostVariant, Post.id == PostVariant.post_id)
        .where(PostVariant.variant == name)
        .order_by(Post.created_at.desc())
        .limit(10)
    )
    recent_posts = [PostResponse.model_validate(p) for p in posts_result.scalars().all()]

    # Refresh stats
    dict_count_result = await db.execute(
        select(func.count(Dictionary.id)).where(Dictionary.variant == name)
    )
    dict_count = dict_count_result.scalar() or 0

    avg_conf_result = await db.execute(
        select(func.avg(Dictionary.confidence)).where(Dictionary.variant == name)
    )
    avg_conf = avg_conf_result.scalar() or 0.0

    return VariantDetail(
        id=variant.id,
        name=variant.name,
        fl_label=variant.fl_label,
        post_count=variant.post_count,
        dictionary_size=dict_count,
        avg_confidence=round(float(avg_conf), 4),
        diacritical_set=variant.diacritical_set,
        notes=variant.notes,
        script=variant.script,
        top_tokens=top_tokens,
        recent_posts=recent_posts,
    )


@router.get("/{name}/posts", response_model=PostListResponse)
async def get_variant_posts(
    name: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Get all posts for a specific variant."""
    # Verify variant exists
    variant_result = await db.execute(
        select(Variant).where(Variant.name == name)
    )
    variant = variant_result.scalar_one_or_none()
    if not variant:
        raise HTTPException(status_code=404, detail=f"Variant '{name}' not found")

    # Count total
    count_result = await db.execute(
        select(func.count(Post.id))
        .join(PostVariant, Post.id == PostVariant.post_id)
        .where(PostVariant.variant == name)
    )
    total = count_result.scalar() or 0

    # Get posts
    posts_result = await db.execute(
        select(Post)
        .join(PostVariant, Post.id == PostVariant.post_id)
        .where(PostVariant.variant == name)
        .order_by(Post.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    posts = posts_result.scalars().all()

    return PostListResponse(
        posts=[PostResponse.model_validate(p) for p in posts],
        total=total,
        skip=skip,
        limit=limit,
    )
