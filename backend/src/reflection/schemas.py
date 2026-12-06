from datetime import datetime, timezone
from typing import List

from pydantic import BaseModel, Field


class ReflectionReport(BaseModel):
    """Structured self-analysis after a task has been executed and evaluated."""
    what_worked: List[str] = Field(default_factory=list)
    what_went_wrong: List[str] = Field(default_factory=list)
    root_cause: str
    incorrect_assumptions: List[str] = Field(default_factory=list)
    improvement_suggestions: List[str] = Field(default_factory=list)
    lessons_to_remember: List[str] = Field(default_factory=list)
    reflected_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
