import { animate, motion } from "framer-motion";
import { useEffect, useRef } from "react";
import { formatValue } from "../format";
import type { Panel } from "../types";
import { SqlToggle } from "./SqlToggle";

/** A headline number that counts up from zero, with the change against `previous` if given. */
export function KpiCard({ panel, index }: { panel: Panel; index: number }) {
  const { columns, rows } = panel.data;
  const value = Number(rows[0][columns.indexOf("value")] ?? 0);
  const prevIdx = columns.indexOf("previous");
  const previous = prevIdx >= 0 ? Number(rows[0][prevIdx]) : null;
  const change = previous ? ((value - previous) / Math.abs(previous)) * 100 : null;
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const controls = animate(0, value, {
      duration: 1.6,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        if (ref.current) {
          const shown = Number.isInteger(value) ? Math.round(v) : v;
          ref.current.textContent = formatValue(shown, panel.format);
        }
      },
    });
    return () => controls.stop();
  }, [value, panel.format]);

  return (
    <motion.div
      className="card kpi"
      layout
      initial={{ opacity: 0, y: 24, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.6, delay: index * 0.05, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="kpi-glow" />
      <div className="kpi-label">{panel.title}</div>
      <span className="kpi-value" ref={ref}>
        {formatValue(0, panel.format)}
      </span>
      <div className="kpi-foot">
        {change !== null && Number.isFinite(change) ? (
          <motion.span
            className={`delta ${change >= 0 ? "up" : "down"}`}
            initial={{ opacity: 0, x: -6 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 1.2 }}
          >
            {change >= 0 ? "▲" : "▼"} {Math.abs(change).toFixed(1)}%
            <span className="delta-sub"> vs {formatValue(previous, panel.format)}</span>
          </motion.span>
        ) : (
          <span className="kpi-why">{panel.why}</span>
        )}
      </div>
      <SqlToggle panel={panel} />
    </motion.div>
  );
}
