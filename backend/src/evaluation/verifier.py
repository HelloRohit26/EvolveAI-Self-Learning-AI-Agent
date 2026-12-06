"""Objective checks on the agent's output that do not rely on an LLM's opinion."""
import ast
import re
from typing import List

from src.config.settings import get_settings
from src.evaluation.acceptance import run_acceptance
from src.evaluation.schemas import VerificationResult
from src.tools.sandbox import run_python

# Runtime failures that usually mean "this snippet needs an environment we don't have",
# not "the code is wrong". Reported as warnings instead of errors.
_ENVIRONMENT_ERRORS = {"ModuleNotFoundError", "ImportError", "EOFError", "FileNotFoundError"}


class OutputVerifier:
    def extract_python_blocks(self, text: str) -> List[str]:
        """Pull ```python ... ``` (or ```py) blocks out of markdown output."""
        return re.findall(r"```(?:python|py)\s*\n(.*?)```", text, flags=re.DOTALL)

    def verify(self, output: str, acceptance_checks: List[dict] | None = None) -> VerificationResult:
        checks: List[str] = ["non_empty_check"]
        errors: List[str] = []
        warnings: List[str] = []

        if not output or not output.strip():
            return VerificationResult(verified=False, checks_run=checks, errors=["Output is empty."])

        blocks = self.extract_python_blocks(output)
        if blocks:
            checks.append("python_syntax_check")
            parsed_ok = []
            for idx, code in enumerate(blocks, start=1):
                try:
                    ast.parse(code)
                    parsed_ok.append((idx, code))
                except SyntaxError as e:
                    errors.append(f"Code block #{idx} SyntaxError on line {e.lineno}: {e.msg}")

            s = get_settings()
            if s.ENABLE_CODE_TOOL and parsed_ok:
                checks.append("python_runtime_check")
                for idx, code in parsed_ok:
                    result = run_python(code, timeout=s.CODE_TIMEOUT_SEC)
                    if result.ok:
                        continue
                    last_line = (result.stderr.strip().splitlines() or ["?"])[-1]
                    if result.timed_out:
                        warnings.append(f"Code block #{idx} timed out (may be waiting on a server/loop).")
                    elif result.error_type in _ENVIRONMENT_ERRORS:
                        warnings.append(f"Code block #{idx} needs environment: {last_line}")
                    else:
                        errors.append(f"Code block #{idx} crashed at runtime: {last_line}")

        if acceptance_checks:
            checks.append("acceptance_checks")
            errors.extend(run_acceptance(output, acceptance_checks))

        return VerificationResult(verified=not errors, checks_run=checks, errors=errors, warnings=warnings)
