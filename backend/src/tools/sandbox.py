"""Run untrusted Python in a separate, time-limited process.

This is process isolation, NOT a security sandbox: the code runs as your
user and can touch the network and filesystem. That is acceptable for local
development. For a public deployment run this inside a container
(e.g. Docker with --network none, read-only FS, CPU/memory limits) or a
hosted sandbox, or set ENABLE_CODE_TOOL=false.
"""
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

MAX_OUTPUT_CHARS = 4000


@dataclass
class RunResult:
    ok: bool
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def error_type(self) -> str | None:
        """Name of the exception that killed the script, if any (e.g. 'ZeroDivisionError')."""
        if self.ok or self.timed_out:
            return None
        for line in reversed(self.stderr.strip().splitlines()):
            head = line.split(":", 1)[0].strip()
            if head.endswith(("Error", "Exception", "Exit", "Interrupt")):
                return head.rsplit(".", 1)[-1]
        return "UnknownError"


def _clip(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + f"\n... [truncated {len(text) - MAX_OUTPUT_CHARS} chars]"


def run_python(code: str, timeout: float = 10.0) -> RunResult:
    with tempfile.TemporaryDirectory(prefix="evolve_sandbox_") as tmp:
        script = Path(tmp) / "snippet.py"
        script.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                # -I: isolated mode (ignores env vars, user site, script dir on sys.path)
                [sys.executable, "-I", str(script)],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return RunResult(ok=False, stdout=_clip(out), stderr=f"Timed out after {timeout}s", timed_out=True)
        return RunResult(
            ok=proc.returncode == 0,
            stdout=_clip(proc.stdout),
            stderr=_clip(proc.stderr),
        )
