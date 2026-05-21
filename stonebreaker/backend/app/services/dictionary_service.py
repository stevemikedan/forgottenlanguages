import re
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import select, func, update, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Dictionary, DictionaryCandidate, DictionarySource,
    TokenOccurrence, PostSection, Post
)

# Valid signal types
VALID_SIGNALS = {
    "function", "grammar", "context", "domain",
    "pattern", "stone", "cross_variant", "manual", "ai"
}

# Signal weights for compound confidence calculation
SIGNAL_WEIGHTS = {
    "stone": 0.95,
    "manual": 0.90,
    "function": 0.85,
    "grammar": 0.80,
    "cross_variant": 0.75,
    "ai": 0.65,
    "context": 0.60,
    "domain": 0.55,
    "pattern": 0.40,
}


def compound_confidence(signals: List[Dict[str, float]]) -> float:
    """
    Calculate compound confidence from multiple signals.

    Uses the formula:
    confidence = 1 - product(1 - signal_confidence * signal_weight)

    This ensures that multiple independent signals compound to increase
    overall confidence, but a single very strong signal can also
    provide high confidence.

    Args:
        signals: List of dicts with 'signal' (type) and 'confidence' (value) keys

    Returns:
        Compound confidence value between 0 and 1
    """
    if not signals:
        return 0.0

    product = 1.0
    for s in signals:
        signal_type = s.get("signal", "pattern")
        raw_confidence = s.get("confidence", 0.5)
        weight = SIGNAL_WEIGHTS.get(signal_type, 0.40)
        product *= (1.0 - raw_confidence * weight)

    return round(1.0 - product, 4)


async def add_or_update_entry(
    variant: str,
    conlang: str,
    english: str,
    confidence: float,
    signal: str,
    db: AsyncSession,
    notes: Optional[str] = None,
    confirmed: bool = False,
    post_id: Optional[int] = None,
    section_id: Optional[int] = None,
    context: Optional[str] = None,
) -> Dictionary:
    """
    Add or update a dictionary entry. Handles upsert logic:
    - If entry exists with same variant+conlang+english, update confidence using compound formula
    - If entry exists with same variant+conlang but different english, create candidate
    - Otherwise create new entry

    Returns the dictionary entry.
    """
    if signal not in VALID_SIGNALS:
        raise ValueError(f"Invalid signal type: {signal}. Must be one of: {VALID_SIGNALS}")

    # Check for exact match
    existing = await db.execute(
        select(Dictionary).where(
            Dictionary.variant == variant,
            Dictionary.conlang == conlang,
            Dictionary.english == english,
        )
    )
    entry = existing.scalar_one_or_none()

    if entry:
        # Update with compound confidence
        new_confidence = compound_confidence([
            {"signal": entry.signal, "confidence": entry.confidence},
            {"signal": signal, "confidence": confidence},
        ])
        entry.confidence = new_confidence
        entry.updated_at = datetime.utcnow()
        if notes:
            entry.notes = (entry.notes or "") + f"\n{notes}" if entry.notes else notes
        if confirmed:
            entry.confirmed = True
        entry.occurrence_count = (entry.occurrence_count or 0) + 1
    else:
        # Check if there's an existing entry for same variant+conlang with different english
        conflict = await db.execute(
            select(Dictionary).where(
                Dictionary.variant == variant,
                Dictionary.conlang == conlang,
            )
        )
        existing_entries = conflict.scalars().all()

        if existing_entries:
            # There's a conflict: create a candidate instead
            # Only if the new confidence is lower than existing best
            best_existing = max(existing_entries, key=lambda e: e.confidence)

            if confidence > best_existing.confidence:
                # New entry is better: create it and demote old one to candidate
                entry = Dictionary(
                    variant=variant,
                    conlang=conlang,
                    english=english,
                    confidence=confidence,
                    signal=signal,
                    notes=notes,
                    occurrence_count=1,
                    confirmed=confirmed,
                )
                db.add(entry)

                # Also create a candidate from this for tracking
                candidate = DictionaryCandidate(
                    variant=variant,
                    conlang=conlang,
                    english=english,
                    confidence=confidence,
                    signal=signal,
                    notes=f"Superseded existing mapping: {best_existing.english}",
                )
                db.add(candidate)
            else:
                # New entry is weaker: create as candidate
                candidate = DictionaryCandidate(
                    variant=variant,
                    conlang=conlang,
                    english=english,
                    confidence=confidence,
                    signal=signal,
                    notes=notes,
                )
                db.add(candidate)
                await db.flush()
                return best_existing
        else:
            # Completely new entry
            entry = Dictionary(
                variant=variant,
                conlang=conlang,
                english=english,
                confidence=confidence,
                signal=signal,
                notes=notes,
                occurrence_count=1,
                confirmed=confirmed,
            )
            db.add(entry)

    await db.flush()

    # Add source if post info provided
    if entry and post_id:
        source = DictionarySource(
            dictionary_id=entry.id,
            post_id=post_id,
            section_id=section_id,
            context=context,
        )
        db.add(source)
        await db.flush()

    return entry


