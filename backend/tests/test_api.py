from fastapi.testclient import TestClient

from src.api import app as api_module
from src.api.security import RateLimiter, user_id_for_key
from src.config.settings import get_settings


def test_health_and_auth(monkeypatch):
    with TestClient(api_module.app) as client:
        assert client.get("/health").json()["status"] == "ok"

        monkeypatch.setenv("API_KEYS", "secret1,secret2")
        get_settings.cache_clear()
        assert client.get("/memories", params={"query": "hello"}).status_code == 401
        r = client.get("/memories", params={"query": "hello"}, headers={"X-API-Key": "secret1"})
        assert r.status_code == 200 and r.json()["memory_count"] == 0


def test_user_ids_are_hashed_and_distinct():
    a, b = user_id_for_key("secret1"), user_id_for_key("secret2")
    assert a != b and "secret" not in a


def test_rate_limiter():
    import pytest
    from fastapi import HTTPException

    rl = RateLimiter()
    rl.check("u", limit=2)
    rl.check("u", limit=2)
    with pytest.raises(HTTPException) as e:
        rl.check("u", limit=2)
    assert e.value.status_code == 429


class _FakeSolve:
    """Streams like LangGraph with stream_mode=["updates", "values"]."""

    def __init__(self, name):
        self.name = name

    def stream(self, state, stream_mode):
        from src.evaluation.schemas import EvaluationReport, VerificationResult
        ev = EvaluationReport(task_completed=True, passed=True, accuracy_score=0.9, efficiency_score=0.9,
                              quality_score=0.9, overall_score=0.9, execution_time_sec=0.1,
                              verification=VerificationResult(verified=True), feedback="good")
        yield "updates", {"retrieve_memory": {"memory_context": "### Rules\n- use orders_v2", "memory_ids": ["m1"]}}
        yield "updates", {"planner": {"plan": ["1. do it"], "attempt": 1}}
        yield "updates", {"executor": {"tool_log": ["calculator({}) -> 42"], "execution_time_sec": 1.234}}
        yield "updates", {"evaluate": {"evaluation": ev}}
        yield "values", {"task": state.task, "final_output": f"answer from {self.name}", "evaluation": ev, "attempt": 1}


def _events(text):
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(l.split(": ", 1) for l in block.splitlines())
        out.append((lines["event"], __import__("json").loads(lines["data"])))
    return out


def test_stream_picks_mode_and_reports_steps():
    with TestClient(api_module.app) as client:
        graphs = client.app.state.graphs
        saved = dict(graphs)
        try:
            graphs["general"] = (_FakeSolve("general"), None)
            graphs["analyst"] = (_FakeSolve("analyst"), None)
            r = client.post("/run/stream", json={"task": "what is 6*7", "mode": "general", "learn": False})
            events = _events(r.text)
            steps = [d for e, d in events if e == "step"]
            assert [s["node"] for s in steps] == ["retrieve_memory", "planner", "executor", "evaluate"]
            assert steps[0]["items"] == ["use orders_v2"] and steps[2]["seconds"] == 1.2
            assert steps[2]["tool_calls"] == [{"name": "calculator", "result": "42"}]
            assert events[-1] == ("done", events[-1][1]) and events[-1][1]["final_output"] == "answer from general"
            r = client.post("/run/stream", json={"task": "revenue?", "mode": "analyst", "learn": False})
            assert _events(r.text)[-1][1]["final_output"] == "answer from analyst"
            assert client.post("/run/stream", json={"task": "x y z", "mode": "nope"}).status_code == 422
        finally:
            graphs.clear()
            graphs.update(saved)


def test_split_tool_call_ignores_type_hints_in_code():
    entry = 'run_python_code({"code": "def f(x) -> int:\n    return 1"}) -> exit 0, all tests passed'
    assert api_module._split_tool_call(entry) == {"name": "run_python_code", "result": "exit 0, all tests passed"}
