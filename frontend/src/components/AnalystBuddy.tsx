import { AnimatePresence, motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

// Bar heights the little chart cycles through (out of 60), one row per "query".
const BARS = [
  [22, 38, 30, 48, 40],
  [34, 26, 46, 32, 54],
  [18, 44, 36, 28, 50],
];
const LINE = "M8 58 C 22 50, 30 30, 44 36 S 66 18, 80 24 S 100 8, 112 12";
const ROWS = [
  { name: 54, val: 36, c: "blue" },
  { name: 42, val: 52, c: "pink" },
  { name: 60, val: 28, c: "lime" },
  { name: 36, val: 44, c: "blue" },
];
const ROW_TIME = 0.6;
const CYCLE = ROWS.length * ROW_TIME + 1.6;

/** While the analyst works: a chart that keeps re-drawing, a lens scanning the
 *  data, and query results arriving row by row. */
export function AnalystBuddy({ status }: { status: string }) {
  return (
    <motion.div className="card buddy-card" initial={{ opacity: 0, y: 24, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -12, scale: 0.98 }} transition={{ type: "spring", stiffness: 140, damping: 18 }}>
      <div className="buddy">
        <div className="buddy-stage">
          <motion.div className="chartboard" animate={{ rotate: [-2, 1.5, -2], y: [0, -5, 0] }}
            transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }}>
            <svg viewBox="0 0 120 70" aria-hidden>
              {[18, 34, 50].map((y) => <line key={y} x1="6" x2="114" y1={y} y2={y} className="cb-grid" />)}
              {BARS[0].map((_, i) => (
                <motion.rect key={i} x={10 + i * 21} width="13" rx="3" className={`cb-bar ${i === 3 ? "hi" : ""}`}
                  animate={{ height: BARS.map((r) => r[i]).concat(BARS[0][i]), y: BARS.map((r) => 62 - r[i]).concat(62 - BARS[0][i]) }}
                  transition={{ duration: 4.2, repeat: Infinity, ease: "easeInOut", delay: i * 0.08 }} />
              ))}
              <motion.path d={LINE} className="cb-line" initial={{ pathLength: 0 }}
                animate={{ pathLength: [0, 1, 1, 0], opacity: [1, 1, 1, 0] }}
                transition={{ duration: 3.6, repeat: Infinity, times: [0, 0.55, 0.85, 1], ease: "easeInOut" }} />
              {[[44, 36], [80, 24], [112, 12]].map(([cx, cy], i) => (
                <motion.circle key={i} cx={cx} cy={cy} r="3.2" className="cb-dot"
                  animate={{ scale: [0, 0, 1.3, 1, 1, 0] }}
                  transition={{ duration: 3.6, repeat: Infinity, times: [0, 0.2 + i * 0.12, 0.28 + i * 0.12, 0.34 + i * 0.12, 0.85, 1] }}
                  style={{ transformBox: "fill-box", originX: 0.5, originY: 0.5 }} />
              ))}
            </svg>
          </motion.div>

          {/* magnifying glass scanning across the chart */}
          <motion.svg className="lens" viewBox="0 0 48 48" aria-hidden
            animate={{ x: [-46, 40, -10, -46], y: [6, -14, 14, 6], rotate: [-8, 6, -4, -8] }}
            transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}>
            <circle cx="20" cy="20" r="13" className="lens-glass" />
            <motion.circle cx="20" cy="20" r="5" className="lens-glint" animate={{ scale: [0.6, 1.1, 0.6], opacity: [0.5, 1, 0.5] }}
              transition={{ duration: 1.4, repeat: Infinity }} style={{ transformBox: "fill-box", originX: 0.5, originY: 0.5 }} />
            <line x1="30" y1="30" x2="42" y2="42" className="lens-handle" />
          </motion.svg>

          {["₹", "%", "Σ"].map((s, i) => (
            <motion.span key={s} className="spark" style={{ left: `${24 + i * 26}%` }}
              animate={{ y: [0, -44], opacity: [0, 1, 0], scale: [0.6, 1, 0.8], rotate: [0, i % 2 ? 18 : -18] }}
              transition={{ duration: 2.4, repeat: Infinity, delay: i * 0.8, ease: "easeOut" }}>
              {s}
            </motion.span>
          ))}
        </div>

        <div className="notebook results">
          <div className="notebook-head"><i /><i /><i /><span>query results</span></div>
          <div className="notebook-body">
            <div className="rs-head"><span /><span /></div>
            {ROWS.map((r, i) => (
              <motion.div key={i} className="rs-row"
                animate={{ opacity: [0, 0, 1, 1, 0], x: [-12, -12, 0, 0, 0] }}
                transition={{ duration: CYCLE, repeat: Infinity, ease, times: [0, (i * ROW_TIME) / CYCLE, (i * ROW_TIME + 0.35) / CYCLE, 0.92, 1] }}>
                <span className="rs-name" style={{ width: `${r.name}%` }} />
                <span className="rs-val">
                  <motion.span className={`rs-fill ${r.c}`}
                    animate={{ width: ["0%", "0%", `${r.val}%`, `${r.val}%`, "0%"] }}
                    transition={{ duration: CYCLE, repeat: Infinity, ease, times: [0, (i * ROW_TIME + 0.15) / CYCLE, (i * ROW_TIME + 0.6) / CYCLE, 0.92, 1] }} />
                </span>
                <motion.span className="rs-tick"
                  animate={{ scale: [0, 0, 1.3, 1, 1, 0] }}
                  transition={{ duration: CYCLE, repeat: Infinity, times: [0, (i * ROW_TIME + 0.45) / CYCLE, (i * ROW_TIME + 0.6) / CYCLE, (i * ROW_TIME + 0.7) / CYCLE, 0.92, 1] }}>
                  ✓
                </motion.span>
              </motion.div>
            ))}
          </div>
        </div>

        <div className="buddy-status">
          <AnimatePresence mode="wait">
            <motion.span key={status} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} transition={{ duration: 0.35, ease }}>
              {status}
            </motion.span>
          </AnimatePresence>
          <span className="dots">
            {[0, 1, 2].map((i) => (
              <motion.i key={i} animate={{ y: [0, -5, 0] }} transition={{ duration: 0.8, repeat: Infinity, delay: i * 0.15 }} />
            ))}
          </span>
        </div>
      </div>
    </motion.div>
  );
}
