import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import get_db
from app.models.models import Dictionary, DictionarySource
from app.schemas.schemas import DictEntryOut, DictEntryCreate, DictEntryUpdate, DictImportRequest
from app.services.parser import normalize_token
from datetime import datetime

router = APIRouter()


@router.get("", response_model=list[DictEntryOut])
def list_dictionary(
    variant: str = "ladd",
    min_confidence: float = 0.0,
    signal: str = None,
    search: str = None,
    skip: int = 0,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    q = db.query(Dictionary).filter(Dictionary.variant == variant)

    if min_confidence > 0:
        q = q.filter(Dictionary.confidence >= min_confidence)
    if signal:
        q = q.filter(Dictionary.signal == signal)
    if search:
        term = f"%{search}%"
        q = q.filter(or_(
            Dictionary.conlang.ilike(term),
            Dictionary.english.ilike(term),
        ))

    q = q.order_by(Dictionary.confidence.desc())
    return q.offset(skip).limit(limit).all()


@router.post("", response_model=DictEntryOut)
def create_or_update_entry(entry: DictEntryCreate, db: Session = Depends(get_db)):
    norm = normalize_token(entry.conlang)

    # Check for existing entry with same conlang+english
    existing = db.query(Dictionary).filter(
        Dictionary.variant == entry.variant,
        Dictionary.conlang == norm,
        Dictionary.english == entry.english.lower().strip(),
    ).first()

    if existing:
        # Update confidence (increase if same mapping confirmed again)
        existing.confidence = min(1.0, max(existing.confidence, entry.confidence))
        if entry.signal:
            existing.signal = entry.signal
        if entry.notes:
            existing.notes = entry.notes
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing

    new_entry = Dictionary(
        variant=entry.variant,
        conlang=norm,
        english=entry.english.lower().strip(),
        confidence=entry.confidence,
        signal=entry.signal,
        notes=entry.notes,
    )
    db.add(new_entry)
    db.commit()
    db.refresh(new_entry)
    return new_entry


@router.put("/{entry_id}", response_model=DictEntryOut)
def update_entry(entry_id: int, update: DictEntryUpdate, db: Session = Depends(get_db)):
    entry = db.query(Dictionary).filter(Dictionary.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Dictionary entry not found")

    if update.english is not None:
        entry.english = update.english.lower().strip()
    if update.confidence is not None:
        entry.confidence = update.confidence
    if update.signal is not None:
        entry.signal = update.signal
    if update.notes is not None:
        entry.notes = update.notes

    entry.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/{entry_id}")
def delete_entry(entry_id: int, db: Session = Depends(get_db)):
    entry = db.query(Dictionary).filter(Dictionary.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Dictionary entry not found")
    db.delete(entry)
    db.commit()
    return {"status": "deleted"}


@router.get("/export")
def export_dictionary(
    variant: str = "ladd",
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
):
    entries = db.query(Dictionary).filter(Dictionary.variant == variant).order_by(Dictionary.confidence.desc()).all()

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["conlang", "english", "confidence", "signal", "notes"])
        for e in entries:
            writer.writerow([e.conlang, e.english, e.confidence, e.signal, e.notes or ""])
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=stonebreaker_{variant}_dictionary.csv"},
        )

    data = [
        {
            "conlang": e.conlang,
            "english": e.english,
            "confidence": e.confidence,
            "signal": e.signal,
            "notes": e.notes,
        }
        for e in entries
    ]
    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=stonebreaker_{variant}_dictionary.json"},
    )


@router.post("/import")
def import_dictionary(req: DictImportRequest, db: Session = Depends(get_db)):
    imported = 0
    updated = 0

    for entry in req.entries:
        norm = normalize_token(entry.conlang)
        existing = db.query(Dictionary).filter(
            Dictionary.variant == req.variant,
            Dictionary.conlang == norm,
            Dictionary.english == entry.english.lower().strip(),
        ).first()

        if existing:
            if entry.confidence > existing.confidence:
                existing.confidence = entry.confidence
                existing.signal = entry.signal
                if entry.notes:
                    existing.notes = entry.notes
                existing.updated_at = datetime.utcnow()
                updated += 1
        else:
            new_entry = Dictionary(
                variant=req.variant,
                conlang=norm,
                english=entry.english.lower().strip(),
                confidence=entry.confidence,
                signal=entry.signal,
                notes=entry.notes,
            )
            db.add(new_entry)
            imported += 1

    db.commit()
    return {"imported": imported, "updated": updated, "total": imported + updated}
