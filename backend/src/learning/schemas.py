from datetime import datetime, timezone
from typing import List, Literal

from pydantic import BaseModel, Field


class KnowledgeCandidate(BaseModel):
    """One lesson that may be promoted to semantic or procedural memory."""
    target_memory: Literal["semantic", "procedural"]
    content: str
    domain: str = "general"
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class LearningOutcome(BaseModel):
    """What the learning engine promoted and rejected."""
    promoted_items: List[KnowledgeCandidate] = Field(default_factory=list)
    rejected_count: int = 0
    summary: str
    learned_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
