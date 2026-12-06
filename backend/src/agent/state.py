from typing import List, Optional

from pydantic import BaseModel, Field

from src.evaluation.schemas import EvaluationReport
from src.learning.schemas import LearningOutcome
from src.reflection.schemas import ReflectionReport


class AgentState(BaseModel):
    task: str
    user_id: str = "default"
    use_memory: bool = True   # retrieve past memories before planning
    learn: bool = True        # reflect / learn / store after the task
    # Objective rules the output must pass (like CI or a reviewer). Their failure
    # messages are fed back to the agent; the agent does not see them up front.
    acceptance_checks: List[dict] = Field(default_factory=list)

    # memory
    memory_context: str = ""
    memory_ids: List[str] = Field(default_factory=list)

    # current attempt
    attempt: int = 0
    plan: List[str] = Field(default_factory=list)
    final_output: Optional[str] = None
    tool_log: List[str] = Field(default_factory=list)
    execution_time_sec: float = 0.0
    evaluation: Optional[EvaluationReport] = None

    # retry bookkeeping: feedback from each failed attempt, and the best attempt so far
    attempt_feedback: List[str] = Field(default_factory=list)
    best_output: Optional[str] = None
    best_plan: List[str] = Field(default_factory=list)
    best_evaluation: Optional[EvaluationReport] = None

    # post-task
    reflection: Optional[ReflectionReport] = None
    learning: Optional[LearningOutcome] = None
    error: Optional[str] = None
