"""Dashboard analyst with a scripted fake model: planning, query repair, drill-down, report."""
import pytest

from data.make_demo_db import build
from src.analyst.dashboard import DashboardAgent, check_shape, valid_annotations
from src.analyst.schemas import Annotation, DashboardPlan, FollowUp, Insights, PanelPlan, SqlFix
from src.memory.manager import MemoryManager
from src.tools.sql_db import QueryError, ReadOnlyDatabase

REVENUE = ("SELECT ROUND(SUM(oi.quantity * oi.unit_price) / 100.0, 2) AS value FROM order_items oi "
           "JOIN orders_v2 o ON o.order_id = oi.order_id WHERE o.status = 'delivered' "
           "AND o.created_at LIKE '2026-10%'")
BY_MONTH = ("SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS orders FROM orders_v2 "
            "WHERE created_at >= '2026-01-01' GROUP BY 1 ORDER BY 1")


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return ReadOnlyDatabase(build(tmp_path_factory.mktemp("db") / "kirana.db"), timeout_sec=5, max_rows=50)


class _Invoker:
    def __init__(self, fn):
        self.fn = fn

    def invoke(self, prompt):
        return self.fn(prompt)


class ScriptedLLM:
    """Answers each structured request with the next scripted object of that schema."""

    def __init__(self, script):
        self.script = script
        self.prompts = []

    def with_structured_output(self, schema, include_raw=False):
        def answer(prompt):
            self.prompts.append((schema.__name__, prompt))
            return {"parsed": self.script[schema].pop(0), "raw": None, "parsing_error": None}
        return _Invoker(answer)


def _insights():
    return Insights(headline="Revenue grew", summary="Summary.", recommendations=["Do X"],
                    findings=[{"title": "Growth", "detail": "Up 10%.", "tone": "positive", "panel_ids": ["rev"]}])


def test_query_rows_and_guard(db):
    cols, rows, truncated = db.query_rows(BY_MONTH)
    assert cols == ["month", "orders"] and len(rows) == 11 and not truncated
    with pytest.raises(QueryError):
        db.query_rows("DELETE FROM customers")
    with pytest.raises(QueryError):
        db.query_rows("SELECT 1; SELECT 2")


def test_check_shape():
    kpi = PanelPlan(id="k", kind="kpi", title="t", why="w", sql="x")
    assert check_shape(kpi, ["value"], [(5,)]) is None
    assert "exactly 1 row" in check_shape(kpi, ["value"], [(1,), (2,)])
    assert "named `value`" in check_shape(kpi, ["total"], [(1,)])
    line = PanelPlan(id="l", kind="line", title="t", why="w", sql="x", x="month", y=["orders"])
    assert check_shape(line, ["month", "orders"], [("2026-01", 3)]) is None
    assert "not in the result" in check_shape(line, ["m", "orders"], [("2026-01", 3)])
    assert "numeric" in check_shape(line, ["month", "orders"], [("2026-01", "lots")])
    assert "0 rows" in check_shape(line, ["month", "orders"], [])


def test_full_run_repairs_bad_sql_drills_down_and_reports(db):
    plan = DashboardPlan(
        title="October review", subtitle="Oct 2026", approach=["Check revenue", "Check trend"],
        panels=[
            PanelPlan(id="rev", kind="kpi", title="Revenue", why="How much?", sql=REVENUE, format="inr"),
            PanelPlan(id="trend", kind="line", title="Orders by month", why="Trend?",
                      sql="SELECT month FROM no_such_table", x="month", y=["orders"]),
            PanelPlan(id="rev", kind="table", title="Same id again", why="dup", sql="SELECT * FROM products"),
        ])
    llm = ScriptedLLM({
        DashboardPlan: [plan],
        SqlFix: [SqlFix(sql=BY_MONTH, note="used orders_v2")],
        FollowUp: [FollowUp(observations=["Orders jump in October"], panels=[
            PanelPlan(id="trend", kind="bar", title="Orders by channel", why="Why the jump?",
                      sql="SELECT channel, COUNT(*) AS n FROM orders_v2 GROUP BY 1", x="channel", y=["n"])])],
        Insights: [_insights()],
    })
    events = list(DashboardAgent(llm, db).run("How did October go?", use_memory=False))
    types = [e["type"] for e in events]
    assert types[-1] == "done" and "insights" in types and "observations" in types

    panels = [e["panel"] for e in events if e["type"] == "panel"]
    ids = [p["id"] for p in panels]
    assert len(ids) == len(set(ids)) == 4          # duplicate ids renamed, drill-down added
    trend = next(p for p in panels if p["title"] == "Orders by month")
    assert trend["repairs"] == ["used orders_v2"] and trend["sql"] == BY_MONTH
    assert any(p["drilldown"] for p in panels)
    rev = next(p for p in panels if p["kind"] == "kpi")
    assert rev["data"]["rows"][0][0] > 0           # the number came from the database, not the model

    report = events[-1]["report_markdown"]
    assert "# October review" in report and "Revenue grew" in report and BY_MONTH in report


