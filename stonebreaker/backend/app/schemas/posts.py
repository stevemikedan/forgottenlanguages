import datetime as dt
from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class PostCreate(BaseModel):
    url: str
    title: Optional[str] = None
    date: Optional[dt.date] = None
    author: Optional[str] = None
    labels: Optional[List[str]] = None
    raw_html: Optional[str] = None


class SectionResponse(BaseModel):
    id: int
    post_id: int
    section_order: int
    section_type: str
    variant: Optional[str] = None
    raw_text: str
    decoded_text: Optional[str] = None
    ai_approximation: Optional[str] = None
    confidence: Optional[float] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class SectionNote(BaseModel):
    notes: Optional[str] = None
    ai_approximation: Optional[str] = None
    confidence: Optional[float] = None


class PostResponse(BaseModel):
    id: int
    url: str
    title: Optional[str] = None
    date: Optional[dt.date] = None
    author: Optional[str] = None
    labels: Optional[List[str]] = None
    parsed_at: Optional[dt.datetime] = None
    decode_progress: float = 0.0
    has_citations: int = 0
    detected_variant: Optional[str] = None
    created_at: dt.datetime

    model_config = {"from_attributes": True}


class PostDetail(PostResponse):
    sections: List[SectionResponse] = []
    variants: List[str] = []

    model_config = {"from_attributes": True}


class PostListResponse(BaseModel):
    posts: List[PostResponse]
    total: int
    skip: int
    limit: int


class TokenDetail(BaseModel):
    raw: str
    normalized: str
    english: Optional[str] = None
    confidence: Optional[float] = None
    signal: Optional[str] = None
    entry_id: Optional[int] = None
    position: int


class TokenMapEntry(BaseModel):
    english: str
    confidence: float
    signal_type: str
    id: int


class DecodedSectionResponse(BaseModel):
    id: int
    section_order: int
    section_type: str
    variant: Optional[str] = None
    raw_text: str
    decoded_text: Optional[str] = None
    ai_approximation: Optional[str] = None
    confidence: Optional[float] = None
    mapped_count: int = 0
    total_tokens: int = 0
    tokens: List[TokenDetail] = []
    gloss_text: Optional[str] = None

    model_config = {"from_attributes": True}


class PostDecodedResponse(BaseModel):
    id: int
    url: str
    title: Optional[str] = None
    decode_progress: float = 0.0
    sections: List[DecodedSectionResponse] = []
    token_map: Dict[str, TokenMapEntry] = {}

    model_config = {"from_attributes": True}


class IngestRequest(BaseModel):
    variant_label: str = Field(..., description="FL label to scrape, or 'all' for all registered variants")
    max_posts: Optional[int] = Field(None, description="Maximum number of posts to ingest")


class IngestResponse(BaseModel):
    status: str
    message: str
    posts_ingested: int = 0
    errors: List[str] = []
