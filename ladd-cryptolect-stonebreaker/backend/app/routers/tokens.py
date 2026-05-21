from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, distinct
from app.database import get_db
from app.models.models import TokenOccurrence, Dictionary, Post
from app.schemas.schemas import TokenFrequency, TokenContext
from app.services.parser import normalize_token

router = APIRouter()


@router.get("/frequency", response_model=list[TokenFrequency])
def token_frequency(
    variant: str = "ladd",
    skip: int = 0,
    limit: int = 100,
    post_id: int = None,
    db: Session = Depends(get_db),
):
    """Token frequency table for the entire corpus (or a specific post)."""
    q = db.query(
        TokenOccurrence.token,
        func.count(TokenOccurrence.id).label("count"),
    ).filter(TokenOccurrence.variant == variant)

    if post_id:
        q = q.filter(TokenOccurrence.post_id == post_id)

    q = q.group_by(TokenOccurrence.token).order_by(func.count(TokenOccurrence.id).desc())
    rows = q.offset(skip).limit(limit).all()

    # Build dict lookup for mapped status
    dict_entries = db.query(Dictionary).filter(Dictionary.variant == variant).all()
    dict_map = {}
    for e in dict_entries:
        norm = normalize_token(e.conlang)
        if norm not in dict_map or e.confidence > dict_map[norm]["confidence"]:
            dict_map[norm] = {"english": e.english, "confidence": e.confidence}

    result = []
    for token, count in rows:
        mapping = dict_map.get(token)
        result.append(TokenFrequency(
            token=token,
            count=count,
            mapped=mapping is not None,
            english=mapping["english"] if mapping else None,
            confidence=mapping["confidence"] if mapping else None,
        ))
    return result


@router.get("/unmapped", response_model=list[TokenFrequency])
def unmapped_tokens(
    variant: str = "ladd",
    min_count: int = 3,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """High-frequency tokens not yet in dictionary."""
    # Get all mapped tokens
    mapped = {normalize_token(e.conlang) for e in
              db.query(Dictionary.conlang).filter(Dictionary.variant == variant).all()}

    # Get frequency for unmapped tokens
    q = db.query(
        TokenOccurrence.token,
        func.count(TokenOccurrence.id).label("count"),
    ).filter(
        TokenOccurrence.variant == variant,
    ).group_by(
        TokenOccurrence.token,
    ).having(
        func.count(TokenOccurrence.id) >= min_count,
    ).order_by(
        func.count(TokenOccurrence.id).desc()
    )

    rows = q.all()

    result = []
    for token, count in rows:
        if token not in mapped:
            result.append(TokenFrequency(
                token=token,
                count=count,
                mapped=False,
            ))

    return result[skip:skip + limit]


@router.get("/{token}/contexts", response_model=list[TokenContext])
def token_contexts(
    token: str,
    variant: str = "ladd",
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Cross-post context view for a token."""
    norm = normalize_token(token)
    occurrences = db.query(TokenOccurrence).filter(
        TokenOccurrence.token == norm,
        TokenOccurrence.variant == variant,
    ).offset(skip).limit(limit).all()

    result = []
    for occ in occurrences:
        post = db.query(Post).filter(Post.id == occ.post_id).first()
        result.append(TokenContext(
            post_id=occ.post_id,
            post_title=post.title if post else None,
            section_id=occ.section_id,
            position=occ.position,
            context=occ.context or "",
        ))
    return result


@router.get("/stats")
def token_stats(variant: str = "ladd", db: Session = Depends(get_db)):
    """Corpus-level token statistics."""
    total_occurrences = db.query(func.count(TokenOccurrence.id)).filter(
        TokenOccurrence.variant == variant
    ).scalar()

    unique_tokens = db.query(func.count(distinct(TokenOccurrence.token))).filter(
        TokenOccurrence.variant == variant
    ).scalar()

    mapped_count = db.query(func.count(distinct(Dictionary.conlang))).filter(
        Dictionary.variant == variant
    ).scalar()

    return {
        "total_occurrences": total_occurrences,
        "unique_tokens": unique_tokens,
        "mapped_tokens": mapped_count,
        "unmapped_tokens": unique_tokens - mapped_count if unique_tokens and mapped_count else 0,
        "coverage": mapped_count / unique_tokens if unique_tokens else 0,
    }
