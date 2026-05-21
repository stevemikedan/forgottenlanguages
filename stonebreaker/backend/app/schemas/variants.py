from typing import Optional, List
from pydantic import BaseModel

from app.schemas.posts import PostResponse


class VariantResponse(BaseModel):
    id: int
    name: str
    fl_label: str
    post_count: int = 0
    dictionary_size: int = 0
    avg_confidence: float = 0.0
    diacritical_set: Optional[str] = None
    notes: Optional[str] = None
    script: str = "latin"

    model_config = {"from_attributes": True}


class VariantDetail(VariantResponse):
    top_tokens: List[dict] = []
    recent_posts: List[PostResponse] = []


class VariantListResponse(BaseModel):
    variants: List[VariantResponse]
    total: int
