"""The benchmark is only useful if its answer key is right. These tests prove it."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks.checks import run_check

DATA = json.loads((Path(__file__).parents[1] / "benchmarks" / "tasks.json").read_text(encoding="utf-8"))
ALL = DATA["train"] + DATA["test"]


def test_ids_unique():
    ids = [t["id"] for t in ALL]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("task", [t for t in ALL if t["check"]["type"] == "final_number"], ids=lambda t: t["id"])
def test_numeric_answers_match_reference(task):
    out = subprocess.run([sys.executable, "-c", task["reference_code"]], capture_output=True, text=True, check=True)
    assert run_check(f"FINAL ANSWER: {out.stdout.strip()}", task["check"])[0]


@pytest.mark.parametrize("task", [t for t in ALL if t["check"]["type"] == "python_tests"], ids=lambda t: t["id"])
def test_reference_solutions_pass_and_naive_fails(task):
    ok, detail = run_check(f"```python\n{task['reference']}\n```", task["check"])
    assert ok, detail
    # An empty stub must fail, otherwise the tests check nothing.
    assert not run_check("```python\npass\n```", task["check"])[0]


def test_format_checks():
    assert run_check('{"name": "Meera", "age": 29, "city": "Pune"}', DATA["train"][-2]["check"])[0]
    assert not run_check('{"name": "Meera", "age": "29", "city": "Pune"}', DATA["train"][-2]["check"])[0]
    assert run_check("Bright hot glowing star", DATA["train"][-1]["check"])[0]
    assert not run_check("Bright, hot star.", DATA["train"][-1]["check"])[0]


# ---------------------------------------------------------------- private suite
PRIVATE = json.loads((Path(__file__).parents[1] / "benchmarks" / "private_tasks.json").read_text(encoding="utf-8"))
PRIVATE_ALL = PRIVATE["train"] + PRIVATE["test"]


@pytest.mark.parametrize("task", PRIVATE_ALL, ids=lambda t: t["id"])
def test_private_reference_passes_and_naive_fails(task):
    """Reference answers follow the house rules; a sensible answer that ignores them must fail,
    which proves the rules cannot be guessed without memory."""
    assert all(run_check(task["reference_output"], c)[0] for c in task["checks"])
    assert not all(run_check(task["naive_output"], c)[0] for c in task["checks"])
    assert all(c.get("message") for c in task["checks"]), "every rule needs feedback text"


def test_private_rules_are_never_leaked_in_task_text():
    for t in PRIVATE_ALL:
        assert "ZL-INV" not in t["task"] and "Team Zentra" not in t["task"] and "DD-MM" not in t["task"]
