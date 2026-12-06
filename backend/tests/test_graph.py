"""Graph behaviour with fake models: retries, best-attempt selection, tool loop, learning."""
from langchain_core.messages import AIMessage

from src.agent.graph import build_graph
from src.agent.nodes import AgentServices, PlanOutput
from src.agent.state import AgentState
from src.evaluation.schemas import EvaluationReport, VerificationResult
from src.learning.learner import LearningEngine
from src.learning.schemas import LearningOutcome
from src.memory.manager import MemoryManager
from src.reflection.schemas import ReflectionReport
from src.tools.registry import calculator


class _Invoker:
    def __init__(self, fn):
        self.fn = fn

    def invoke(self, x):
        return self.fn(x)


class FakeLLM:
    """Plans 2 steps; executor first calls the calculator tool, then answers."""

    def __init__(self):
        self.exec_calls = 0

    def with_structured_output(self, schema, include_raw=False):
        plan = PlanOutput(steps=["Compute it", "Answer"])
        return _Invoker(lambda _: {"parsed": plan, "raw": None, "parsing_error": None})

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.exec_calls += 1
        if self.exec_calls % 2 == 1:
            return AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "6*7"}, "id": "c1"}])
        return AIMessage(content=f"answer v{self.exec_calls // 2}")


def _report(score: float, passed: bool) -> EvaluationReport:
    return EvaluationReport(
        task_completed=passed, passed=passed, accuracy_score=score, efficiency_score=score,
        quality_score=score, overall_score=score, execution_time_sec=0.1,
        verification=VerificationResult(verified=True), feedback=f"feedback {score}",
    )


class FakeEvaluator:
    def __init__(self, scores):
        self.scores = list(scores)

    def evaluate(self, **kw):
        s = self.scores.pop(0)
        return _report(s, passed=s >= 0.7)


class FakeReflector:
    def reflect(self, **kw):
        self.seen_feedback = kw["attempt_feedback"]
        return ReflectionReport(root_cause="x", lessons_to_remember=["lesson"])


class FakeLearner:
    def learn(self, **kw):
        return LearningOutcome(summary="ok")


def _services(tmp_path, scores):
    mm = MemoryManager(persist_directory=str(tmp_path))
    return AgentServices(memory=mm, evaluator=FakeEvaluator(scores), reflector=FakeReflector(),
                         learner=FakeLearner(), tools=[calculator], llm=FakeLLM())


def test_retries_until_pass_and_uses_tools(tmp_path):
    svc = _services(tmp_path, [0.3, 0.8])
    res = build_graph(svc).invoke(AgentState(task="what is 6 times 7"))
    assert res["attempt"] == 2
    assert res["evaluation"].passed
    assert res["final_output"] == "answer v2"
    assert res["tool_log"] and "-> 42" in res["tool_log"][0]
    assert svc.reflector.seen_feedback == ["feedback 0.3"]  # reflection sees the failed attempt
    assert svc.memory.store.count() == 1  # episodic memory stored


def test_out_of_retries_returns_best_attempt(tmp_path):
    svc = _services(tmp_path, [0.5, 0.2, 0.4])  # MAX_RETRIES=2 -> 3 attempts, all fail
    res = build_graph(svc).invoke(AgentState(task="hard task"))
    assert res["attempt"] == 3
    assert res["evaluation"].overall_score == 0.5
    assert res["final_output"] == "answer v1"


def test_clean_pass_skips_reflection_and_memory_off_mode(tmp_path):
    svc = _services(tmp_path, [0.95])
    res = build_graph(svc).invoke(AgentState(task="easy", use_memory=False, learn=False))
    assert res["attempt"] == 1 and res.get("reflection") is None
    assert svc.memory.store.count() == 0


def test_learning_gate_rejects_facts_from_failed_tasks():
    from src.learning.schemas import KnowledgeCandidate
    fact = KnowledgeCandidate(target_memory="semantic", content="x", confidence=0.99, reason="r")
    rule = KnowledgeCandidate(target_memory="procedural", content="y", confidence=0.95, reason="r")
    failed, passed = _report(0.3, False), _report(0.9, True)
    assert not LearningEngine._accept(fact, failed)
    assert LearningEngine._accept(rule, failed)
    assert LearningEngine._accept(fact, passed)
