import { motion } from "framer-motion";
import { useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ReferenceDot,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  Treemap,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { columnFormat, formatCompact, formatLabel, formatValue, humanize } from "../format";
import { panelSize, usePalette } from "../palettes";
import type { Annotation, Panel } from "../types";
import { Funnel, Gauge, Heatmap } from "./CustomCharts";
import { PanelCard } from "./PanelCard";
import { SqlToggle } from "./SqlToggle";

const AXIS = { stroke: "#8C8FA3", fontSize: 11, tickLine: false, axisLine: false } as const;
const GRID = "rgba(20,20,20,0.07)";
const ANIM = { isAnimationActive: true, animationDuration: 1400, animationEasing: "ease-out" as const };

function toRecords(panel: Panel) {
  const { columns, rows } = panel.data;
  return rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
}

function ChartTooltip({ active, payload, label, format, formats }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="tip">
      <div className="tip-label">{formatLabel(label ?? payload[0]?.payload?.name)}</div>
      {payload.map((p: any) => (
        <div key={String(p.dataKey ?? p.name)} className="tip-row">
          <span className="dot" style={{ background: p.color ?? p.payload?.fill }} />
          <span>{humanize(String(p.dataKey === "size" ? "value" : p.dataKey ?? p.name))}</span>
          <b>{formatValue(p.value, formats?.[p.dataKey] ?? format)}</b>
        </div>
      ))}
    </div>
  );
}

function Legend({ keys }: { keys: string[] }) {
  const pal = usePalette();
  if (keys.length < 2) return null;
  return (
    <div className="legend">
      {keys.map((k, i) => (
        <span key={k}>
          <span className="dot" style={{ background: pal.series[i % pal.series.length] }} />
          {humanize(k)}
        </span>
      ))}
    </div>
  );
}

/** A note pinned to a point: a pulsing ring, a stem and a label that drops in. */
function Pin({ cx, cy, note, color, flip }: { cx?: number; cy?: number; note: string; color: string; flip?: boolean }) {
  if (cx == null || cy == null || Number.isNaN(cx) || Number.isNaN(cy)) return <g />;
  const w = note.length * 6.4 + 26;
  const dir = flip ? 1 : -1;
  const stemEnd = cy + dir * 26;
  const boxY = flip ? stemEnd : stemEnd - 22;
  return (
    <g className="pin">
      <circle cx={cx} cy={cy} r="11" fill={color} className="pin-ring" style={{ transformOrigin: `${cx}px ${cy}px` }} />
      <circle cx={cx} cy={cy} r="5" fill="#fff" stroke="#141414" strokeWidth="2" />
      <g className="pin-label" style={{ transformOrigin: `${cx}px ${cy}px` }}>
        <line x1={cx} y1={cy + dir * 6} x2={cx} y2={stemEnd} stroke="#141414" strokeWidth="1.5" strokeDasharray="2 2" />
        <rect x={cx - w / 2} y={boxY} width={w} height="22" rx="11" fill="#141414" />
        <text x={cx} y={boxY + 15} textAnchor="middle" fill="#fff" fontSize="11.5" fontWeight="600">{note}</text>
      </g>
    </g>
  );
}

/** The latest point of a trend line breathes, so the chart feels live. */
const liveDot = (n: number, color: string) => (props: any) => {
  const { cx, cy, index } = props;
  if (index !== n - 1 || cx == null || cy == null) return <g key={index} />;
  return (
    <g key={index} className="live-dot">
      <circle cx={cx} cy={cy} r="12" fill={color} className="live-ring" style={{ transformOrigin: `${cx}px ${cy}px` }} />
      <circle cx={cx} cy={cy} r="5" fill="#fff" stroke={color} strokeWidth="3" />
    </g>
  );
};

