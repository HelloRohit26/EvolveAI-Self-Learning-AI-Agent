"""Measure whether memory + learning actually make EVOLVE AI better.

  python -m benchmarks.run_benchmark                         # baseline vs learning, once
  python -m benchmarks.run_benchmark --repeats 3             # 3 runs, averaged (more trustworthy)
  python -m benchmarks.run_benchmark --mode baseline         # only the no-memory run
  python -m benchmarks.run_benchmark --limit 2               # quick, cheap smoke run
  python -m benchmarks.run_benchmark --only code             # only tasks whose id contains 'code'
  python -m benchmarks.run_benchmark --suite private         # Zentra Logistics house-rules suite

Suites:
  general  maths/code/format puzzles (tests the model's own skill)
  private  rules of a fictional company that no model knows. Training tasks get reviewer
           feedback (acceptance checks); test tasks get none, so they pass only if the
           agent remembered the rule. This is where memory should make a real difference.
  analyst  the product: business questions on the Kirana Cart database (read-only SQL tools).
           Same train-with-feedback / test-without-feedback design, with company metric
           definitions as the hidden rules. Answers come from reference SQL.

Every run uses a fresh temporary memory folder, so your real memory is never touched.
Results go to benchmarks/results/<timestamp>_<mode>.json.

Pass/fail comes from ground-truth checks (benchmarks/checks.py), not from the
agent's own judge. The report also shows how often the judge agreed.
"""
import argparse
import gc
import json
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from benchmarks.checks import run_check
from src.config.llm_calls import is_transient
from src.agent.graph import build_graph
from src.agent.nodes import AgentServices
from src.agent.state import AgentState

HERE = Path(__file__).parent


def log(msg: str) -> None:
    print(msg, flush=True)  # flush so progress shows live even when output is piped


# Windows consoles default to cp1252, which cannot print characters like '₹' or '—'
# that learned rules contain. Never let a print crash a 20-minute benchmark.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


SUITE_FILES = {"general": "tasks.json", "private": "private_tasks.json", "analyst": "analyst_tasks.json"}


def resolve_reference_answers(tasks: list) -> None:
    """Analyst tasks store reference SQL, not numbers: compute the expected answers from the
    database now, so the answer key always matches the data. Builds the demo DB if missing."""
    import sqlite3

    from data.make_demo_db import build
    from src.config.settings import get_settings

    db_path = get_settings().ANALYST_DB_PATH
    if not db_path.exists():
        log(f"Building demo database at {db_path} ...")
        build(db_path)
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        for t in tasks:
            if "reference_sql" in t:
                t["check"]["expected"] = con.execute(t["reference_sql"]).fetchone()[0]
    finally:
        con.close()


def task_checks(t: dict) -> list:
    return t.get("checks") or [t["check"]]


def score(output: str, checks: list) -> tuple[bool, str]:
    for c in checks:
        ok, detail = run_check(output, c)
        if not ok:
            return False, detail
    return True, "all checks passed"


def load_tasks(limit: int = 0, only: str = "", suite: str = "general") -> tuple[list, list]:
    data = json.loads((HERE / SUITE_FILES[suite]).read_text(encoding="utf-8"))
    train, test = data["train"], data["test"]
    if only:
        train = [t for t in train if only in t["id"]]
        test = [t for t in test if only in t["id"]]
    if limit:
        train, test = train[:limit], test[:limit]
    if suite == "analyst":
        resolve_reference_answers(train + test)
    return train, test


def configure_for_suite(suite: str) -> None:
    """Analyst suite: SQL tools on. Other suites: general tools (Python etc.), no database."""
    import os

    from src.config.settings import get_settings

    os.environ["ANALYST_MODE"] = "true" if suite == "analyst" else "false"
    get_settings.cache_clear()


MAX_CONSECUTIVE_SKIPS = 3


class ProviderUnavailable(RuntimeError):
    """Several tasks in a row could not reach the LLM (internet or provider down)."""


