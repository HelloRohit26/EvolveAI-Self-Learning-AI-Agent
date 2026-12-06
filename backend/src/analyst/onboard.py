"""Onboard the analyst: like a new hire's first week, it answers a few practice questions,
a reviewer marks each answer right or wrong, and it keeps the company rules it learns.

    python -m src.analyst.onboard              # into the real memory (default user)

Uses the training questions of the analyst benchmark (their answers come from reference
SQL). Takes about 10 minutes. Run it once after building the demo database; the dashboard
then follows Kirana Cart's metric definitions without being told.
"""
from benchmarks.run_benchmark import configure_for_suite, learned_memories, load_tasks, log, run_tasks
from src.agent.graph import build_graph
from src.agent.nodes import AgentServices


def main() -> None:
    configure_for_suite("analyst")
    train, _ = load_tasks(suite="analyst")
    services = AgentServices.create()  # the real memory folder (MEMORY_DIR)
    try:
        agent = build_graph(services)
        log(f"Onboarding on {len(train)} practice questions (reviewer feedback on)...")
        rows = run_tasks(agent, train, use_memory=True, learn=True, label="onboard", feedback=True)
        passed = sum(r["passed"] for r in rows)
        log(f"\nPractice: {passed}/{len(rows)} answered correctly.")
        rules = learned_memories(services)
        log(f"Learned rules and strategies in memory: {len(rules)}")
        for line in rules:
            log(f"  {line[:160]}")
    finally:
        services.memory.close()


if __name__ == "__main__":
    main()