def test_unfixable_panel_is_reported_not_fatal(db):
    plan = DashboardPlan(title="t", subtitle="s", approach=["a"], panels=[
        PanelPlan(id="ok", kind="kpi", title="Revenue", why="w", sql=REVENUE),
        PanelPlan(id="bad", kind="kpi", title="Broken", why="w", sql="SELECT nope"),
        PanelPlan(id="ok2", kind="kpi", title="Orders", why="w", sql="SELECT COUNT(*) AS value FROM orders_v2"),
    ])
    llm = ScriptedLLM({DashboardPlan: [plan], SqlFix: [SqlFix(sql="SELECT still_nope", note="n")] * 2,
                       FollowUp: [FollowUp()], Insights: [_insights()]})
    events = list(DashboardAgent(llm, db).run("q", use_memory=False))
    errors = [e for e in events if e["type"] == "panel_error"]
    assert [e["id"] for e in errors] == ["bad"]
    assert events[-1]["type"] == "done"


def test_learned_rules_reach_the_planner(db, tmp_path):
    memory = MemoryManager(persist_directory=str(tmp_path / "mem"))
    try:
        memory.save_semantic("For Kirana Cart, order_items.unit_price and refunds amounts are in paise; divide by 100.",
                             topic="Kirana Cart", source_score=0.9)
        plan = DashboardPlan(title="t", subtitle="s", approach=["a"], panels=[
            PanelPlan(id=f"k{i}", kind="kpi", title="Revenue", why="w", sql=REVENUE) for i in range(3)])
        llm = ScriptedLLM({DashboardPlan: [plan], FollowUp: [FollowUp()], Insights: [_insights()]})
        events = list(DashboardAgent(llm, db, memory).run("Show me Kirana Cart sales"))
        assert any("paise" in r for r in events[1]["rules"])
        assert "paise" in llm.prompts[0][1]
    finally:
        memory.close()


def test_only_data_rules_are_used():
    from src.analyst.dashboard import is_data_rule, mentions_table
    tables = ["orders_v2", "refunds", "customers"]
    assert mentions_table("Always use orders_v2, never the legacy table.", tables)
    assert not mentions_table("Use orders_v2x", tables)
    assert is_data_rule("Pre-aggregate child tables before a JOIN.", tables)
    assert is_data_rule("Run the final SQL before reporting it.", tables)
    assert not is_data_rule("In Python, prefer str.casefold() for case-insensitive comparisons.", tables)


def test_python_tips_do_not_reach_the_dashboard(db, tmp_path):
    memory = MemoryManager(persist_directory=str(tmp_path / "mem2"))
    try:
        memory.save_semantic("In Python, math.isqrt is exact for integer square roots.", source_score=0.9)
        memory.save_semantic("Kirana Cart revenue must use orders_v2 with status delivered.", source_score=0.9)
        rules = DashboardAgent(ScriptedLLM({}), db, memory)._house_rules("Show revenue", "default")
        assert any("orders_v2" in r for r in rules)
        assert not any("isqrt" in r for r in rules)
    finally:
        memory.close()


def test_python_join_is_not_a_sql_rule():
    from src.analyst.dashboard import is_data_rule
    assert not is_data_rule("When stripping whitespace, use ''.join(s.split()).", ["orders_v2"])
    assert not is_data_rule("In Python, build the query string with f-strings.", ["orders_v2"])


def _p(kind, **kw):
    return PanelPlan(id="p", kind=kind, title="t", why="w", sql="SELECT 1", **kw)


