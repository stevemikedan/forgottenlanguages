from pydantic import BaseModel
from typing import Optional
from datetime import datetime, date


# --- Posts ---

class PostBase(BaseModel):
    url: str
    title: Optional[str] = None
    date: Optional[date] = None
    author: Optional[str] = None
    labels: Optional[list[str]] = None


class PostSectionOut(BaseModel):
    id: int
    section_order: int
    section_type: str
    raw_text: str
    decoded_text: Optional[str] = None
    confidence: Optional[float] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class PostOut(PostBase):
    id: int
    parsed_at: Optional[datetime] = None
    sections: list[PostSectionOut] = []

    model_config = {"from_attributes": True}


class PostListItem(PostBase):
    id: int
    parsed_at: Optional[datetime] = None
    section_count: Optional[int] = None
    conlang_sections: Optional[int] = None
    decode_progress: Optional[float] = None

    model_config = {"from_attributes": True}


# --- Dictionary ---

class DictEntryCreate(BaseModel):
    conlang: str
    english: str
    confidence: float = 0.5
    signal: str = "context"
    notes: Optional[str] = None
    variant: str = "ladd"


class DictEntryUpdate(BaseModel):
    english: Optional[str] = None
    confidence: Optional[float] = None
    signal: Optional[str] = None
    notes: Optional[str] = None


class DictSourceOut(BaseModel):
    id: int
    post_id: Optional[int] = None
    context: Optional[str] = None
    added_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DictEntryOut(BaseModel):
    id: int
    variant: str
    conlang: str
    english: str
    confidence: float
    signal: str
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    sources: list[DictSourceOut] = []

    model_config = {"from_attributes": True}


class DictImportEntry(BaseModel):
    conlang: str
    english: str
    confidence: float = 0.5
    signal: str = "context"
    notes: Optional[str] = None


class DictImportRequest(BaseModel):
    variant: str = "ladd"
    entries: list[DictImportEntry]


# --- Tokens ---

class TokenFrequency(BaseModel):
    token: str
    count: int
    mapped: bool = False
    english: Optional[str] = None
    confidence: Optional[float] = None


class TokenContext(BaseModel):
    post_id: int
    post_title: Optional[str] = None
    section_id: int
    position: int
    context: str


# --- Stones ---

class StoneCreate(BaseModel):
    title: str
    author: Optional[str] = None
    year: Optional[int] = None
    match_confidence: Optional[float] = None
    post_id: Optional[int] = None
    notes: Optional[str] = None


class StoneOut(StoneCreate):
    id: int

    model_config = {"from_attributes": True}


# --- Stats ---

class CorpusStats(BaseModel):
    total_posts: int
    ingested_posts: int
    total_sections: int
    conlang_sections: int
    dictionary_size: int
    unique_tokens: int
    mapped_tokens: int
    unmapped_tokens: int
    avg_confidence: Optional[float] = None
