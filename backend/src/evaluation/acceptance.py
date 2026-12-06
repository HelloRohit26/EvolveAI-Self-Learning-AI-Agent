"""Acceptance checks: objective, declarative rules an output must satisfy.

They play the role a reviewer, CI pipeline or linter plays in a real team. When a
check fails, its `message` (e.g. "Zentra invoice IDs look like ZL-INV-2024-00007")
goes back to the agent as feedback, which is how it learns rules it could not know.
The benchmark uses the same checks as ground truth.

Check types:
  final_number   {"expected": 42, "tolerance": 0.01}   needs a 'FINAL ANSWER: <n>' line
  python_tests   {"tests": "assert f(1) == 2"}         runs the output's ```python blocks + tests
  python_assert  {"code": "assert 'x' in output"}      runs code with `output` (str) and as_json()
  json_equals    {"expected": {...}}
  json_equals_set{"expected": [...]}                   list equal ignoring order
  regex          {"pattern": "..."}                    full match on the stripped output
Every check may carry a "message" shown to the agent when it fails.
"""
import json
import re
from typing import List, Tuple

from src.tools.sandbox import run_python

CHECK_TYPES = {"final_number", "python_tests", "python_assert", "json_equals", "json_equals_set", "regex"}
CODE_CHECK_TYPES = {"python_tests", "python_assert"}


def extract_python_blocks(text: str) -> List[str]:
    return re.findall(r"```(?:python|py)\s*\n(.*?)```", text, flags=re.DOTALL)


def _strip_json(output: str) -> str:
    text = output.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    return fence.group(1).strip() if fence else text


def check_final_number(output: str, expected: float, tolerance: float = 1e-6) -> Tuple[bool, str]:
    m = re.findall(r"FINAL ANSWER:\s*(?:\$|INR|₹)?\s*(-?[\d,]*\.?\d+)", output, flags=re.IGNORECASE)
    if not m:
        return False, "no 'FINAL ANSWER: <number>' line"
    value = float(m[-1].replace(",", ""))
    return abs(value - expected) <= tolerance, f"got {value}, expected {expected}"


def check_python_tests(output: str, tests: str) -> Tuple[bool, str]:
    blocks = extract_python_blocks(output)
    if not blocks:
        return False, "no ```python block"
    code = "\n\n".join(blocks) + "\n\n# --- acceptance tests ---\n" + tests + "\nprint('ALL_TESTS_PASSED')\n"
    result = run_python(code, timeout=15)
    if result.ok and "ALL_TESTS_PASSED" in result.stdout:
        return True, "tests passed"
    tail = (result.stderr.strip().splitlines() or ["?"])[-1]
    return False, f"tests failed: {tail}"


_ASSERT_PRELUDE = '''import json, re
output = {output!r}
def as_json():
    text = output.strip()
    m = re.search(r"```(?:json)?\\s*(.*?)```", text, flags=re.DOTALL)
    return json.loads(m.group(1).strip() if m else text)
'''


def check_python_assert(output: str, code: str) -> Tuple[bool, str]:
    script = _ASSERT_PRELUDE.format(output=output) + "\n" + code + "\nprint('ASSERT_OK')\n"
    result = run_python(script, timeout=15)
    if result.ok and "ASSERT_OK" in result.stdout:
        return True, "ok"
    tail = (result.stderr.strip().splitlines() or ["?"])[-1]
    return False, tail[:200]


def check_json_equals_set(output: str, expected: list) -> Tuple[bool, str]:
    try:
        value = json.loads(_strip_json(output))
    except json.JSONDecodeError:
        return False, "output is not pure JSON"
    ok = isinstance(value, list) and sorted(map(str, value)) == sorted(expected)
    return ok, f"got {value}"


def check_json_equals(output: str, expected) -> Tuple[bool, str]:
    try:
        value = json.loads(_strip_json(output))
    except json.JSONDecodeError:
        return False, "output is not pure JSON"
    return value == expected, f"got {value}"


def check_regex(output: str, pattern: str) -> Tuple[bool, str]:
    ok = re.fullmatch(pattern, output.strip()) is not None
    return ok, f"got {output.strip()[:60]!r}"


def run_check(output: str, check: dict) -> Tuple[bool, str]:
    output = output or ""
    kind = check["type"]
    if kind == "final_number":
        return check_final_number(output, check["expected"], check.get("tolerance", 1e-6))
    if kind == "python_tests":
        return check_python_tests(output, check["tests"])
    if kind == "python_assert":
        return check_python_assert(output, check["code"])
    if kind == "json_equals_set":
        return check_json_equals_set(output, check["expected"])
    if kind == "json_equals":
        return check_json_equals(output, check["expected"])
    if kind == "regex":
        return check_regex(output, check["pattern"])
    raise ValueError(f"unknown check type {kind}")


def run_acceptance(output: str, checks: List[dict]) -> List[str]:
    """Return one human-readable error per failed check (empty list = all passed)."""
    errors = []
    for check in checks:
        ok, detail = run_check(output, check)
        if not ok:
            errors.append(f"{check.get('message', 'Acceptance check failed')} (detail: {detail})")
    return errors
