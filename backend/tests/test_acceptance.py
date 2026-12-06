"""Acceptance checks act like a reviewer: their messages reach the agent as feedback."""
from src.evaluation.acceptance import run_acceptance
from src.evaluation.verifier import OutputVerifier

RULE = {"type": "python_assert", "message": "IDs must start with ZL-", "code": "assert output.startswith('ZL-')"}


def test_failed_rule_message_is_reported():
    errors = run_acceptance("INV-1", [RULE])
    assert len(errors) == 1 and errors[0].startswith("IDs must start with ZL-")
    assert run_acceptance("ZL-1", [RULE]) == []


def test_verifier_includes_acceptance_failures():
    v = OutputVerifier()
    bad = v.verify("INV-1", [RULE])
    assert not bad.verified and "acceptance_checks" in bad.checks_run
    assert v.verify("ZL-1", [RULE]).verified
    assert v.verify("anything").verified  # no checks -> unaffected


def test_python_assert_handles_quotes_and_json():
    out = 'He said "hi" \'there\'\n```json\n{"a": 1}\n```'
    check = {"type": "python_assert", "code": "assert as_json() == {'a': 1}\nassert '\"hi\"' in output"}
    assert run_acceptance(out, [check]) == []
