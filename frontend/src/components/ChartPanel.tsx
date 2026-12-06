import { motion } from "framer-motion";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { columnFormat, formatCompact, formatLabel, formatValue, humanize } from "../format";
import type { Panel } from "../types";
import { SqlToggle } from "./SqlToggle";

export const SERIES = ["#4B4BF5", "#E5489A", "#141414", "#9AD14B", "#F59E42", "#1FB5A6", "#8B5CF6", "#8C8FA3"];

const AXIS = { stroke: "#8C8FA3", fontSize: 11, tickLine: false, axisLine: false } as const;
const ANIM = { isAnimationActive: true, animationDuration: 1400, animationEasing: "ease-out" as const };

function toRecords(panel: Panel) {
  const { columns, rows } = panel.data;
  return rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
}

function ChartTooltip({ active, payload, label, format }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="tip">
      <div className="tip-label">{formatLabel(label ?? payload[0]?.name)}</div>
      {payload.map((p: any) => (
        <div key={p.dataKey ?? p.name} className="tip-row">
          <span className="dot" style={{ background: p.color ?? p.payload?.fill }} />
          <span>{humanize(String(p.dataKey === "value" && p.name ? p.name : p.dataKey ?? p.name))}</span>
          <b>{formatValue(p.value, format)}</b>
        </div>
      ))}
    </div>
  );
}

function Legend({ keys }: { keys: string[] }) {
  if (keys.length < 2) return null;
  return (
    <div className="legend">
      {keys.map((k, i) => (
        <span key={k}>
          <span className="dot" style={{ background: SERIES[i % SERIES.length] }} />
          {humanize(k)}
        </span>
      ))}
    </div>
  );
}

