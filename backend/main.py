"""Interactive CLI for EVOLVE AI.  Run:  python main.py"""
import logging

from src.agent.graph import build_graph
from src.agent.state import AgentState
from src.config.settings import get_settings


def print_result(result: dict) -> None:
    print("--- PLAN (final attempt) ---")
    for step in result.get("plan", []):
        print(step)

    if result.get("tool_log"):
        print("\n--- TOOL CALLS (last attempt) ---")
        for line in result["tool_log"]:
            print(f"  {line}")

    print("\n--- FINAL OUTPUT ---")
    print(result.get("final_output"))

    ev = result.get("evaluation")
    if ev:
        print("\n--- EVALUATION ---")
        print(f"Passed         : {ev.passed}  (attempts used: {result.get('attempt', 1)})")
        print(f"Overall Score  : {ev.overall_score} (Acc {ev.accuracy_score}, "
              f"Eff {ev.efficiency_score}, Qual {ev.quality_score})")
        print(f"Verification   : {ev.verification.verified} checks={ev.verification.checks_run}")
        for w in ev.verification.warnings:
            print(f"  warning: {w}")
        print(f"Feedback       : {ev.feedback}")

    ref = result.get("reflection")
    if ref:
        print("\n--- REFLECTION ---")
        print(f"Root Cause     : {ref.root_cause}")
        for item in ref.lessons_to_remember:
            print(f"  - {item}")
    elif ev and ev.passed:
        print("\n(Reflection skipped: clean first-attempt pass.)")

    learn = result.get("learning")
    if learn:
        print("\n--- LEARNING ---")
        print(f"Promoted {len(learn.promoted_items)}, rejected {learn.rejected_count}")
        for item in learn.promoted_items:
            print(f"  -> [{item.target_memory.upper()} conf={item.confidence}] ({item.domain}): {item.content}")


def run_evolve_ai() -> None:
    logging.basicConfig(level=get_settings().LOG_LEVEL.upper(),
                        format="%(levelname)s %(name)s: %(message)s")
    agent = build_graph()
    print("=== EVOLVE AI - self-improving agent ===  (type 'exit' to quit)\n")
    while True:
        task = input("Enter a task: ").strip()
        if not task:
            continue
        if task.lower() == "exit":
            break
        try:
            result = agent.invoke(AgentState(task=task))
        except Exception as e:  # noqa: BLE001 - keep the CLI alive
            print(f"\n[ERROR] {type(e).__name__}: {e}\n")
            continue
        print_result(result)
        print("=" * 60 + "\n")


if __name__ == "__main__":
    run_evolve_ai()
