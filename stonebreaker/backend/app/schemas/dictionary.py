from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class DictionaryCreate(BaseModel):
    variant: str
    conlang: str
    english: str
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    signal: str = Field(..., description="One of: function, grammar, context, domain, pattern, stone, cross_variant, manual")
    notes: Optional[str] = None
    confirmed: bool = False


class DictionaryUpdate(BaseModel):
    english: Optional[str] = None
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    signal: Optional[str] = None
    notes: Optional[str] = None
    confirmed: Optional[bool] = None


class DictionaryEntry(BaseModel):
    variant: str
    conlang: str
    english: str
    confidence: float
    signal: str
    notes: Optional[str] = None
    confirmed: bool = False


class DictionaryResponse(BaseModel):
    id: int
    variant: str
    conlang: str
    english: str
    confidence: float
    signal: str
    notes: Optional[str] = None
    occurrence_count: int = 0
    confirmed: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DictionaryListResponse(BaseModel):
    entries: List[DictionaryResponse]
    total: int
    skip: int
    limit: int


class CandidateResponse(BaseModel):
    id: int
    variant: str
    conlang: str
    english: str
    confidence: float
    signal: str
    notes: Optional[str] = None
    rejected: bool = False

    model_config = {"from_attributes": True}


class DictionaryImportEntry(BaseModel):
    variant: str
    conlang: str
    english: str
    confidence: float = 0.5
    signal: str = "manual"
    notes: Optional[str] = None
    confirmed: bool = False


class DictionaryImportResponse(BaseModel):
    imported: int
    skipped: int
    errors: List[str] = []


class DictionaryExportEntry(BaseModel):
    variant: str
    conlang: str
    english: str
    confidence: float
    signal: str
    notes: Optional[str] = None
    confirmed: bool
    occurrence_count: int
