from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, update as sql_update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.models import Dictionary, DictionaryCandidate, DictionarySource, Variant
from app.schemas.dictionary import (
    DictionaryCreate, DictionaryUpdate, DictionaryResponse,
    DictionaryListResponse, CandidateResponse,
    DictionaryImportEntry, DictionaryImportResponse,
    DictionaryExportEntry,
)
from app.services.dictionary_service import add_or_update_entry

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


@router.get("", response_model=DictionaryListResponse)
async def list_dictionary(
    variant: Optional[str] = Query(None, description="Filter by variant"),
    min_confidence: Optional[float] = Query(None, ge=0, le=1),
    max_confidence: Optional[float] = Query(None, ge=0, le=1),
    signal: Optional[str] = Query(None, description="Filter by signal type"),
    confirmed: Optional[bool] = Query(None, description="Filter by confirmed status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """List dictionary entries with filters."""
    query = select(Dictionary)
    count_query = select(func.count(Dictionary.id))

    conditions = []
    if variant:
        conditions.append(Dictionary.variant == variant)
    if min_confidence is not None:
        conditions.append(Dictionary.confidence >= min_confidence)
    if max_confidence is not None:
        conditions.append(Dictionary.confidence <= max_confidence)
    if signal:
        conditions.append(Dictionary.signal == signal)
    if confirmed is not None:
        conditions.append(Dictionary.confirmed == confirmed)

    if conditions:
        query = query.where(and_(*conditions))
        count_query = count_query.where(and_(*conditions))

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.order_by(Dictionary.confidence.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    entries = result.scalars().all()

    return DictionaryListResponse(
        entries=[DictionaryResponse.model_validate(e) for e in entries],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/export/{variant}", response_model=List[DictionaryExportEntry])
async def export_dictionary(
    variant: str,
    db: AsyncSession = Depends(get_db),
):
    """Export entire dictionary for a variant as JSON."""
    result = await db.execute(
        select(Dictionary)
        .where(Dictionary.variant == variant)
        .order_by(Dictionary.conlang)
    )
    entries = result.scalars().all()

    return [
        DictionaryExportEntry(
            variant=e.variant,
            conlang=e.conlang,
            english=e.english,
            confidence=e.confidence,
            signal=e.signal,
            notes=e.notes,
            confirmed=e.confirmed,
            occurrence_count=e.occurrence_count,
        )
        for e in entries
    ]


@router.get("/candidates/{variant}/{token}", response_model=List[CandidateResponse])
async def get_candidates(
    variant: str,
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Get candidate mappings for a specific token in a variant."""
    result = await db.execute(
        select(DictionaryCandidate).where(
            DictionaryCandidate.variant == variant,
            DictionaryCandidate.conlang == token,
            DictionaryCandidate.rejected == False,
        ).order_by(DictionaryCandidate.confidence.desc())
    )
    candidates = result.scalars().all()

    return [CandidateResponse.model_validate(c) for c in candidates]


@router.get("/{variant}", response_model=DictionaryListResponse)
async def get_variant_dictionary(
    variant: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Get the full dictionary for a specific variant."""
    count_result = await db.execute(
        select(func.count(Dictionary.id)).where(Dictionary.variant == variant)
    )
    total = count_result.scalar() or 0

    result = await db.execute(
        select(Dictionary)
        .where(Dictionary.variant == variant)
        .order_by(Dictionary.confidence.desc())
        .offset(skip)
        .limit(limit)
    )
    entries = result.scalars().all()

    return DictionaryListResponse(
        entries=[DictionaryResponse.model_validate(e) for e in entries],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=DictionaryResponse)
async def create_entry(
    entry: DictionaryCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a new dictionary entry."""
    try:
        result = await add_or_update_entry(
            variant=entry.variant,
            conlang=entry.conlang,
            english=entry.english,
            confidence=entry.confidence,
            signal=entry.signal,
            db=db,
            notes=entry.notes,
            confirmed=entry.confirmed,
        )
        return DictionaryResponse.model_validate(result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{entry_id}", response_model=DictionaryResponse)
async def update_entry(
    entry_id: int,
    update: DictionaryUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update an existing dictionary entry."""
    result = await db.execute(
        select(Dictionary).where(Dictionary.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Dictionary entry not found")

    if update.english is not None:
        entry.english = update.english
    if update.confidence is not None:
        entry.confidence = update.confidence
    if update.signal is not None:
        entry.signal = update.signal
    if update.notes is not None:
        entry.notes = update.notes
    if update.confirmed is not None:
        entry.confirmed = update.confirmed

    entry.updated_at = datetime.utcnow()
    await db.flush()

    return DictionaryResponse.model_validate(entry)


@router.delete("/{entry_id}")
async def delete_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a dictionary entry."""
    result = await db.execute(
        select(Dictionary).where(Dictionary.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Dictionary entry not found")

    await db.delete(entry)
    await db.flush()

    return {"status": "deleted", "id": entry_id}


@router.post("/{entry_id}/confirm", response_model=DictionaryResponse)
async def confirm_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Confirm a dictionary mapping."""
    result = await db.execute(
        select(Dictionary).where(Dictionary.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Dictionary entry not found")

    entry.confirmed = True
    entry.updated_at = datetime.utcnow()
    await db.flush()

    return DictionaryResponse.model_validate(entry)


@router.post("/import", response_model=DictionaryImportResponse)
async def import_dictionary(
    entries: List[DictionaryImportEntry],
    db: AsyncSession = Depends(get_db),
):
    """Bulk import dictionary entries from JSON array."""
    imported = 0
    skipped = 0
    errors = []

    for i, entry_data in enumerate(entries):
        try:
            await add_or_update_entry(
                variant=entry_data.variant,
                conlang=entry_data.conlang,
                english=entry_data.english,
                confidence=entry_data.confidence,
                signal=entry_data.signal,
                db=db,
                notes=entry_data.notes,
                confirmed=entry_data.confirmed,
            )
            imported += 1
        except ValueError as e:
            errors.append(f"Entry {i}: {str(e)}")
            skipped += 1
        except Exception as e:
            errors.append(f"Entry {i} ({entry_data.conlang}): {str(e)}")
            skipped += 1

    # Update variant dictionary sizes
    variants_touched = set(e.variant for e in entries)
    for variant_name in variants_touched:
        count_result = await db.execute(
            select(func.count(Dictionary.id)).where(Dictionary.variant == variant_name)
        )
        count = count_result.scalar() or 0

        avg_result = await db.execute(
            select(func.avg(Dictionary.confidence)).where(Dictionary.variant == variant_name)
        )
        avg = avg_result.scalar() or 0.0

        await db.execute(
            sql_update(Variant).where(Variant.name == variant_name).values(
                dictionary_size=count,
                avg_confidence=round(float(avg), 4),
            )
        )

    return DictionaryImportResponse(
        imported=imported,
        skipped=skipped,
        errors=errors,
    )


@router.post("/accept/{candidate_id}", response_model=DictionaryResponse)
async def accept_candidate(
    candidate_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Accept a candidate mapping and promote it to the dictionary."""
    result = await db.execute(
        select(DictionaryCandidate).where(DictionaryCandidate.id == candidate_id)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if candidate.rejected:
        raise HTTPException(status_code=400, detail="Candidate has been rejected")

    # Promote to dictionary
    entry = await add_or_update_entry(
        variant=candidate.variant,
        conlang=candidate.conlang,
        english=candidate.english,
        confidence=candidate.confidence,
        signal=candidate.signal,
        db=db,
        notes=candidate.notes,
        confirmed=False,
    )

    # Mark candidate as used (not rejected, just consumed)
    candidate.rejected = True
    candidate.notes = (candidate.notes or "") + " [accepted into dictionary]"
    await db.flush()

    return DictionaryResponse.model_validate(entry)
