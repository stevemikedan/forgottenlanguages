from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, update as sql_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.models import Stone, StoneMatch, Post
from app.schemas.stones import (
    StoneCreate, StoneResponse, StoneDetailResponse,
    StoneMatch as StoneMatchSchema, StoneStatusUpdate,
    StoneSearchRequest, StoneSearchResponse,
)

router = APIRouter(prefix="/stones", tags=["stones"])


@router.post("/search", response_model=StoneSearchResponse)
async def search_stones(
    request: StoneSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger a stone search.
    This is a stub for Phase 5 - will eventually integrate with
    academic search APIs and Rosetta Stone matching algorithms.
    """
    # TODO: Phase 5 - Implement actual stone search
    # Will involve:
    # 1. Searching academic databases (Google Scholar, arxiv, etc.)
    # 2. Fetching FL research reports
    # 3. Running alignment algorithms against post content
    # 4. Scoring matches based on vocabulary overlap

    return StoneSearchResponse(
        status="stub",
        message="Stone search is planned for Phase 5. "
                "Currently, stones must be added manually via POST /api/stones. "
                "Use the query, post_id, or variant parameters to guide future searches.",
        results=[],
    )


@router.get("", response_model=List[StoneResponse])
async def list_stones(
    status: Optional[str] = Query(None, description="Filter by status"),
    source_type: Optional[str] = Query(None, description="Filter by source type"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List all stones with optional filters."""
    query = select(Stone)

    if status:
        query = query.where(Stone.status == status)
    if source_type:
        query = query.where(Stone.source_type == source_type)

    query = query.order_by(Stone.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    stones = result.scalars().all()

    return [StoneResponse.model_validate(s) for s in stones]


@router.get("/matches/{post_id}", response_model=List[StoneMatchSchema])
async def get_post_matches(
    post_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get all stone matches for a specific post."""
    # Verify post exists
    post_result = await db.execute(
        select(Post).where(Post.id == post_id)
    )
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    result = await db.execute(
        select(StoneMatch)
        .where(StoneMatch.post_id == post_id)
        .order_by(StoneMatch.match_confidence.desc())
    )
    matches = result.scalars().all()

    return [StoneMatchSchema.model_validate(m) for m in matches]


@router.get("/{stone_id}", response_model=StoneDetailResponse)
async def get_stone(
    stone_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed information about a stone."""
    result = await db.execute(
        select(Stone).where(Stone.id == stone_id)
    )
    stone = result.scalar_one_or_none()

    if not stone:
        raise HTTPException(status_code=404, detail="Stone not found")

    # Get matches
    matches_result = await db.execute(
        select(StoneMatch).where(StoneMatch.stone_id == stone_id)
        .order_by(StoneMatch.match_confidence.desc())
    )
    matches = matches_result.scalars().all()

    return StoneDetailResponse(
        id=stone.id,
        title=stone.title,
        authors=stone.authors,
        year=stone.year,
        source_type=stone.source_type,
        external_url=stone.external_url,
        full_text=stone.full_text,
        status=stone.status,
        notes=stone.notes,
        created_at=stone.created_at,
        matches=[StoneMatchSchema.model_validate(m) for m in matches],
    )


@router.post("", response_model=StoneResponse)
async def create_stone(
    stone_data: StoneCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a new stone candidate."""
    valid_source_types = {"paper", "book", "chapter", "report", "fl_report", "other", None}
    if stone_data.source_type and stone_data.source_type not in valid_source_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid source_type. Must be one of: {valid_source_types - {None}}"
        )

    valid_statuses = {"candidate", "confirmed", "rejected", "partial"}
    if stone_data.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {valid_statuses}"
        )

    stone = Stone(
        title=stone_data.title,
        authors=stone_data.authors,
        year=stone_data.year,
        source_type=stone_data.source_type,
        external_url=stone_data.external_url,
        full_text=stone_data.full_text,
        status=stone_data.status,
        notes=stone_data.notes,
    )
    db.add(stone)
    await db.flush()

    return StoneResponse.model_validate(stone)


@router.put("/{stone_id}/status", response_model=StoneResponse)
async def update_stone_status(
    stone_id: int,
    status_update: StoneStatusUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update the status of a stone."""
    valid_statuses = {"candidate", "confirmed", "rejected", "partial"}
    if status_update.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {valid_statuses}"
        )

    result = await db.execute(
        select(Stone).where(Stone.id == stone_id)
    )
    stone = result.scalar_one_or_none()

    if not stone:
        raise HTTPException(status_code=404, detail="Stone not found")

    stone.status = status_update.status
    if status_update.notes is not None:
        stone.notes = status_update.notes

    await db.flush()
    return StoneResponse.model_validate(stone)
