from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from src.config.settings import get_settings
from src.evaluation.acceptance import CHECK_TYPES, CODE_CHECK_TYPES

from src.evaluation.schemas import EvaluationReport


class TaskRequest(BaseModel):
    task: str = Field(..., min_length=3, max_length=8000, description="The task for EVOLVE AI to execute.")
    use_memory: bool = True
    learn: bool = True
    mode: Optional[Literal["analyst", "general"]] = Field(
        default=None, description="analyst = read-only SQL on the company database; general = maths and "
                                  "code. Empty = the server default (ANALYST_MODE).")
    acceptance_checks: List[dict] = Field(
        default_factory=list, max_length=20,
        description="Objective rules the answer must pass (like CI/review). Failure messages are fed back "
                    "to the agent and it learns from them. See src/evaluation/acceptance.py for types.",
    )

    @field_validator("acceptance_checks")
    @classmethod
    def _valid_checks(cls, checks: List[dict]) -> List[dict]:
        for c in checks:
            kind = c.get("type")
            if kind not in CHECK_TYPES:
                raise ValueError(f"unknown check type {kind!r}; allowed: {sorted(CHECK_TYPES)}")
            if kind in CODE_CHECK_TYPES and not get_settings().ENABLE_CODE_TOOL:
                raise ValueError(f"{kind} checks run code and are disabled (ENABLE_CODE_TOOL=false)")
        return checks


class TaskResponse(BaseModel):
    request_id: str
    task: str
    plan: List[str]
    final_output: str
    attempts: int
    execution_time_sec: float
    tool_calls: List[str] = Field(default_factory=list)
    evaluation: Optional[EvaluationReport] = None
    learning_scheduled: bool = False


class MemoryQueryResponse(BaseModel):
    query: str
    context: str
    memory_count: int


class DashboardRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000,
                          description="A business question, e.g. 'How did the Diwali season go?'")
    use_memory: bool = True
