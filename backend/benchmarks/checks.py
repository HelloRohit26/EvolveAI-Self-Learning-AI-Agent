"""Ground-truth checkers for benchmark tasks (shared with the agent's acceptance checks)."""
from src.evaluation.acceptance import (  # noqa: F401 - re-exported for benchmark code/tests
    check_final_number,
    check_json_equals,
    check_json_equals_set,
    check_python_assert,
    check_python_tests,
    check_regex,
    run_acceptance,
    run_check,
)
