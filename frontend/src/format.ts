import type { ValueFormat } from "./types";

const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** Percent values may arrive as 0.23 or 23; treat anything within [-1, 1] as a fraction. */
function pct(v: number): number {
  return Math.abs(v) <= 1 ? v * 100 : v;
}

export function formatValue(v: unknown, format: ValueFormat): string {
  if (v === null || v === undefined || v === "") return "–";
  if (typeof v !== "number") return String(v);
  if (format === "inr") return `₹${Math.abs(v) >= 1000 ? inr0.format(v) : inr.format(v)}`;
  if (format === "percent") return `${pct(v).toFixed(1)}%`;
  return Number.isInteger(v) ? inr0.format(v) : inr.format(v);
}

/** In a table, a panel's format fits the money columns, not counts or percentages. */
export function columnFormat(column: string, panelFormat: ValueFormat): ValueFormat {
  const c = column.toLowerCase();
  if (/(pct|percent|growth|share|rate|ratio|margin)/.test(c)) return "percent";
  if (/(revenue|amount|value|price|aov|gmv|sales|refund|inr|rupee|spend)/.test(c)) return panelFormat === "percent" ? "inr" : panelFormat;
  if (/(units|count|qty|quantity|orders|customers|buyers|users|num|^n$|items|days)/.test(c)) return "number";
  return panelFormat;
}

/** Short form for axis ticks: ₹4.2L, ₹1.3Cr, 12K. */
export function formatCompact(v: number, format: ValueFormat): string {
  if (format === "percent") return `${pct(v).toFixed(0)}%`;
  const a = Math.abs(v);
  let s: string;
  if (format === "inr") {
    if (a >= 1e7) s = `${(v / 1e7).toFixed(1)}Cr`;
    else if (a >= 1e5) s = `${(v / 1e5).toFixed(1)}L`;
    else if (a >= 1e3) s = `${(v / 1e3).toFixed(1)}K`;
    else s = v.toFixed(0);
    return `₹${s.replace(".0", "")}`;
  }
  if (a >= 1e7) s = `${(v / 1e7).toFixed(1)}Cr`;
  else if (a >= 1e5) s = `${(v / 1e5).toFixed(1)}L`;
  else if (a >= 1e3) s = `${(v / 1e3).toFixed(1)}K`;
  else s = Number.isInteger(v) ? String(v) : v.toFixed(1);
  return s.replace(".0", "");
}

/** "net_revenue_inr" -> "Net revenue inr" */
export function humanize(col: string): string {
  const s = col.replace(/_/g, " ").trim();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** "2026-10" -> "Oct '26"; leaves anything else alone. */
export function formatLabel(v: unknown): string {
  if (typeof v === "string") {
    const m = /^(\d{4})-(\d{2})$/.exec(v);
    if (m) {
      const d = new Date(Number(m[1]), Number(m[2]) - 1, 1);
      return `${d.toLocaleString("en", { month: "short" })} '${m[1].slice(2)}`;
    }
    const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v);
    if (day) {
      const d = new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3]));
      return d.toLocaleString("en", { day: "numeric", month: "short" });
    }
  }
  return v === null || v === undefined ? "–" : String(v);
}
