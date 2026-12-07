"""What the model writes when it builds a dashboard.

The model never writes the numbers shown on the dashboard. It writes SQL; the server
runs that SQL on the database, and the results become the charts. So a chart can be
wrong only if the query is wrong, and the query is shown next to every chart.
"""
from typing import List, Literal

from pydantic import BaseModel, Field

PanelKind = Literal["kpi", "gauge", "line", "area", "bar", "hbar", "stacked", "combo", "donut",
                    "treemap", "funnel", "radar", "scatter", "heatmap", "table"]
ValueFormat = Literal["inr", "number", "percent"]
PanelSize = Literal["quarter", "third", "half", "two_thirds", "full"]
Palette = Literal["indigo", "sunset", "forest", "ocean", "candy", "mono"]


class PanelPlan(BaseModel):
    id: str = Field(description="short snake_case id, unique in the dashboard")
    kind: PanelKind = Field(description=(
        "kpi = one headline number; gauge = one percentage against 100 (or against a `target` column); "
        "line/area = trend over time; bar = compare categories; hbar = ranking with long labels; "
        "stacked = categories split into parts (several y columns stacked); "
        "combo = bars for y[0] plus a line for y[1] on its own axis (e.g. revenue and growth %); "
        "donut = share of a whole (max 8 slices); treemap = share among many items (up to 30); "
        "funnel = ordered stages that shrink (x = stage, one y); radar = compare 3-12 dimensions "
        "for 1-3 series; scatter = relationship between two numbers (x and y both numeric, optional "
        "`label` column); heatmap = a value across two dimensions (x, group and one y); "
        "table = detail rows"))
    title: str = Field(description="what the panel shows, e.g. 'Net revenue by month'")
    why: str = Field(description="one sentence: what question this panel answers")
    sql: str = Field(description="ONE read-only SQLite SELECT/WITH statement")
    x: str = Field(default="", description="result column for the x axis / labels (not used for kpi)")
    y: List[str] = Field(default_factory=list,
                         description="result column(s) with the values; kpi uses the column 'value'")
    group: str = Field(default="", description="heatmap only: result column for the rows (x gives the columns)")
    format: ValueFormat = "number"
    size: PanelSize = Field(default="half", description=(
        "width in the dashboard grid: quarter (kpi), third, half, two_thirds, full. "
        "Give the most important chart two_thirds or full"))


class DashboardPlan(BaseModel):
    title: str
    palette: Palette = Field(default="indigo", description=(
        "colour mood that fits the topic: indigo (neutral business), sunset (festive, sales, growth), "
        "forest (health, retention, sustainability), ocean (operations, logistics, calm), "
        "candy (customers, marketing, playful), mono (finance, serious review)"))
    subtitle: str = Field(description="period and scope, e.g. 'Oct-Nov 2026, delivered orders, excl. test accounts'")
    approach: List[str] = Field(min_length=1, max_length=6,
                                description="how you will analyse this, as short first-person steps")
    panels: List[PanelPlan] = Field(min_length=3, max_length=10)


class SqlFix(BaseModel):
    sql: str
    note: str = Field(description="what was wrong and what you changed, one sentence")


class Annotation(BaseModel):
    panel_id: str
    x: str = Field(description="the exact x value (as shown in that panel's results) to pin the note to")
    note: str = Field(description="2-5 words, e.g. 'Diwali peak' or 'refund spike'")


class FollowUp(BaseModel):
    observations: List[str] = Field(default_factory=list, max_length=5,
                                    description="what stands out in the results so far")
    annotations: List[Annotation] = Field(default_factory=list, max_length=4, description=(
        "pins for the most notable points on existing line, area, bar, hbar, stacked or combo panels"))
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
