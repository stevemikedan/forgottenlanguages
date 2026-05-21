from typing import Optional
from pydantic import BaseModel, Field


# --- Request models ---

class TokenSuggestRequest(BaseModel):
    token: str
    variant: str
    post_id: Optional[int] = None


class SectionApproximateRequest(BaseModel):
    section_id: int
    post_id: int
    variant: str
    surrounding_english: Optional[str] = ""


class BatchSuggestRequest(BaseModel):
    variant: str
    tokens: list[str] = Field(..., max_length=20)


class ProviderConfigUpdate(BaseModel):
    provider: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    enabled: Optional[bool] = None


class RoleAssignmentUpdate(BaseModel):
    role: str
    provider: str


# --- Response models ---

class TokenSuggestion(BaseModel):
    token: str
    english: str = ""
    confidence: float = 0.0
    reasoning: str = ""
    alternatives: list[str] = []
    pos_guess: str = "other"
    model_used: str = ""


class SectionApproximation(BaseModel):
    section_id: int
    approximation: str = ""
    confidence: float = 0.0
    notes: str = ""
    model_used: str = ""


class BatchSuggestResponse(BaseModel):
    suggestions: list[TokenSuggestion] = []
    model_used: str = ""


class ProviderStatus(BaseModel):
    enabled: bool = False
    healthy: bool = False
    has_key: bool = False
    base_url: str = ""
    model: str = ""


class RoleStatus(BaseModel):
    provider: str = ""
    available: bool = False


class AIStatusResponse(BaseModel):
    initialized: bool = False
    providers: dict[str, ProviderStatus] = {}
    roles: dict[str, RoleStatus] = {}