def test_check_shape_rich_kinds():
    gauge = _p("gauge")
    assert check_shape(gauge, ["value", "target"], [(42.5, 60)]) is None
    assert "exactly 1 row" in check_shape(gauge, ["value"], [(1,), (2,)])

    combo = _p("combo", x="m", y=["rev", "growth"])
    assert check_shape(combo, ["m", "rev", "growth"], [("2026-01", 10, 0.2)]) is None
    assert "exactly 2" in check_shape(_p("combo", x="m", y=["rev"]), ["m", "rev"], [("a", 1)])

    assert "2 or more" in check_shape(_p("stacked", x="m", y=["a"]), ["m", "a"], [("x", 1)])
    assert check_shape(_p("stacked", x="m", y=["a", "b"]), ["m", "a", "b"], [("x", 1, 2)]) is None

    radar = _p("radar", x="d", y=["s"])
    assert "3-12" in check_shape(radar, ["d", "s"], [("a", 1), ("b", 2)])
    assert check_shape(radar, ["d", "s"], [("a", 1), ("b", 2), ("c", 3)]) is None

    scatter = _p("scatter", x="orders", y=["revenue"])
    assert check_shape(scatter, ["label", "orders", "revenue"], [("Pune", 3, 9.5)]) is None
    assert "numeric x" in check_shape(scatter, ["label", "orders", "revenue"], [("Pune", "three", 9.5)])

    heat = _p("heatmap", x="weekday", group="city", y=["orders"])
    assert check_shape(heat, ["weekday", "city", "orders"], [("Mon", "Pune", 4)]) is None
    assert "group" in check_shape(_p("heatmap", x="weekday", y=["orders"]), ["weekday", "city", "orders"], [("Mon", "Pune", 4)])

    assert "at most 8" in check_shape(_p("funnel", x="s", y=["n"]), ["s", "n"], [(str(i), i) for i in range(9)])
    assert "at most 30" in check_shape(_p("treemap", x="s", y=["n"]), ["s", "n"], [(str(i), i) for i in range(31)])


def test_annotations_only_pin_real_points():
    built = [{"id": "trend", "kind": "line", "x": "month",
              "data": {"columns": ["month", "rev"], "rows": [["2026-10", 5], ["2026-11", 9]]}},
             {"id": "share", "kind": "donut", "x": "city",
              "data": {"columns": ["city", "rev"], "rows": [["Pune", 3]]}}]
    pins = valid_annotations([
        Annotation(panel_id="trend", x="2026-11", note="Diwali peak"),
        Annotation(panel_id="trend", x="2026-11", note="duplicate"),      # same point twice
        Annotation(panel_id="trend", x="2027-01", note="made up month"),  # not in the data
        Annotation(panel_id="share", x="Pune", note="donut"),             # kind cannot show pins
        Annotation(panel_id="nope", x="2026-10", note="no panel"),
    ], built)
    assert pins == [{"panel_id": "trend", "x": "2026-11", "note": "Diwali peak"}]


def test_plan_palette_sizes_and_pins_reach_the_ui(db):
    plan = DashboardPlan(
        title="T", subtitle="S", approach=["a"], palette="sunset",
        panels=[PanelPlan(id="rev", kind="kpi", title="Revenue", why="w", sql=REVENUE, size="quarter"),
                PanelPlan(id="trend", kind="line", title="Orders", why="w", sql=BY_MONTH, x="month",
                          y=["orders"], size="full"),
                PanelPlan(id="rev2", kind="gauge", title="Share", why="w", sql="SELECT 42.0 AS value", format="percent")])
    llm = ScriptedLLM({
        DashboardPlan: [plan],
        FollowUp: [FollowUp(annotations=[Annotation(panel_id="trend", x="2026-10", note="Festive jump"),
                                         Annotation(panel_id="trend", x="1999-01", note="fake")])],
        Insights: [_insights()],
    })
    events = list(DashboardAgent(llm, db).run("q", use_memory=False))
    first = next(e for e in events if e["type"] == "plan")
    assert first["palette"] == "sunset"
    assert [p["size"] for p in first["panels"]] == ["quarter", "full", "half"]
    pins = next(e for e in events if e["type"] == "annotations")["items"]
    assert pins == [{"panel_id": "trend", "x": "2026-10", "note": "Festive jump"}]
    gauge = next(e["panel"] for e in events if e["type"] == "panel" and e["panel"]["kind"] == "gauge")
    assert gauge["y"] == ["value"] and gauge["data"]["rows"] == [[42.0]]
