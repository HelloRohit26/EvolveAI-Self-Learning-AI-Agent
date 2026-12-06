"""Data-analyst agent: demo database, read-only SQL tools and the analyst benchmark's answer key."""
import json
import sqlite3
from pathlib import Path

import pytest

from data.make_demo_db import build
from src.tools.registry import make_sql_tools
from src.tools.sql_db import ReadOnlyDatabase

TASKS = json.loads((Path(__file__).parents[1] / "benchmarks" / "analyst_tasks.json").read_text(encoding="utf-8"))
ALL = TASKS["train"] + TASKS["test"]


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build(tmp_path_factory.mktemp("db") / "kirana.db")


@pytest.fixture(scope="module")
def tools(db_path):
    return {t.name: t for t in make_sql_tools(ReadOnlyDatabase(db_path, timeout_sec=2, max_rows=5))}


def _scalar(db_path, sql):
    con = sqlite3.connect(db_path)
    try:
        return con.execute(sql).fetchone()[0]
    finally:
        con.close()


# ------------------------------------------------------------------ demo database
def test_demo_db_is_deterministic(db_path, tmp_path):
    other = build(tmp_path / "again.db")
    sql = ALL[0]["reference_sql"]
    assert _scalar(db_path, sql) == _scalar(other, sql)


def test_demo_db_has_the_messy_parts(db_path):
    assert _scalar(db_path, "SELECT MAX(order_date) FROM orders") <= "2025-06-30"  # legacy table is frozen
    assert _scalar(db_path, "SELECT COUNT(*) FROM customers WHERE email LIKE '%@kiranacart.test'") > 0
    assert _scalar(db_path, "SELECT COUNT(DISTINCT status) FROM orders_v2") == 4
    assert _scalar(db_path, "SELECT MIN(price) FROM products") >= 1000  # paise, not rupees


# ------------------------------------------------------------------ read-only tools
def test_tools_explore_and_query(tools):
    assert "orders_v2" in tools["list_tables"].invoke({})
    desc = tools["describe_table"].invoke({"table": "orders_v2"})
    assert "delivered" in desc and "Sample rows" in desc
    assert "no table named" in tools["describe_table"].invoke({"table": "nope"})
    out = tools["run_sql"].invoke({"query": "SELECT status, COUNT(*) n FROM orders_v2 GROUP BY 1"})
    assert "| status | n |" in out


@pytest.mark.parametrize("sql", [
    "DELETE FROM customers", "UPDATE products SET price = 0", "DROP TABLE refunds",
    "INSERT INTO refunds VALUES (1, 1, 1, 'x')", "CREATE TABLE t (x)", "PRAGMA writable_schema = 1",
    "ATTACH 'evil.db' AS e", "SELECT 1; DELETE FROM customers",
])
def test_writes_are_blocked(tools, db_path, sql):
    before = _scalar(db_path, "SELECT COUNT(*) FROM customers")
    assert tools["run_sql"].invoke({"query": sql}).startswith("ERROR")
    assert _scalar(db_path, "SELECT COUNT(*) FROM customers") == before


def test_row_limit_and_timeout(tools):
    many = tools["run_sql"].invoke({"query": "SELECT order_id FROM orders_v2"})
    assert "more rows not shown" in many
    slow = tools["run_sql"].invoke({"query": "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) "
                                              "SELECT COUNT(*) FROM c"})
    assert "longer than" in slow


# ------------------------------------------------------------------ benchmark answer key
@pytest.mark.parametrize("task", ALL, ids=lambda t: t["id"])
def test_naive_query_gives_a_different_answer(task, db_path):
    expected = _scalar(db_path, task["reference_sql"])
    naive = _scalar(db_path, task["naive_sql"])
    assert expected is not None and abs(naive - expected) > task["check"]["tolerance"]
    assert task["check"]["message"].count("Kirana Cart rule") >= 2


REVENUE = [t for t in ALL if "base AS" in t["reference_sql"]]


@pytest.mark.parametrize("task", REVENUE, ids=lambda t: t["id"])
def test_every_revenue_rule_changes_the_answer(task, db_path):
    """Forgetting any single rule must produce a wrong answer, so each rule is worth learning."""
    ref = task["reference_sql"]
    expected = _scalar(db_path, ref)
    mutations = {
        "includes test bots": ref.replace("c.email NOT LIKE '%@kiranacart.test'", "1=1"),
        "counts every status": ref.replace("o.status = 'delivered'", "1=1"),
        "ignores refunds": ref.replace("(SELECT a FROM ref)", "0"),
        "forgets paise": ref.replace("/ 100.0", "/ 1.0"),
    }
    for name, sql in mutations.items():
        assert abs(_scalar(db_path, sql) - expected) > task["check"]["tolerance"], name
