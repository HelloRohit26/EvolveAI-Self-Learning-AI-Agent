from typing import List

from pydantic import BaseModel, Field

from src.config.llm_calls import structured_invoke
from src.config.settings import get_llm
from src.evaluation.schemas import EvaluationReport
from src.learning.schemas import KnowledgeCandidate, LearningOutcome
from src.memory.manager import MemoryManager
from src.memory.vector_store import DEFAULT_USER
from src.reflection.schemas import ReflectionReport


class LLMLearningOutput(BaseModel):
    """Knowledge candidates classified by the model."""
    candidates: List[KnowledgeCandidate] = Field(default_factory=list)
    summary: str


class LearningEngine:
    """Turns reflection lessons into long-term memory, behind gates that do not trust
    the model's self-reported confidence alone."""

    def __init__(self, memory_manager: MemoryManager, llm=None):
        self.memory_manager = memory_manager
        self._llm = llm

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.0)
        return self._llm

    def learn(self, task: str, evaluation: EvaluationReport, reflection: ReflectionReport,
              user_id: str = DEFAULT_USER) -> LearningOutcome:
        if not reflection.lessons_to_remember and not reflection.improvement_suggestions:
            return LearningOutcome(summary="No actionable lessons found.")

        prompt = f"""You are the learning engine of an AI agent.
Turn ONLY genuinely reusable, generalisable insights into KnowledgeCandidates.
- "semantic": general facts/concepts.  "procedural": reusable workflows, coding rules, strategies.
- Confidence 0.0-1.0, be strict: anything specific to this one task gets < 0.6.
- Each content: 1-2 sentences, phrased as advice for a future task.
- Rules, formats, formulas and conventions of a specific organisation or user (revealed by
  failed checks or feedback) ARE reusable knowledge: store each as "semantic" with high
  confidence, stated exactly and completely (keep formulas, formats, examples), and use the
  organisation's name as the domain. Name the organisation inside the content too.

<task>{task}</task>
<result completed="{evaluation.task_completed}" passed="{evaluation.passed}" score="{evaluation.overall_score}" verified="{evaluation.verification.verified}"/>
<improvements>{reflection.improvement_suggestions}</improvements>
<lessons>{reflection.lessons_to_remember}</lessons>"""
        result = structured_invoke(self.llm, LLMLearningOutput, prompt)

        promoted: List[KnowledgeCandidate] = []
        rejected = 0
        for c in result.candidates:
            if not self._accept(c, evaluation):
                rejected += 1
                continue
            save = (self.memory_manager.save_semantic if c.target_memory == "semantic"
                    else self.memory_manager.save_procedural)
            key = "topic" if c.target_memory == "semantic" else "domain"
            if save(c.content, **{key: c.domain}, source_score=evaluation.overall_score, user_id=user_id):
                promoted.append(c)
            else:
                rejected += 1  # near-duplicate of an existing memory

        return LearningOutcome(promoted_items=promoted, rejected_count=rejected, summary=result.summary)

    @staticmethod
    def _accept(c: KnowledgeCandidate, evaluation: EvaluationReport) -> bool:
        """Promotion gate.
        - Passed task: confidence >= 0.75.
        - Failed task: only procedural 'what to do differently' lessons with
          confidence >= 0.9. Facts learned from a failed run are not trusted.
        Memories that later fail to help are pruned by MemoryManager.record_outcome.
        """
        if evaluation.passed:
            return c.confidence >= 0.75
        return c.target_memory == "procedural" and c.confidence >= 0.9
