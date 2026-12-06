"""Retry on provider outages and recovery from messy structured output."""
import pytest
from langchain_core.messages import AIMessage
from pydantic import BaseModel

from src.config.llm_calls import (
    StructuredOutputError, call_with_retry, extract_json_object, is_transient, structured_invoke,
)


class ProviderError(Exception):
    def __init__(self, code, msg=""):
        super().__init__(f"{code} {msg}")
        self.code = code


def test_is_transient():
    assert is_transient(ProviderError(503, "UNAVAILABLE"))
    assert is_transient(ProviderError(429))
    assert is_transient(RuntimeError("GoogleAPIError: 503 UNAVAILABLE. model overloaded"))
    assert is_transient(TimeoutError())
    assert not is_transient(ProviderError(400, "INVALID_ARGUMENT"))
    assert not is_transient(ProviderError(401))
    assert not is_transient(ValueError("bad schema"))
    # Real cases from a benchmark run when the Wi-Fi dropped (httpx errors are not ConnectionError)
    ConnectError = type("ConnectError", (Exception,), {})
    assert is_transient(ConnectError("[Errno 11001] getaddrinfo failed"))
    assert is_transient(ConnectError("[WinError 10065] A socket operation was attempted to an unreachable host"))
    assert is_transient(RuntimeError("[WinError 10054] An existing connection was forcibly closed"))
    # Real case: billing error whose help URL contains "project-unavailable"
    billing = RuntimeError(
        "Error calling model (PERMISSION_DENIED): 403 PERMISSION_DENIED. Your billing account has an "
        "outstanding balance. See https://ai.google.dev/docs/troubleshooting#project-unavailable")
    assert not is_transient(billing)
    # Wrapped error: the code lives on __cause__
    try:
        try:
            raise ProviderError(503, "UNAVAILABLE")
        except ProviderError as inner:
            raise RuntimeError("wrapper") from inner
    except RuntimeError as outer:
        assert is_transient(outer)


def test_retries_transient_then_succeeds():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise ProviderError(503, "UNAVAILABLE")
        return "ok"

    assert call_with_retry(flaky) == "ok" and len(calls) == 3


def test_does_not_retry_real_errors():
    calls = []

    def broken():
        calls.append(1)
        raise ProviderError(401, "bad key")

    with pytest.raises(ProviderError):
        call_with_retry(broken)
    assert len(calls) == 1


def test_gives_up_after_max_attempts():
    with pytest.raises(ProviderError):
        call_with_retry(lambda: (_ for _ in ()).throw(ProviderError(503)))


def test_extract_json_object():
    assert extract_json_object('Here is the JSON requested:{"a": 1}') == '{"a": 1}'
    assert extract_json_object('```json\n{"a": "x}y", "b": {"c": 2}}\n```') == '{"a": "x}y", "b": {"c": 2}}'
    assert extract_json_object('say \\"hi\\" {"q": "he said \\"}\\""} end') == '{"q": "he said \\"}\\""}'
    assert extract_json_object("no json here") is None


class Score(BaseModel):
    value: int


class FakeStructuredLLM:
    """Returns a queue of raw texts the way with_structured_output(include_raw=True) does."""

    def __init__(self, texts):
        self.texts = list(texts)

    def with_structured_output(self, schema, include_raw=False):
        return self

    def invoke(self, _):
        text = self.texts.pop(0)
        return {"raw": AIMessage(content=text), "parsed": None, "parsing_error": ValueError("Invalid json output")}


def test_structured_invoke_recovers_from_chatter():
    # This is the exact failure seen in the benchmark.
    llm = FakeStructuredLLM(['Here is the JSON requested:{"value": 7}'])
    assert structured_invoke(llm, Score, "p").value == 7


def test_structured_invoke_asks_again_then_fails_cleanly():
    assert structured_invoke(FakeStructuredLLM(["garbage", '{"value": 3}']), Score, "p").value == 3
    with pytest.raises(StructuredOutputError):
        structured_invoke(FakeStructuredLLM(["garbage", "still garbage"]), Score, "p")
