"""Tools the executor can call. Add new tools here and they are picked up automatically."""
import ast
import math
import operator
from datetime import datetime, timezone
from typing import List

from langchain_core.tools import BaseTool, tool

from src.config.settings import get_settings
from src.tools.sandbox import run_python

_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {
    name: getattr(math, name)
    for name in ("sqrt", "log", "log10", "log2", "exp", "sin", "cos", "tan",
                 "floor", "ceil", "factorial", "gcd", "comb", "perm")
}
_FUNCS.update(abs=abs, round=round, min=min, max=max)
_CONSTS = {"pi": math.pi, "e": math.e}


def safe_eval(expression: str) -> float | int:
    """Evaluate a math expression without eval(): only numbers, operators and math functions."""

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left, right = _eval(node.left), _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponent too large")
            return _BIN_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.Name) and node.id in _CONSTS:
            return _CONSTS[node.id]
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in _FUNCS and not node.keywords):
            return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
        raise ValueError(f"Unsupported expression element: {ast.dump(node)[:60]}")

    return _eval(ast.parse(expression, mode="eval"))


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. '(17 * 23) / 4 + sqrt(2)'.
    Use this instead of doing arithmetic in your head."""
    try:
        return str(safe_eval(expression))
    except Exception as e:  # noqa: BLE001 - error text goes back to the model
        return f"ERROR: {e}"


@tool
def run_python_code(code: str) -> str:
    """Run a Python 3 script and return its stdout/stderr. Use it to test code you
    wrote or to compute things. Print whatever you want to see. No input() available."""
    s = get_settings()
    result = run_python(code, timeout=s.CODE_TIMEOUT_SEC)
    parts = [f"exit_ok={result.ok}"]
    if result.stdout:
        parts.append(f"stdout:\n{result.stdout}")
    if result.stderr:
        parts.append(f"stderr:\n{result.stderr}")
    return "\n".join(parts)


@tool
def current_datetime() -> str:
    """Return the current UTC date and time in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def get_tools() -> List[BaseTool]:
    tools: List[BaseTool] = [calculator, current_datetime]
    if get_settings().ENABLE_CODE_TOOL:
        tools.append(run_python_code)
    return tools
