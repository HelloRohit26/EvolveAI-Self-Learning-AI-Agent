"""Resilient LLM calls.

- `call_with_retry`: retries temporary provider failures (503 overloaded, 429 rate
  limit, 5xx, timeouts) with exponential backoff. Real errors (bad key, bad request)
  are raised immediately.
- `structured_invoke`: asks for structured output, and if the model wraps its JSON in
  extra text ("Here is the JSON: {...}") it pulls the JSON out instead of crashing.
  If that also fails, it asks once more.
"""
import json
import logging
import random
import re
import time
from typing import Callable, Type, TypeVar

from pydantic import BaseModel, ValidationError

from src.config.settings import get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
_TRANSIENT_TEXT = re.compile(
    r"\b(408|429|500|502|503|504)\b|UNAVAILABLE|RESOURCE_EXHAUSTED|DEADLINE_EXCEEDED|"
    r"overloaded|high demand|timed? ?out|temporarily|"
    # network trouble on our side (Wi-Fi drop, DNS failure, reset connections)
    r"ConnectError|ConnectTimeout|ReadTimeout|WriteTimeout|PoolTimeout|ReadError|RemoteProtocolError|"
    r"getaddrinfo|name or service not known|unreachable|connection (reset|refused|aborted)|"
    r"forcibly closed|WinError 100\d\d",
    re.IGNORECASE,
)


class StructuredOutputError(RuntimeError):
    """The model did not return valid structured output, even after a retry."""


# Errors that will NOT fix themselves (bad key, billing, bad request). Checked first,
# because their messages can contain words like "unavailable" inside help URLs.
_PERMANENT_TEXT = re.compile(
    r"\b(400|401|403|404)\b|PERMISSION_DENIED|UNAUTHENTICATED|INVALID_ARGUMENT|NOT_FOUND|"
    r"billing|api key", re.IGNORECASE,
)


def is_transient(exc: BaseException) -> bool:
    """True for failures that usually go away if you wait and try again."""
    chain, e = [], exc
    while e is not None and len(chain) < 5:  # wrappers often hide the real error in __cause__
        chain.append(e)
        e = e.__cause__ or e.__context__
    for err in chain:
        for attr in ("code", "status_code"):
            code = getattr(err, attr, None)
            if isinstance(code, int) and 100 <= code < 600:
                return code in TRANSIENT_CODES
    text = " ".join(f"{type(err).__name__} {err}" for err in chain)
    if _PERMANENT_TEXT.search(text):
        return False
    if any(isinstance(err, (TimeoutError, ConnectionError)) for err in chain):
        return True
    return bool(_TRANSIENT_TEXT.search(text))


def call_with_retry(fn: Callable, *args, **kwargs):
    s = get_settings()
    attempts = s.LLM_MAX_ATTEMPTS
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - re-raised unless transient
            if attempt == attempts or not is_transient(exc):
                raise
            delay = s.LLM_RETRY_BASE_DELAY * (2 ** (attempt - 1)) * random.uniform(0.8, 1.2)
            logger.warning("LLM call failed (%s), retry %d/%d in %.1fs",
                           str(exc)[:80], attempt, attempts - 1, delay)
            time.sleep(delay)


def _raw_text(raw) -> str:
    if raw is None:
        return ""
    text = getattr(raw, "text", None)
    if isinstance(text, str):
        return text
    content = getattr(raw, "content", raw)
    return content if isinstance(content, str) else json.dumps(content, default=str)


def extract_json_object(text: str) -> str | None:
    """Find the first balanced {...} block in text (handles code fences and chatter)."""
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = text[start:i + 1]
                    try:
                        json.loads(candidate)
                        return candidate
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def structured_invoke(llm, schema: Type[T], prompt) -> T:
    """Invoke `llm` for `schema`, with transient-error retries and lenient JSON recovery."""
    runnable = llm.with_structured_output(schema, include_raw=True)
    last_error = None
    for _ in range(2):  # one extra ask if the output is unusable
        result = call_with_retry(runnable.invoke, prompt)
        if isinstance(result, schema):  # some implementations return the object directly
            return result
        parsed = result.get("parsed")
        if isinstance(parsed, schema):
            return parsed
        if isinstance(parsed, dict):
            try:
                return schema.model_validate(parsed)
            except ValidationError as e:
                last_error = e
        text = _raw_text(result.get("raw"))
        blob = extract_json_object(text)
        if blob:
            try:
                return schema.model_validate_json(blob)
            except ValidationError as e:
                last_error = e
        last_error = last_error or result.get("parsing_error")
        logger.warning("Unusable structured output for %s, asking again: %s",
                       schema.__name__, str(last_error)[:120])
    raise StructuredOutputError(f"{schema.__name__}: {last_error}")
