"""What the model writes when it builds a dashboard.

The model never writes the numbers shown on the dashboard. It writes SQL; the server
runs that SQL on the database, and the results become the charts. So a chart can be
wrong only if the query is wrong, and the query is shown next to every chart.
"""
from typing import List, Literal

from pydantic import BaseModel, Field

PanelKind = Literal["kpi", "line", "area", "bar", "hbar", "donut", "table"]
ValueFormat = Literal["inr", "number", "percent"]


class PanelPlan(BaseModel):
    id: str = Field(description="short snake_case id, unique in the dashboard")
    kind: PanelKind = Field(description="kpi = one headline number; line/area = trend over time; "
                                        "bar = compare categories; hbar = ranking with long labels; "
                                        "donut = share of a whole (max 8 slices); table = detail rows")
    title: str = Field(description="what the panel shows, e.g. 'Net revenue by month'")
    why: str = Field(description="one sentence: what question this panel answers")
    sql: str = Field(description="ONE read-only SQLite SELECT/WITH statement")
    x: str = Field(default="", description="result column for the x axis / labels (not used for kpi)")
    y: List[str] = Field(default_factory=list,
                         description="result column(s) with the values; kpi uses the column 'value'")
    format: ValueFormat = "number"


class DashboardPlan(BaseModel):
    title: str
    subtitle: str = Field(description="period and scope, e.g. 'Oct-Nov 2026, delivered orders, excl. test accounts'")
    approach: List[str] = Field(min_length=1, max_length=6,
                                description="how you will analyse this, as short first-person steps")
    panels: List[PanelPlan] = Field(min_length=3, max_length=10)


class SqlFix(BaseModel):
    sql: str
    note: str = Field(description="what was wrong and what you changed, one sentence")


class FollowUp(BaseModel):
    observations: List[str] = Field(default_factory=list, max_length=5,
                                    description="what stands out in the results so far")
    panels: List[PanelPlan] = Field(default_factory=list, max_length=3,
                                    description="drill-down panels to explain what stands out; empty if none needed")


class Finding(BaseModel):
    title: str
    detail: str = Field(description="2-3 sentences with the exact numbers from the data")
    tone: Literal["positive", "negative", "neutral"] = "neutral"
    panel_ids: List[str] = Field(default_factory=list)


class Insights(BaseModel):
    headline: str = Field(description="the single most important takeaway, one sentence")
    summary: str = Field(description="executive summary, 3-5 sentences, numbers included")
    findings: List[Finding] = Field(min_length=1, max_length=6)
    recommendations: List[str] = Field(min_length=1, max_length=5)
    caveats: List[str] = Field(default_factory=list, max_length=4,
                               description="data limits or assumptions a reader must know")
