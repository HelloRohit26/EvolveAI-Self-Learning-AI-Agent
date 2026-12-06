import pytest

from benchmarks.checks import run_check
from src.evaluation.verifier import OutputVerifier
from src.tools.registry import calculator, safe_eval
from src.tools.sandbox import run_python


def test_safe_eval_math():
    assert safe_eval("(17 * 23) / 4") == 97.75
    assert safe_eval("sqrt(16) + 2**3") == 12.0


@pytest.mark.parametrize("expr", ["__import__('os')", "open('x')", "(1).__class__", "9**99999"])
def test_safe_eval_rejects_unsafe(expr):
    assert calculator.invoke({"expression": expr}).startswith("ERROR")


def test_sandbox_ok_error_and_timeout():
    assert run_python("print(2+2)").stdout.strip() == "4"
    bad = run_python("1/0")
    assert not bad.ok and bad.error_type == "ZeroDivisionError"
    slow = run_python("while True: pass", timeout=1)
    assert slow.timed_out


def test_verifier_cases():
    v = OutputVerifier()
    assert not v.verify("  ").verified
    assert v.verify("plain text answer").verified
    assert not v.verify("```python\ndef f(:\n```").verified
    crash = v.verify("```python\nraise ValueError('boom')\n```")
    assert not crash.verified and "crashed" in crash.errors[0]
    env = v.verify("```python\nimport not_a_real_pkg_xyz\n```")
    assert env.verified and env.warnings


def test_benchmark_checks():
    assert run_check("blah\nFINAL ANSWER: 42", {"type": "final_number", "expected": 42})[0]
    assert not run_check("42", {"type": "final_number", "expected": 42})[0]
    code = "```python\ndef add(a, b):\n    return a + b\n```"
    assert run_check(code, {"type": "python_tests", "tests": "assert add(1, 2) == 3"})[0]
    assert not run_check(code, {"type": "python_tests", "tests": "assert add(1, 2) == 4"})[0]
    assert run_check('["b", "a"]', {"type": "json_equals_set", "expected": ["a", "b"]})[0]
