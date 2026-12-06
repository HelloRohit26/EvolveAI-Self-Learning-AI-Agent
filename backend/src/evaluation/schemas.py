from datetime import datetime, timezone
from typing import List

from pydantic import BaseModel, Field


class VerificationResult(BaseModel):
    """Result of objective, non-LLM checks on the output."""
    verified: bool
    checks_run: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class EvaluationReport(BaseModel):
    """Structured report card produced after every attempt."""
    task_completed: bool
    passed: bool = False  # completed AND overall_score >= PASS_THRESHOLD
    accuracy_score: float = Field(ge=0.0, le=1.0)
    efficiency_score: float = Field(ge=0.0, le=1.0)
    quality_score: float = Field(ge=0.0, le=1.0)
    overall_score: float = Field(ge=0.0, le=1.0)
    execution_time_sec: float = Field(ge=0.0)
    error_count: int = Field(default=0, ge=0)
    verification: VerificationResult
    feedback: str
    evaluated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