def run_tasks(agent, tasks, use_memory: bool, learn: bool, label: str, feedback: bool = False) -> list:
    """feedback=True passes each task's checks to the agent as acceptance checks (reviewer feedback)."""
    rows = []
    for i, t in enumerate(tasks, 1):
        start = time.perf_counter()
        output, ev, attempts, used_memories, error, skipped = "", None, 0, 0, None, False
        tool_calls = 0
        for task_try in range(2):  # provider outage: wait and run the whole task once more
            try:
                res = agent.invoke(AgentState(
                    task=t["task"], use_memory=use_memory, learn=learn,
                    acceptance_checks=task_checks(t) if feedback else [],
                ))
                output, ev = res.get("final_output") or "", res.get("evaluation")
                attempts, error = res.get("attempt", 0), None
                used_memories = len(res.get("memory_ids") or [])
                tool_calls = len(res.get("tool_log") or [])
                break
            except Exception as e:  # noqa: BLE001 - record and keep going
                error = f"{type(e).__name__}: {e}"
                skipped = is_transient(e)
                if not skipped:
                    break  # a real crash of our system counts as a failure
                if task_try == 0:
                    log(f"  ({t['id']}: provider unavailable, waiting 60s before one more try)")
                    time.sleep(60)
        if error:
            ok, detail = False, ("SKIPPED (provider error) " if skipped else "CRASH ") + error
        else:
            ok, detail, skipped = *score(output, task_checks(t)), False
        status = "skip" if skipped else ("pass" if ok else "fail")
        judge_passed = bool(ev and ev.passed)
        rows.append({
            "id": t["id"], "status": status, "passed": ok, "detail": detail, "judge_passed": judge_passed,
            "judge_score": ev.overall_score if ev else None, "attempts": attempts,
            "memories_used": used_memories, "tool_calls": tool_calls, "seconds": round(time.perf_counter() - start, 1),
        })
        log(f"  [{label} {i}/{len(tasks)}] {t['id']:<22} {status.upper()}  "
            f"attempts={attempts} mem={used_memories} tools={tool_calls} judge={'pass' if judge_passed else 'fail'}  {detail[:90]}")
        recent = rows[-MAX_CONSECUTIVE_SKIPS:]
        if len(recent) == MAX_CONSECUTIVE_SKIPS and all(r["status"] == "skip" for r in recent):
            raise ProviderUnavailable(detail)
    return rows


def summarize(all_rows: list) -> dict:
    # Tasks lost to provider outages say nothing about the agent: leave them out.
    rows = [r for r in all_rows if r.get("status") != "skip"]
    n = len(rows) or 1
    return {
        "tasks": len(rows),
        "skipped_provider_errors": len(all_rows) - len(rows),
        "pass_rate": round(sum(r["passed"] for r in rows) / n, 3),
        "first_try_pass_rate": round(sum(r["passed"] and r["attempts"] == 1 for r in rows) / n, 3),
        "avg_attempts": round(sum(r["attempts"] for r in rows) / n, 2),
        "judge_agreement": round(sum(r["passed"] == r["judge_passed"] for r in rows) / n, 3),
        "judge_false_pass": sum(r["judge_passed"] and not r["passed"] for r in rows),
        "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 1),
        "avg_tool_calls": round(sum(r.get("tool_calls", 0) for r in rows) / n, 1),
    }


def learned_memories(services) -> list:
    data = services.memory.store.collection.get(
        where={"memory_type": {"$in": ["semantic", "procedural"]}}, include=["documents", "metadatas"])
    return [f"[{m['memory_type']}] {d}" for d, m in zip(data["documents"], data["metadatas"])]


