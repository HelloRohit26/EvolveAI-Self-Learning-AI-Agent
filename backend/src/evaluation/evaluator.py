from typing import List

from pydantic import BaseModel, Field

from src.config.llm_calls import structured_invoke
from src.config.settings import get_judge_llm, get_settings
from src.evaluation.schemas import EvaluationReport
from src.evaluation.verifier import OutputVerifier


class LLMEvalScores(BaseModel):
    """Structured scores returned by the judge model."""
    task_completed: bool
    accuracy_score: float = Field(ge=0.0, le=1.0)
    efficiency_score: float = Field(ge=0.0, le=1.0)
    quality_score: float = Field(ge=0.0, le=1.0)
    feedback: str = Field(description="Concrete, actionable fixes for the next attempt.")


class SelfEvaluator:
    def __init__(self, judge_llm=None, verifier: OutputVerifier | None = None):
        self.verifier = verifier or OutputVerifier()
        self._judge_llm = judge_llm

    @property
    def judge_llm(self):
        if self._judge_llm is None:
            self._judge_llm = get_judge_llm()
        return self._judge_llm

    def evaluate(self, task: str, plan: List[str], output: str,
                 execution_time_sec: float, tool_log: List[str] | None = None,
                 acceptance_checks: List[dict] | None = None) -> EvaluationReport:
        # 1. Objective checks first - never blindly trust an LLM.
        verification = self.verifier.verify(output, acceptance_checks)

        # 2. Judge model (ideally a different model than the executor).
        prompt = f"""You are a strict, unbiased evaluator of another AI agent's work.
Score accuracy, efficiency and quality strictly between 0.0 and 1.0.
Mark task_completed only if the output fully answers the task.
Feedback must say exactly what to fix next time. Do not reward length.

<task>{task}</task>
<plan>{chr(10).join(plan)}</plan>
<tool_calls>{chr(10).join(tool_log or []) or "none"}</tool_calls>
<agent_output>{output}</agent_output>
<objective_verification passed="{verification.verified}">
errors: {verification.errors}
warnings: {verification.warnings}
</objective_verification>"""
        scores = structured_invoke(self.judge_llm, LLMEvalScores, prompt)

        # 3. Guardrail: a failed objective check overrides the judge.
        task_completed = scores.task_completed and verification.verified
        accuracy = scores.accuracy_score if verification.verified else min(scores.accuracy_score, 0.3)
        overall = round((accuracy + scores.efficiency_score + scores.quality_score) / 3, 2)
        passed = task_completed and overall >= get_settings().PASS_THRESHOLD

        return EvaluationReport(
            task_completed=task_completed,
            passed=passed,
            accuracy_score=round(accuracy, 2),
            efficiency_score=round(scores.efficiency_score, 2),
            quality_score=round(scores.quality_score, 2),
            overall_score=overall,
            execution_time_sec=round(execution_time_sec, 2),
            error_count=len(verification.errors),
            verification=verification,
            # Objective failures go first: they are the facts the next attempt must fix.
            feedback=(f"Failed objective checks: {'; '.join(verification.errors)}. " if verification.errors else "")
            + scores.feedback,
        )
