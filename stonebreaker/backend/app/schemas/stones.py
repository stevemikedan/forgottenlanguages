from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class StoneCreate(BaseModel):
    title: str
    authors: Optional[str] = None
    year: Optional[int] = None
    source_type: Optional[str] = Field(
        None, description="One of: paper, book, chapter, report, fl_report, other"
    )
    external_url: Optional[str] = None
    full_text: Optional[str] = None
    status: str = "candidate"
    notes: Optional[str] = None


class StoneResponse(BaseModel):
    id: int
    title: str
    authors: Optional[str] = None
    year: Optional[int] = None
    source_type: Optional[str] = None
    external_url: Optional[str] = None
    status: str = "candidate"
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class StoneDetailResponse(StoneResponse):
    full_text: Optional[str] = None
    matches: List["StoneMatch"] = []


class StoneMatch(BaseModel):
    id: int
    stone_id: int
    post_id: int
    match_confidence: float
    alignment_data: Optional[dict] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class StoneStatusUpdate(BaseModel):
    status: str = Field(
        ..., description="One of: candidate, confirmed, rejected, partial"
    )
    notes: Optional[str] = None


class StoneSearchRequest(BaseModel):
    query: Optional[str] = None
    post_id: Optional[int] = None
    variant: Optional[str] = None


class StoneSearchResponse(BaseModel):
    status: str
    message: str
    results: List[StoneMatch] = []