function Chart({ panel }: { panel: Panel }) {
  const data = toRecords(panel);
  const ys = panel.y.length ? panel.y : panel.data.columns.filter((c) => c !== panel.x);
  const fmt = panel.format;
  const tick = (v: number) => formatCompact(v, fmt);
  const tip = <Tooltip content={<ChartTooltip format={fmt} />} cursor={{ fill: "rgba(75,75,245,0.06)", stroke: "rgba(20,20,20,0.35)", strokeDasharray: "4 4" }} />;

  if (panel.kind === "line" || panel.kind === "area") {
    const filled = panel.kind === "area" || ys.length === 1;
    const Wrapper: any = filled ? AreaChart : LineChart;
    return (
      <ResponsiveContainer width="100%" height={260}>
        <Wrapper data={data} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <defs>
            {ys.map((k, i) => (
              <linearGradient key={k} id={`g-${panel.id}-${i}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={SERIES[i % SERIES.length]} stopOpacity={0.28} />
                <stop offset="100%" stopColor={SERIES[i % SERIES.length]} stopOpacity={0} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke="rgba(20,20,20,0.07)" strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey={panel.x} {...AXIS} tickFormatter={formatLabel} minTickGap={16} />
          <YAxis {...AXIS} tickFormatter={tick} width={58} />
          {tip}
          {ys.map((k, i) =>
            filled ? (
              <Area key={k} type="monotone" dataKey={k} stroke={SERIES[i % SERIES.length]} strokeWidth={2.5}
                fill={`url(#g-${panel.id}-${i})`} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: "#141414", fill: "#fff" }}
                {...ANIM} animationBegin={i * 250} />
            ) : (
              <Line key={k} type="monotone" dataKey={k} stroke={SERIES[i % SERIES.length]} strokeWidth={2.5}
                dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: "#141414", fill: "#fff" }} {...ANIM} animationBegin={i * 250} />
            ),
          )}
        </Wrapper>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "bar" || panel.kind === "hbar") {
    const horizontal = panel.kind === "hbar";
    const single = ys.length === 1;
    return (
      <ResponsiveContainer width="100%" height={horizontal ? Math.max(220, data.length * 34) : 260}>
        <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"}
          margin={{ top: 10, right: 16, left: 0, bottom: 0 }} barCategoryGap="22%">
          <defs>
            {SERIES.map((c, i) => (
              <linearGradient key={c} id={`b-${panel.id}-${i}`} x1="0" y1="0" x2={horizontal ? "1" : "0"} y2={horizontal ? "0" : "1"}>
                <stop offset="0%" stopColor={c} stopOpacity={horizontal ? 0.8 : 1} />
                <stop offset="100%" stopColor={c} stopOpacity={horizontal ? 1 : 0.8} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke="rgba(20,20,20,0.07)" strokeDasharray="3 5" horizontal={!horizontal} vertical={horizontal} />
          {horizontal ? (
            <>
              <XAxis type="number" {...AXIS} tickFormatter={tick} />
              <YAxis type="category" dataKey={panel.x} {...AXIS} width={120} tickFormatter={formatLabel} />
            </>
          ) : (
            <>
              <XAxis dataKey={panel.x} {...AXIS} tickFormatter={formatLabel} interval={0} angle={data.length > 8 ? -30 : 0}
                textAnchor={data.length > 8 ? "end" : "middle"} height={data.length > 8 ? 56 : 30} />
              <YAxis {...AXIS} tickFormatter={tick} width={58} />
            </>
          )}
          {tip}
          {ys.map((k, i) => (
            <Bar key={k} dataKey={k} radius={horizontal ? [0, 6, 6, 0] : [6, 6, 0, 0]} {...ANIM} animationBegin={i * 200}
              fill={`url(#b-${panel.id}-${i % SERIES.length})`}>
              {single && data.map((_, j) => <Cell key={j} fill={`url(#b-${panel.id}-${j % SERIES.length})`} />)}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "donut") {
    const key = ys[0];
    const total = data.reduce((s, d) => s + (Number(d[key]) || 0), 0);
    return (
      <div className="donut">
        <ResponsiveContainer width="100%" height={240}>
          <PieChart>
            <Pie data={data} dataKey={key} nameKey={panel.x} innerRadius="62%" outerRadius="88%" paddingAngle={2}
              stroke="#fff" strokeWidth={2} {...ANIM} animationDuration={1200}>
              {data.map((_, i) => <Cell key={i} fill={SERIES[i % SERIES.length]} />)}
            </Pie>
            {tip}
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center">
          <div className="donut-total">{formatCompact(total, panel.format)}</div>
          <div className="donut-sub">total</div>
        </div>
        <div className="donut-legend">
          {data.map((d, i) => (
            <div key={i} className="donut-item">
              <span className="dot" style={{ background: SERIES[i % SERIES.length] }} />
              <span className="donut-name">{formatLabel(d[panel.x])}</span>
              <b>{total ? ((Number(d[key]) / total) * 100).toFixed(1) : 0}%</b>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // table
  const { columns, rows } = panel.data;
  return (
    <div className="table-wrap" data-lenis-prevent>
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c}>{humanize(c)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <motion.tr key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.03 * i }}>
              {r.map((v, j) => (
                <td key={j} className={typeof v === "number" ? "num" : ""}>
                  {typeof v === "number" ? formatValue(v, columnFormat(columns[j], panel.format)) : formatLabel(v)}
                </td>
              ))}
            </motion.tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChartPanel({ panel, index }: { panel: Panel; index: number }) {
  const wide = panel.kind === "line" || panel.kind === "area" || panel.kind === "table" ||
    (panel.kind === "bar" && panel.data.rows.length > 8);
  const ys = panel.y.length ? panel.y : panel.data.columns.filter((c) => c !== panel.x);
  return (
    <motion.div
      className={`card chart ${wide ? "wide" : ""} ${panel.drilldown ? "drill" : ""}`}
      layout
      initial={{ opacity: 0, y: 48, rotate: index % 2 ? 1.2 : -1.2, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, rotate: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 140, damping: 18, delay: index * 0.04 }}
    >
      <div className="chart-head">
        <div>
          <h3>{panel.title}</h3>
          <p className="muted">{panel.why}</p>
        </div>
        {panel.kind !== "donut" && panel.kind !== "table" && <Legend keys={ys} />}
      </div>
      <Chart panel={panel} />
      <SqlToggle panel={panel} />
    </motion.div>
  );
}

export function PanelSkeleton({ title, kind, index }: { title: string; kind: string; index: number }) {
  const kpi = kind === "kpi";
  return (
    <motion.div
      className={`card skeleton ${kpi ? "kpi" : "chart"} ${kind === "line" || kind === "area" ? "wide" : ""}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ delay: index * 0.05 }}
    >
      <div className="sk-title">{title}</div>
      <div className={`sk-body ${kpi ? "sk-kpi" : ""}`}>
        <div className="shimmer" />
      </div>
    </motion.div>
  );
}
