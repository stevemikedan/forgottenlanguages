from typing import Optional, List
from pydantic import BaseModel


class TokenFrequency(BaseModel):
    token: str
    count: int
    mapped: bool = False
    english_mapping: Optional[str] = None
    mapping_confidence: Optional[float] = None


class TokenContext(BaseModel):
    post_id: int
    post_title: Optional[str] = None
    section_id: int
    position: int
    context_before: Optional[str] = None
    token_raw: str
    context_after: Optional[str] = None
    english_mapping: Optional[str] = None


class TokenOccurrence(BaseModel):
    token: str
    variant: str
    occurrences: List[TokenContext]
    total_count: int
    mapped: bool = False
    english_mapping: Optional[str] = None


class UnmappedToken(BaseModel):
    token: str
    count: int
    sample_contexts: List[TokenContext] = []


class TokenCompare(BaseModel):
    token: str
    variants: dict  # variant_name -> count
    mapped_in: List[str] = []
    english_mappings: dict = {}  # variant -> english
