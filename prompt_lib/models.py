from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime
import uuid

def generate_uuid() -> str:
    return str(uuid.uuid4())

def current_time() -> str:
    return datetime.utcnow().isoformat() + "Z"

class PromptCreateInput(BaseModel):
    title: str
    prompt: str
    use_case: str
    tags: List[str]
    domain: str
    complexity: Literal["low", "medium", "high"] = "medium"
    constraints: List[str] = Field(default_factory=list)
    source_ticket: Optional[str] = None

class PromptEntry(PromptCreateInput):
    id: str = Field(default_factory=generate_uuid)
    version: int = 1
    embedding: List[float] = Field(default_factory=list)
    created_at: str = Field(default_factory=current_time)
    updated_at: str = Field(default_factory=current_time)
    usage_count: int = 0
    success_rate: float = 0.0

class StructuredRequirement(BaseModel):
    intent: str
    domain: str
    tags: List[str]
    complexity: Literal["low", "medium", "high"]
    constraints: List[str]
    summary: str

class SearchResult(BaseModel):
    prompt: PromptEntry
    score: float
    matched_tags: List[str]
