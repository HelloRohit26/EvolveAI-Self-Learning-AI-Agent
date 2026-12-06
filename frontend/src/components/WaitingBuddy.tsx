import { AnimatePresence, motion } from "framer-motion";

const ease = [0.22, 1, 0.36, 1] as const;

// Code lines the little notebook "types": each is a row of coloured token bars (widths in %).
const LINES: { w: number; c: string }[][] = [
  [{ w: 14, c: "blue" }, { w: 30, c: "ink" }],
  [{ w: 8, c: "space" }, { w: 22, c: "pink" }, { w: 18, c: "ink" }],
  [{ w: 8, c: "space" }, { w: 12, c: "blue" }, { w: 34, c: "lime" }],
  [{ w: 16, c: "space" }, { w: 26, c: "ink" }],
  [{ w: 8, c: "space" }, { w: 18, c: "blue" }, { w: 14, c: "pink" }],
  [{ w: 12, c: "lime" }, { w: 36, c: "ink" }],
];
const LINE_TIME = 0.55;
const CYCLE = LINES.length * LINE_TIME + 1.4;

/** A small robot that bobs, blinks and "types" code while the agent works. */
export function WaitingBuddy({ status }: { status: string }) {
  return (
    <div className="buddy">
      <div className="buddy-stage">
        <motion.svg className="bot" viewBox="0 0 120 130" aria-hidden
          animate={{ y: [0, -7, 0], rotate: [-2, 2, -2] }}
          transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }}>
          {/* antenna */}
          <motion.g style={{ originX: "60px", originY: "30px" }} animate={{ rotate: [-12, 12, -12] }}
            transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}>
            <line x1="60" y1="30" x2="60" y2="12" stroke="#141414" strokeWidth="3" strokeLinecap="round" />
            <motion.circle cx="60" cy="10" r="6" fill="#E5489A" stroke="#141414" strokeWidth="2.5"
              animate={{ scale: [1, 1.25, 1] }} transition={{ duration: 1.2, repeat: Infinity }} />
          </motion.g>
          {/* head */}
          <rect x="18" y="30" width="84" height="64" rx="22" fill="#fff" stroke="#141414" strokeWidth="3" />
          <rect x="28" y="40" width="64" height="40" rx="14" fill="#141414" />
          {/* eyes: blink */}
          {[46, 74].map((cx) => (
            <motion.ellipse key={cx} cx={cx} cy="58" rx="6" ry="7" fill="#B6E36B"
              style={{ originX: `${cx}px`, originY: "58px" }}
              animate={{ scaleY: [1, 1, 0.1, 1, 1], x: [0, 3, 3, -3, 0] }}
              transition={{ duration: 3.6, repeat: Infinity, times: [0, 0.45, 0.5, 0.55, 1] }} />
          ))}
          {/* smile */}
          <path d="M52 70 Q60 76 68 70" stroke="#B6E36B" strokeWidth="3" fill="none" strokeLinecap="round" />
          {/* cheeks */}
          <circle cx="24" cy="74" r="4" fill="#E5489A" opacity=".35" />
          <circle cx="96" cy="74" r="4" fill="#E5489A" opacity=".35" />
          {/* body + typing arms */}
          <rect x="36" y="96" width="48" height="26" rx="10" fill="#4B4BF5" stroke="#141414" strokeWidth="3" />
          {[{ x: 34, d: 0 }, { x: 86, d: 0.18 }].map((a) => (
            <motion.rect key={a.x} x={a.x - 6} y="102" width="12" height="16" rx="6" fill="#fff" stroke="#141414" strokeWidth="2.5"
              animate={{ y: [0, 5, 0] }} transition={{ duration: 0.36, repeat: Infinity, delay: a.d, ease: "easeInOut" }} />
          ))}
        </motion.svg>
        <motion.div className="bot-shadow" animate={{ scaleX: [1, 0.82, 1], opacity: [0.16, 0.09, 0.16] }}
          transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }} />

        {/* little sparks popping off */}
        {["✦", "{ }", "+"].map((s, i) => (
          <motion.span key={s} className="spark" style={{ left: `${30 + i * 22}%` }}
            animate={{ y: [0, -46], opacity: [0, 1, 0], scale: [0.6, 1, 0.8], rotate: [0, i % 2 ? 20 : -20] }}
            transition={{ duration: 2.2, repeat: Infinity, delay: i * 0.7, ease: "easeOut" }}>
            {s}
          </motion.span>
        ))}
      </div>

      <div className="notebook">
        <div className="notebook-head"><i /><i /><i /><span>thinking.py</span></div>
        <div className="notebook-body">
          {LINES.map((line, i) => (
            <div key={i} className="nb-line">
              <span className="nb-num">{i + 1}</span>
              {line.map((t, j) => (
                <motion.span key={j} className={`nb-tok ${t.c}`}
                  initial={{ width: 0 }}
                  animate={{ width: [`0%`, `0%`, `${t.w}%`, `${t.w}%`, `0%`] }}
                  transition={{
                    duration: CYCLE, repeat: Infinity, ease,
                    times: [0, (i * LINE_TIME + j * 0.15) / CYCLE, (i * LINE_TIME + j * 0.15 + 0.35) / CYCLE, 0.93, 1],
                  }} />
              ))}
            </div>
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
  );
}
