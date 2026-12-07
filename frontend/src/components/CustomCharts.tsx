import { animate, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { formatCompact, formatLabel, formatValue } from "../format";
import { usePalette } from "../palettes";
import type { Panel } from "../types";

const num = (v: unknown) => (typeof v === "number" ? v : Number(v) || 0);
const pct = (v: number) => (Math.abs(v) <= 1 ? v * 100 : v);

/** Counts a number up from zero and writes it into the element. */
function useCountUp(value: number, render: (v: number) => string) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const c = animate(0, value, { duration: 1.6, ease: [0.16, 1, 0.3, 1], onUpdate: (v) => { if (ref.current) ref.current.textContent = render(v); } });
    return () => c.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return ref;
}

/** A half-dial with a needle that swings to the value (a percentage, or value against target). */
export function Gauge({ panel, big }: { panel: Panel; big?: boolean }) {
  const pal = usePalette();
  const { columns, rows } = panel.data;
  const value = num(rows[0][columns.indexOf("value")]);
  const ti = columns.indexOf("target");
  const target = ti >= 0 ? num(rows[0][ti]) : null;
  const shown = panel.format === "percent" ? pct(value) : value;
  const max = target && target > 0 ? Math.max(target, value) * (panel.format === "percent" ? 1 : 1.15) : panel.format === "percent" ? 100 : Math.max(value * 1.25, 1);
  const frac = Math.max(0, Math.min(1, (target ? value : shown) / (target ? max : max)));
  const ref = useCountUp(shown, (v) => (panel.format === "percent" ? `${v.toFixed(1)}%` : formatValue(Math.round(v), panel.format)));
  // The needle swings with a springy overshoot; rotating via the SVG attribute keeps the pivot exact.
  const needle = useRef<SVGGElement>(null);
  useEffect(() => {
    const c = animate(-90, -90 + frac * 180, { type: "spring", stiffness: 60, damping: 9, delay: 0.2,
      onUpdate: (v) => needle.current?.setAttribute("transform", `rotate(${v} 100 100)`) });
    return () => c.stop();
  }, [frac]);
  const R = 80, C = Math.PI * R;
  const ticks = Array.from({ length: 11 }, (_, i) => i / 10);
  return (
    <div className={`gauge ${big ? "big" : ""}`}>
      <svg viewBox="0 0 200 120">
        <path d="M20 100 A80 80 0 0 1 180 100" className="g-track" />
        <motion.path d="M20 100 A80 80 0 0 1 180 100" fill="none" stroke={pal.accent} strokeWidth="16" strokeLinecap="round"
          strokeDasharray={C} initial={{ strokeDashoffset: C }} animate={{ strokeDashoffset: C * (1 - frac) }}
          transition={{ duration: 1.6, ease: [0.16, 1, 0.3, 1] }} />
        {ticks.map((t) => {
          const a = Math.PI * (1 - t);
          return <line key={t} x1={100 + Math.cos(a) * 64} y1={100 - Math.sin(a) * 64} x2={100 + Math.cos(a) * (t % 0.5 === 0 ? 56 : 60)} y2={100 - Math.sin(a) * (t % 0.5 === 0 ? 56 : 60)} className="g-tick" />;
        })}
        {target && (() => {
          const a = Math.PI * (1 - Math.min(1, target / max));
          return <circle cx={100 + Math.cos(a) * R} cy={100 - Math.sin(a) * R} r="5" className="g-target" />;
        })()}
        <g ref={needle} transform="rotate(-90 100 100)">
          <path d="M100 100 L97 100 L100 34 L103 100 Z" className="g-needle" />
        </g>
        <circle cx="100" cy="100" r="8" className="g-hub" />
      </svg>
      <div className="g-value"><span ref={ref}>0</span></div>
      {target !== null && <div className="g-target-label">target {formatValue(target, panel.format)}</div>}
    </div>
  );
}

/** Stages as centred bars that narrow, with the conversion between each pair. */
export function Funnel({ panel }: { panel: Panel }) {
  const pal = usePalette();
  const { columns, rows } = panel.data;
  const xi = columns.indexOf(panel.x), yi = columns.indexOf(panel.y[0]);
  const vals = rows.map((r) => num(r[yi]));
  const max = Math.max(...vals, 1);
  return (
    <div className="funnel">
      {rows.map((r, i) => (
        <div key={i} className="f-stage">
          {i > 0 && (
            <motion.div className="f-conv" initial={{ opacity: 0, scale: 0.6 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.5 + i * 0.15 }}>
              ↓ {vals[i - 1] ? ((vals[i] / vals[i - 1]) * 100).toFixed(1) : "–"}%
            </motion.div>
          )}
          <div className="f-row">
            <span className="f-label">{formatLabel(r[xi])}</span>
            <div className="f-track">
              <motion.div className="f-bar" style={{ background: pal.series[i % pal.series.length] }}
                initial={{ width: 0 }} animate={{ width: `${Math.max(6, (vals[i] / max) * 100)}%` }}
                transition={{ type: "spring", stiffness: 70, damping: 16, delay: i * 0.12 }}>
                <span>{formatCompact(vals[i], panel.format)}</span>
              </motion.div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

/** A value across two dimensions; cells fade in diagonally and deepen with the value. */
export function Heatmap({ panel }: { panel: Panel }) {
  const pal = usePalette();
  const [hover, setHover] = useState<string | null>(null);
  const { columns, rows } = panel.data;
  const xi = columns.indexOf(panel.x), gi = columns.indexOf(panel.group ?? ""), yi = columns.indexOf(panel.y[0]);
  const xs = [...new Set(rows.map((r) => String(r[xi])))];
  const gs = [...new Set(rows.map((r) => String(r[gi])))];
  const cell = new Map(rows.map((r) => [`${r[gi]}|${r[xi]}`, num(r[yi])]));
  const vals = [...cell.values()];
  const lo = Math.min(...vals), hi = Math.max(...vals);
  return (
    <div className="heatmap" style={{ gridTemplateColumns: `minmax(70px, auto) repeat(${xs.length}, minmax(28px, 1fr))` }}>
      <span />
      {xs.map((x) => <span key={x} className="h-col">{formatLabel(x)}</span>)}
      {gs.map((g, gi2) => (
        <div key={g} style={{ display: "contents" }}>
          <span className="h-row">{formatLabel(g)}</span>
          {xs.map((x, xi2) => {
            const v = cell.get(`${g}|${x}`);
            const t = v === undefined || hi === lo ? 0 : (v - lo) / (hi - lo);
            const k = `${g}|${x}`;
            return (
              <motion.span key={x} className={`h-cell ${hover === k ? "on" : ""}`}
                style={{ background: v === undefined ? "transparent" : pal.accent, opacity: v === undefined ? 1 : 0.12 + t * 0.88 }}
                initial={{ scale: 0, borderRadius: "50%" }} animate={{ scale: 1, borderRadius: "6px" }}
                transition={{ type: "spring", stiffness: 220, damping: 18, delay: (gi2 + xi2) * 0.025 }}
                onPointerEnter={() => setHover(k)} onPointerLeave={() => setHover(null)}>
                {hover === k && v !== undefined && <b className="h-tip">{formatLabel(g)} · {formatLabel(x)}<br />{formatValue(v, panel.format)}</b>}
              </motion.span>
            );
          })}
        </div>
      ))}
    </div>
  );
}