def run_mode(mode: str, train: list, test: list, suite: str = "general") -> dict:
    mem_dir = tempfile.mkdtemp(prefix=f"evolve_bench_{mode}_")
    services = AgentServices.create(memory_dir=mem_dir)
    try:
        agent = build_graph(services)
        log(f"\n=== {mode.upper()} ===")
        result: dict = {}
        if mode == "learning":
            log("Training pass (building memory)...")
            result["train"] = summarize(run_tasks(agent, train, True, True, "train",
                                                  feedback=(suite in ("private", "analyst"))))
            result["learned"] = learned_memories(services)
            log(f"Memories stored after training: {services.memory.store.count()} "
                f"({len(result['learned'])} learned rules/strategies)")
            for line in result["learned"]:
                log(f"    {line[:160]}")
            rows = run_tasks(agent, test, use_memory=True, learn=False, label="test")
        else:
            rows = run_tasks(agent, test, use_memory=False, learn=False, label="test")
        result.update(summary=summarize(rows), rows=rows)
        log(f"{mode} summary: {result['summary']}")
        return result
    finally:
        services.memory.close()
        gc.collect()
        for _ in range(5):  # Windows may hold the SQLite file for a moment
            shutil.rmtree(mem_dir, ignore_errors=True)
            if not Path(mem_dir).exists():
                break
            time.sleep(0.5)
        else:
            log(f"(could not delete temp memory folder {mem_dir})")


def mean_std(values: list) -> dict:
    return {"mean": round(statistics.mean(values), 3),
            "std": round(statistics.stdev(values), 3) if len(values) > 1 else 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["baseline", "learning", "both"], default="both")
    ap.add_argument("--repeats", type=int, default=1, help="repeat the whole experiment N times")
    ap.add_argument("--limit", type=int, default=0, help="only the first N tasks of each set")
    ap.add_argument("--only", default="", help="only tasks whose id contains this text")
    ap.add_argument("--suite", choices=list(SUITE_FILES), default="general")
    args = ap.parse_args()
    configure_for_suite(args.suite)

    train, test = load_tasks(args.limit, args.only, args.suite)
    modes = ["baseline", "learning"] if args.mode == "both" else [args.mode]
    report: dict = {"started": datetime.now().isoformat(timespec="seconds"), "mode": args.mode, "suite": args.suite,
                    "repeats": args.repeats, "train_tasks": len(train), "test_tasks": len(test), "runs": []}

    try:
        run_all(report, args, train, test, modes)
    except ProviderUnavailable as e:
        log(f"\nSTOPPED: {MAX_CONSECUTIVE_SKIPS} tasks in a row could not reach the AI provider "
            f"(internet or Google down). Results would be meaningless, so nothing was saved.\n"
            f"Last error: {str(e)[:200]}\nCheck your connection and run the benchmark again.")
        sys.exit(2)
    finish(report, args, modes)


def run_all(report: dict, args, train: list, test: list, modes: list) -> None:
    for r in range(1, args.repeats + 1):
        log(f"\n################ RUN {r}/{args.repeats} ################")
        report["runs"].append({mode: run_mode(mode, train, test, args.suite) for mode in modes})


def finish(report: dict, args, modes: list) -> None:
    # Aggregate across repeats
    agg: dict = {}
    for mode in modes:
        sums = [run[mode]["summary"] for run in report["runs"]]
        agg[mode] = {k: mean_std([s[k] for s in sums]) for k in
                     ("pass_rate", "first_try_pass_rate", "avg_attempts", "judge_agreement", "avg_seconds", "avg_tool_calls")}
        agg[mode]["judge_false_pass_total"] = sum(s["judge_false_pass"] for s in sums)
        agg[mode]["skipped_provider_errors_total"] = sum(s["skipped_provider_errors"] for s in sums)
    if len(modes) == 2:
        agg["learning_gain"] = {
            k: round(agg["learning"][k]["mean"] - agg["baseline"][k]["mean"], 3)
            for k in ("pass_rate", "first_try_pass_rate", "avg_attempts", "avg_seconds", "avg_tool_calls")
        }
    report["aggregate"] = agg

    log("\n================ RESULT ================")
    log(json.dumps(agg, indent=2))

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{datetime.now():%Y%m%d_%H%M%S}_{args.suite}_{args.mode}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log(f"Saved {out}")


if __name__ == "__main__":
    main()