async def apply_dictionary_to_section(
    section: PostSection,
    variant: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    Replace known tokens with English mappings in a section.
    Returns dict with decoded_text, mapped_count, total_tokens.
    """
    # Get dictionary for this variant
    dict_result = await db.execute(
        select(Dictionary).where(Dictionary.variant == variant)
    )
    dict_entries = {entry.conlang: entry for entry in dict_result.scalars().all()}

    if not dict_entries:
        return {
            "decoded_text": section.raw_text,
            "mapped_count": 0,
            "total_tokens": 0,
            "tokens": [],
            "gloss_text": None,
            "dict_entries": {},
        }

    # Tokenize
    from app.services.ingestion import tokenize_section
    tokens = tokenize_section(section.raw_text, variant)

    decoded_parts = []
    gloss_parts = []
    token_details = []
    mapped_count = 0

    for position, (raw, normalized) in enumerate(tokens):
        if normalized in dict_entries:
            entry = dict_entries[normalized]
            decoded_parts.append(f"[{entry.english}]")
            gloss_parts.append(entry.english)
            mapped_count += 1
            token_details.append({
                "raw": raw,
                "normalized": normalized,
                "english": entry.english,
                "confidence": entry.confidence,
                "signal": entry.signal,
                "entry_id": entry.id,
                "position": position,
            })
        else:
            decoded_parts.append(raw)
            gloss_parts.append("___")
            token_details.append({
                "raw": raw,
                "normalized": normalized,
                "english": None,
                "confidence": None,
                "signal": None,
                "entry_id": None,
                "position": position,
            })

    decoded_text = " ".join(decoded_parts)
    gloss_text = " ".join(gloss_parts)

    return {
        "decoded_text": decoded_text,
        "mapped_count": mapped_count,
        "total_tokens": len(tokens),
        "tokens": token_details,
        "gloss_text": gloss_text,
        "dict_entries": dict_entries,
    }


async def get_token_context(
    variant: str,
    token: str,
    db: AsyncSession,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """
    Get all occurrences of a token with surrounding context.
    Returns list of context dicts.
    """
    result = await db.execute(
        select(
            TokenOccurrence,
            Post.title.label("post_title"),
        ).join(
            Post, TokenOccurrence.post_id == Post.id
        ).where(
            TokenOccurrence.variant == variant,
            TokenOccurrence.token == token,
        ).order_by(TokenOccurrence.post_id, TokenOccurrence.position)
        .limit(limit)
    )
    rows = result.all()

    contexts = []
    for row in rows:
        occurrence = row[0]
        post_title = row[1]
        contexts.append({
            "post_id": occurrence.post_id,
            "post_title": post_title,
            "section_id": occurrence.section_id,
            "position": occurrence.position,
            "context_before": occurrence.context_before,
            "token_raw": occurrence.token_raw,
            "context_after": occurrence.context_after,
            "english_mapping": occurrence.english_mapping,
        })

    return contexts