function pinsFor(panel: Panel, data: Record<string, any>[], pins: Annotation[], color: string, horizontal = false) {
  const key = panel.y[0];
  return pins.map((a) => {
    const row = data.find((d) => String(d[panel.x]) === String(a.x));
    if (!row) return null;
    const y = Number(row[key]) || 0;
    const shape = (p: any) => <Pin cx={p.cx} cy={p.cy} note={a.note} color={color} flip={!horizontal && y < 0} />;
    return horizontal ? (
      <ReferenceDot key={`${a.x}-${a.note}`} x={y} y={row[panel.x]} r={0} ifOverflow="visible" shape={shape} />
    ) : (
      <ReferenceDot key={`${a.x}-${a.note}`} x={row[panel.x]} y={y} yAxisId={panel.kind === "combo" ? "l" : 0}
        r={0} ifOverflow="visible" shape={shape} />
    );
  });
}

export function Chart({ panel, pins = [], height = 260 }: { panel: Panel; pins?: Annotation[]; height?: number }) {
  const pal = usePalette();
  const S = pal.series;
  const [active, setActive] = useState<number | null>(null);
  const data = toRecords(panel);
  const ys = panel.y.length ? panel.y : panel.data.columns.filter((c) => c !== panel.x);
  const fmt = panel.format;
  const tick = (v: number) => formatCompact(v, fmt);
  const formats = Object.fromEntries(ys.map((k) => [k, columnFormat(k, fmt)]));
  const tip = (
    <Tooltip content={<ChartTooltip format={fmt} formats={formats} />}
      cursor={{ fill: "rgba(20,20,20,0.04)", stroke: "rgba(20,20,20,0.35)", strokeDasharray: "4 4" }} />
  );
  const hoverProps = {
    onMouseMove: (s: any) => setActive(s?.activeTooltipIndex != null ? Number(s.activeTooltipIndex) : null),
    onMouseLeave: () => setActive(null),
  };
  const dim = (i: number) => (active === null || active === i ? 1 : 0.3);
  const top = pins.length ? 38 : 10;

  if (panel.kind === "line" || panel.kind === "area") {
    const filled = panel.kind === "area" || ys.length === 1;
    const Wrapper: any = filled ? AreaChart : LineChart;
    return (
      <ResponsiveContainer width="100%" height={height}>
        <Wrapper data={data} margin={{ top, right: 18, left: 0, bottom: 0 }}>
          <defs>
            {ys.map((k, i) => (
              <linearGradient key={k} id={`g-${panel.id}-${i}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={S[i % S.length]} stopOpacity={0.32} />
                <stop offset="100%" stopColor={S[i % S.length]} stopOpacity={0} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke={GRID} strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey={panel.x} {...AXIS} tickFormatter={formatLabel} minTickGap={16} />
          <YAxis {...AXIS} tickFormatter={tick} width={58} />
          {tip}
          {ys.map((k, i) =>
            filled ? (
              <Area key={k} type="monotone" dataKey={k} stroke={S[i % S.length]} strokeWidth={2.6}
                fill={`url(#g-${panel.id}-${i})`} dot={liveDot(data.length, S[i % S.length])}
                activeDot={{ r: 6, strokeWidth: 2, stroke: "#141414", fill: "#fff" }} {...ANIM} animationBegin={i * 250} />
            ) : (
              <Line key={k} type="monotone" dataKey={k} stroke={S[i % S.length]} strokeWidth={2.6}
                dot={liveDot(data.length, S[i % S.length])} activeDot={{ r: 6, strokeWidth: 2, stroke: "#141414", fill: "#fff" }}
                {...ANIM} animationBegin={i * 250} />
            ),
          )}
          {pinsFor(panel, data, pins, S[1])}
        </Wrapper>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "combo") {
    const [barKey, lineKey = barKey] = ys;
    return (
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top, right: 8, left: 0, bottom: 0 }} {...hoverProps}>
          <defs>
            <linearGradient id={`c-${panel.id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={S[0]} stopOpacity={1} />
              <stop offset="100%" stopColor={S[0]} stopOpacity={0.55} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={GRID} strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey={panel.x} {...AXIS} tickFormatter={formatLabel} minTickGap={12} />
          <YAxis yAxisId="l" {...AXIS} tickFormatter={(v) => formatCompact(v, formats[barKey])} width={58} />
          <YAxis yAxisId="r" orientation="right" {...AXIS} tickFormatter={(v) => formatCompact(v, formats[lineKey])} width={48} />
          {tip}
          <Bar yAxisId="l" dataKey={barKey} radius={[8, 8, 2, 2]} fill={`url(#c-${panel.id})`} {...ANIM} maxBarSize={46}>
            {data.map((_, j) => <Cell key={j} fillOpacity={dim(j)} />)}
          </Bar>
          <Line yAxisId="r" type="monotone" dataKey={lineKey} stroke={S[1]} strokeWidth={3}
            dot={{ r: 4, fill: "#fff", stroke: S[1], strokeWidth: 2 }} activeDot={{ r: 6 }} {...ANIM} animationBegin={500} />
          {pinsFor(panel, data, pins, S[1])}
        </ComposedChart>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "bar" || panel.kind === "hbar" || panel.kind === "stacked") {
    const horizontal = panel.kind === "hbar";
    const stacked = panel.kind === "stacked";
    const single = ys.length === 1;
    const h = horizontal ? Math.max(220, data.length * 34) * (height / 260) : height;
    return (
      <ResponsiveContainer width="100%" height={h}>
        <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"} {...hoverProps}
          margin={{ top, right: horizontal ? 44 : 16, left: 0, bottom: 0 }} barCategoryGap="22%">
          <defs>
            {S.map((c, i) => (
              <linearGradient key={i} id={`b-${panel.id}-${i}`} x1="0" y1="0" x2={horizontal ? "1" : "0"} y2={horizontal ? "0" : "1"}>
                <stop offset="0%" stopColor={c} stopOpacity={horizontal ? 0.7 : 1} />
                <stop offset="100%" stopColor={c} stopOpacity={horizontal ? 1 : 0.7} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid stroke={GRID} strokeDasharray="3 5" horizontal={!horizontal} vertical={horizontal} />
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
            <Bar key={k} dataKey={k} stackId={stacked ? "s" : undefined} {...ANIM} animationBegin={i * 200}
              radius={stacked ? (i === ys.length - 1 ? [6, 6, 0, 0] : [0, 0, 0, 0]) : horizontal ? [0, 8, 8, 0] : [8, 8, 2, 2]}
              fill={`url(#b-${panel.id}-${i % S.length})`}
              label={horizontal && single ? { position: "right", fontSize: 11, fill: "#5a5d70", formatter: (v: any) => formatCompact(Number(v), fmt) } : undefined}>
              {data.map((_, j) => (
                <Cell key={j} fill={single && !stacked ? `url(#b-${panel.id}-${j % S.length})` : `url(#b-${panel.id}-${i % S.length})`}
                  fillOpacity={dim(j)} style={{ transition: "fill-opacity .25s" }} />
              ))}
            </Bar>
          ))}
          {pinsFor(panel, data, pins, S[1], horizontal)}
        </BarChart>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "donut") {
    const key = ys[0];
    const total = data.reduce((s, d) => s + (Number(d[key]) || 0), 0);
    const shown = active !== null ? Number(data[active]?.[key]) || 0 : total;
    return (
      <div className="donut">
        <div className="donut-chart">
          <ResponsiveContainer width="100%" height={Math.max(240, height - 20)}>
            <PieChart>
              <Pie data={data} dataKey={key} nameKey={panel.x} innerRadius="60%" outerRadius="88%" paddingAngle={2.5} cornerRadius={6}
                stroke="#fff" strokeWidth={2} {...ANIM} animationDuration={1200}
                onMouseEnter={(_: any, i: number) => setActive(i)} onMouseLeave={() => setActive(null)}>
                {data.map((_, i) => <Cell key={i} fill={S[i % S.length]} fillOpacity={dim(i)} style={{ transition: "fill-opacity .25s" }} />)}
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="donut-center">
            <div className="donut-total">{formatCompact(shown, fmt)}</div>
            <div className="donut-sub">{active !== null ? formatLabel(data[active]?.[panel.x]) : "total"}</div>
          </div>
        </div>
        <div className="donut-legend">
          {data.map((d, i) => (
            <motion.div key={i} className={`donut-item ${active === i ? "on" : ""}`}
              onPointerEnter={() => setActive(i)} onPointerLeave={() => setActive(null)}
              initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.3 + i * 0.05 }}>
              <span className="dot" style={{ background: S[i % S.length] }} />
              <span className="donut-name">{formatLabel(d[panel.x])}</span>
              <b>{total ? ((Number(d[key]) / total) * 100).toFixed(1) : 0}%</b>
            </motion.div>
          ))}
        </div>
      </div>
    );
  }

  if (panel.kind === "treemap") {
    const key = ys[0];
    const items = data.map((d, i) => ({ name: formatLabel(d[panel.x]), size: Math.max(0, Number(d[key]) || 0), fill: S[i % S.length] }));
    const total = items.reduce((s, d) => s + d.size, 0) || 1;
    return (
      <ResponsiveContainer width="100%" height={height}>
        <Treemap data={items} dataKey="size" aspectRatio={4 / 3} stroke="#fff" {...ANIM} animationDuration={900}
          content={((p: any) => {
            const { x, y, width, height: h, name, fill, size, depth } = p;
            if (depth !== 1 || !(width > 2) || !(h > 2)) return <g />;
            const show = width > 64 && h > 34;
            return (
              <g className="tm-cell">
                <rect x={x + 2} y={y + 2} width={width - 4} height={h - 4} rx={10} fill={fill} />
                {show && <text x={x + 12} y={y + 22} fill="#fff" fontSize={12.5} fontWeight={700}>{String(name).slice(0, Math.floor(width / 8))}</text>}
                {show && h > 52 && <text x={x + 12} y={y + 40} fill="rgba(255,255,255,.85)" fontSize={11.5}>{formatCompact(size, fmt)} · {((size / total) * 100).toFixed(1)}%</text>}
              </g>
            );
          }) as any}>
          <Tooltip content={<ChartTooltip format={fmt} />} />
        </Treemap>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "radar") {
    return (
      <ResponsiveContainer width="100%" height={Math.max(280, height + 20)}>
        <RadarChart data={data} outerRadius="72%">
          <PolarGrid stroke="rgba(20,20,20,0.12)" />
          <PolarAngleAxis dataKey={panel.x} tick={{ fontSize: 11, fill: "#5a5d70" }} tickFormatter={formatLabel} />
          <PolarRadiusAxis tick={false} axisLine={false} />
          {tip}
          {ys.map((k, i) => (
            <Radar key={k} dataKey={k} stroke={S[i % S.length]} strokeWidth={2.5} fill={S[i % S.length]} fillOpacity={0.22}
              dot={{ r: 3.5, fill: "#fff", stroke: S[i % S.length], strokeWidth: 2 }} {...ANIM} animationBegin={i * 300} />
          ))}
        </RadarChart>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "scatter") {
    const key = ys[0];
    const hasLabel = panel.data.columns.includes("label");
    const xf = columnFormat(panel.x, fmt);
    return (
      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 14, right: 18, left: 0, bottom: 4 }}>
          <CartesianGrid stroke={GRID} strokeDasharray="3 5" />
          <XAxis type="number" dataKey={panel.x} name={humanize(panel.x)} {...AXIS} tickFormatter={(v) => formatCompact(v, xf)} />
          <YAxis type="number" dataKey={key} name={humanize(key)} {...AXIS} tickFormatter={tick} width={58} />
          <ZAxis range={[90, 90]} />
          <Tooltip cursor={{ strokeDasharray: "4 4" }} content={({ active: a, payload }: any) => a && payload?.length ? (
            <div className="tip">
              {hasLabel && <div className="tip-label">{formatLabel(payload[0].payload.label)}</div>}
              <div className="tip-row"><span>{humanize(panel.x)}</span><b>{formatValue(payload[0].payload[panel.x], xf)}</b></div>
              <div className="tip-row"><span>{humanize(key)}</span><b>{formatValue(payload[0].payload[key], fmt)}</b></div>
            </div>
          ) : null} />
          <Scatter data={data} fill={S[0]} {...ANIM} animationDuration={1000}
            shape={((p: any) => (
              <circle className="sc-dot" cx={p.cx} cy={p.cy} r={7} fill={S[(p.index ?? 0) % 2 ? 1 : 0]} fillOpacity={0.85}
                stroke="#141414" strokeWidth={1.5} style={{ transformOrigin: `${p.cx}px ${p.cy}px` }} />
            )) as any} />
        </ScatterChart>
      </ResponsiveContainer>
    );
  }

  if (panel.kind === "funnel") return <Funnel panel={panel} />;
  if (panel.kind === "heatmap") return <Heatmap panel={panel} />;
  if (panel.kind === "gauge") return <Gauge panel={panel} big={height > 300} />;

  // table
  const { columns, rows } = panel.data;
  return (
    <div className="table-wrap" data-lenis-prevent style={height > 300 ? { maxHeight: height } : undefined}>
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c}>{humanize(c)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <motion.tr key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(i, 20) * 0.03 }}>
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

const KIND_LABEL: Record<string, string> = {
  line: "trend", area: "trend", bar: "compare", hbar: "ranking", stacked: "breakdown", combo: "combo", donut: "share",
  treemap: "share", funnel: "funnel", radar: "profile", scatter: "relationship", heatmap: "heatmap", table: "detail", gauge: "rate",
};
const NO_LEGEND = new Set(["donut", "table", "treemap", "funnel", "heatmap", "gauge", "scatter"]);

export function ChartPanel({ panel, index, pins = [] }: { panel: Panel; index: number; pins?: Annotation[] }) {
  const ys = panel.y.length ? panel.y : panel.data.columns.filter((c) => c !== panel.x);
  const head = (
    <div className="chart-head">
      <div>
        <span className="kind-tag">{KIND_LABEL[panel.kind] ?? panel.kind}</span>
        <h3>{panel.title}</h3>
        <p className="muted">{panel.why}</p>
      </div>
      {!NO_LEGEND.has(panel.kind) && <Legend keys={ys} />}
    </div>
  );
  return (
    <PanelCard id={panel.id} size={panelSize(panel)} index={index}
      className={`chart k-${panel.kind} ${panel.drilldown ? "drill" : ""}`}
      expanded={<>{head}<Chart panel={panel} pins={pins} height={460} /></>}>
      {head}
      <Chart panel={panel} pins={pins} />
      <SqlToggle panel={panel} />
    </PanelCard>
  );
}

const SPAN: Record<string, string> = { quarter: "s-quarter", third: "s-third", half: "s-half", two_thirds: "s-two-thirds", full: "s-full" };

export function PanelSkeleton({ title, kind, size, index }: { title: string; kind: string; size: string; index: number }) {
  const small = kind === "kpi" || kind === "gauge";
  return (
    <motion.div
      layout
      className={`card skeleton ${small ? "kpi" : "chart"} ${SPAN[size] ?? "s-half"}`}
      initial={{ opacity: 0, scale: 0.97 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.97 }}
      transition={{ delay: Math.min(index, 8) * 0.04 }}
    >
      <div className="sk-title">{title}</div>
      <div className={`sk-body ${small ? "sk-kpi" : ""}`}>
        <div className="shimmer" />
        {!small && <SkeletonBars />}
      </div>
    </motion.div>
  );
}

/** Ghost bars that rise and fall while the query runs. */
function SkeletonBars() {
  return (
    <div className="sk-bars">
      {[0.4, 0.7, 0.5, 0.9, 0.6, 0.8, 0.45].map((h, i) => (
        <motion.i key={i} animate={{ height: [`${h * 40}%`, `${h * 90}%`, `${h * 40}%`] }}
          transition={{ duration: 1.6, repeat: Infinity, delay: i * 0.12, ease: "easeInOut" }} />
      ))}
    </div>
  );
}
