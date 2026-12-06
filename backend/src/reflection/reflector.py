from typing import List

from pydantic import BaseModel, Field

from src.config.llm_calls import structured_invoke
from src.config.settings import get_llm
from src.evaluation.schemas import EvaluationReport
from src.reflection.schemas import ReflectionReport


class LLMReflectionOutput(BaseModel):
    """Structured self-analysis returned by the model."""
    what_worked: List[str] = Field(default_factory=list)
    what_went_wrong: List[str] = Field(default_factory=list)
    root_cause: str
    incorrect_assumptions: List[str] = Field(default_factory=list)
    improvement_suggestions: List[str] = Field(default_factory=list)
    lessons_to_remember: List[str] = Field(default_factory=list)


class SelfReflector:
    def __init__(self, llm=None):
        self._llm = llm

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.2)
        return self._llm

    def reflect(self, task: str, plan: List[str], output: str, evaluation: EvaluationReport,
                attempt_feedback: List[str] | None = None) -> ReflectionReport:
        history = "\n".join(f"Attempt {i}: {fb}" for i, fb in enumerate(attempt_feedback or [], 1))
        prompt = f"""You are the self-reflection engine of an autonomous AI agent.
Analyse the task, plan, output, evaluation and any failed earlier attempts.

1. What worked well.
2. What went wrong or could be stronger (even if the task passed).
3. The root cause of any weakness.
4. Incorrect assumptions made while planning or executing.
5. Concrete improvement suggestions.
6. 1-4 short lessons that would help on FUTURE, DIFFERENT tasks. Skip details that
   only matter for this one task. If earlier attempts failed and a later one passed,
   the lesson about what changed is the most valuable one.
   Rules, formats, formulas or conventions of an organisation or user that were
   revealed by failed checks or feedback ARE reusable: write each one as a complete,
   exact rule (include the format, formula, required phrase and an example).

<task>{task}</task>
<plan>{chr(10).join(plan)}</plan>
<agent_output>{output}</agent_output>
<earlier_attempts_feedback>{history or "none - first attempt"}</earlier_attempts_feedback>
<evaluation completed="{evaluation.task_completed}" passed="{evaluation.passed}" score="{evaluation.overall_score}">
verification_errors: {evaluation.verification.errors}
feedback: {evaluation.feedback}
</evaluation>"""
        result = structured_invoke(self.llm, LLMReflectionOutput, prompt)
        return ReflectionReport(**result.model_dump())
