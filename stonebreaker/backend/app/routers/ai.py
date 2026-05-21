from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.models import Dictionary, PostSection, Post, TokenOccurrence
from app.schemas.ai import (
    TokenSuggestRequest, TokenSuggestion,
    SectionApproximateRequest, SectionApproximation,
    BatchSuggestRequest, BatchSuggestResponse,
    ProviderConfigUpdate, RoleAssignmentUpdate,
    AIStatusResponse,
)
from app.services.llm_service import llm_service
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AIStatusResponse)
async def ai_status():
    """Provider health and role assignments."""
    return llm_service.get_status()


@router.post("/suggest-token", response_model=TokenSuggestion)
async def suggest_token(req: TokenSuggestRequest, db: AsyncSession = Depends(get_db)):
    """Get an AI suggestion for a single token's English mapping."""
    from app.services.llm_service import AIRole
    if not llm_service.is_role_available(AIRole.translation):
        raise HTTPException(503, "No AI provider configured for translation")

    # Fetch existing dictionary for this variant
    dict_result = await db.execute(
        select(Dictionary).where(Dictionary.variant == req.variant).limit(200)
    )
    existing_dict = [
        {"conlang": e.conlang, "english": e.english, "confidence": e.confidence}
        for e in dict_result.scalars().all()
    ]

    # Fetch token contexts
    ctx_result = await db.execute(
        select(TokenOccurrence).where(
            TokenOccurrence.variant == req.variant,
            TokenOccurrence.token == req.token,
        ).limit(15)
    )
    contexts = [
        {
            "context_before": occ.context_before or "",
            "token_raw": occ.token_raw or req.token,
            "context_after": occ.context_after or "",
        }
        for occ in ctx_result.scalars().all()
    ]

    result = await ai_service.suggest_token_mapping(
        token=req.token,
        variant=req.variant,
        contexts=contexts,
        existing_dictionary=existing_dict,
    )

    if result is None:
        raise HTTPException(503, "AI suggestion unavailable")

    return TokenSuggestion(token=req.token, **result)


@router.post("/approximate-section", response_model=SectionApproximation)
async def approximate_section(req: SectionApproximateRequest, db: AsyncSession = Depends(get_db)):
    """Generate an English approximation of a conlang section."""
    from app.services.llm_service import AIRole
    if not llm_service.is_role_available(AIRole.approximation):
        raise HTTPException(503, "No AI provider configured for approximation")

    # Fetch the section
    section_result = await db.execute(
        select(PostSection).where(PostSection.id == req.section_id)
    )
    section = section_result.scalar_one_or_none()
    if not section:
        raise HTTPException(404, "Section not found")

    # Fetch dictionary for known mappings
    dict_result = await db.execute(
        select(Dictionary).where(Dictionary.variant == req.variant).limit(200)
    )
    known_mappings = {
        e.conlang: e.english for e in dict_result.scalars().all()
    }

    result = await ai_service.approximate_section(
        section_text=section.raw_text or "",
        variant=req.variant,
        known_mappings=known_mappings,
        surrounding_english=req.surrounding_english or "",
    )

    if result is None:
        raise HTTPException(503, "AI approximation unavailable")

    return SectionApproximation(section_id=req.section_id, **result)


@router.post("/batch-suggest", response_model=BatchSuggestResponse)
async def batch_suggest(req: BatchSuggestRequest, db: AsyncSession = Depends(get_db)):
    """Batch-classify multiple tokens in one call."""
    from app.services.llm_service import AIRole
    if not llm_service.is_role_available(AIRole.token_classify):
        raise HTTPException(503, "No AI provider configured for token classification")

    # Fetch existing dictionary
    dict_result = await db.execute(
        select(Dictionary).where(Dictionary.variant == req.variant).limit(200)
    )
    existing_dict = [
        {"conlang": e.conlang, "english": e.english, "confidence": e.confidence}
        for e in dict_result.scalars().all()
    ]

    # Build tokens_with_contexts
    tokens_with_contexts = []
    for token in req.tokens:
        ctx_result = await db.execute(
            select(TokenOccurrence).where(
                TokenOccurrence.variant == req.variant,
                TokenOccurrence.token == token,
            ).limit(5)
        )
        contexts = [
            {
                "context_before": occ.context_before or "",
                "context_after": occ.context_after or "",
            }
            for occ in ctx_result.scalars().all()
        ]
        tokens_with_contexts.append({"token": token, "contexts": contexts})

    result = await ai_service.batch_classify_tokens(
        tokens_with_contexts=tokens_with_contexts,
        variant=req.variant,
        existing_dictionary=existing_dict,
    )

    if result is None:
        raise HTTPException(503, "AI batch classification unavailable")

    suggestions = [
        TokenSuggestion(
            token=item.get("token", ""),
            english=item.get("english", ""),
            confidence=item.get("confidence", 0.0),
            pos_guess=item.get("pos_guess", "other"),
            model_used=item.get("model_used", ""),
        )
        for item in result
    ]

    model_used = result[0].get("model_used", "") if result else ""
    return BatchSuggestResponse(suggestions=suggestions, model_used=model_used)


@router.post("/config/provider")
async def update_provider_config(req: ProviderConfigUpdate):
    """Update a provider's settings (API key, base URL, model, enabled)."""
    try:
        result = await llm_service.update_provider(
            req.provider,
            api_key=req.api_key,
            base_url=req.base_url,
            model=req.model,
            enabled=req.enabled,
        )
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/config/role")
async def update_role_config(req: RoleAssignmentUpdate):
    """Assign a provider to an AI role."""
    try:
        result = await llm_service.update_role_assignment(req.role, req.provider)
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
