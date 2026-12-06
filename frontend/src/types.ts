export type PanelKind = "kpi" | "line" | "area" | "bar" | "hbar" | "donut" | "table";
export type ValueFormat = "inr" | "number" | "percent";

export interface PanelHeader {
  id: string;
  kind: PanelKind;
  title: string;
  why: string;
  drilldown: boolean;
}

export interface Panel extends PanelHeader {
  sql: string;
  x: string;
  y: string[];
  format: ValueFormat;
  repairs: string[];
  data: { columns: string[]; rows: (string | number | null)[][]; truncated: boolean };
}

export interface Finding {
  title: string;
  detail: string;
  tone: "positive" | "negative" | "neutral";
  panel_ids: string[];
}

export interface Insights {
  headline: string;
  summary: string;
  findings: Finding[];
  recommendations: string[];
  caveats: string[];
}

export type ActivityKind = "status" | "memory" | "plan" | "panel" | "repair" | "error" | "observe" | "insight" | "done" | "tool" | "check";

export interface Activity {
  id: number;
  kind: ActivityKind;
  text: string;
  detail?: string[];
}

export interface Rule {
  type: "semantic" | "procedural";
  text: string;
  uses: number;
}

export interface AnalystInfo {
  available: boolean;
  database: string;
  tables: { name: string; rows: number }[];
  rules: Rule[];
  memory_count: number;
}

export interface AnalystEvent {
  type: string;
  [key: string]: any;
}

export type Mode = "analyst" | "general";

export interface Evaluation {
  passed: boolean;
  overall_score: number;
  accuracy_score: number;
  quality_score: number;
  feedback: string;
}
