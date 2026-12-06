import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef } from "react";
import type { Activity } from "../types";

const ICON: Record<Activity["kind"], string> = {
  status: "◌",
  memory: "🧠",
  plan: "🗺️",
  panel: "✓",
  repair: "🛠",
  error: "✕",
  observe: "🔍",
  insight: "💡",
  done: "✦",
  tool: "⚙",
  check: "✓",
};

/** The agent's work, step by step, as it happens. */
export function ActivityFeed({ items, running, seconds }: { items: Activity[]; running: boolean; seconds: number }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [items.length]);

  return (
    <aside className="activity">
      <div className="activity-head">
        <span className={`pulse ${running ? "on" : ""}`} />
        <span>Agent activity</span>
        <span className="timer">{seconds.toFixed(0)}s</span>
      </div>
      <div className="activity-list">
        <AnimatePresence initial={false}>
          {items.map((a, i) => {
            const live = running && i === items.length - 1 && a.kind === "status";
            return (
              <motion.div
                key={a.id}
                className={`act act-${a.kind} ${live ? "live" : ""}`}
                initial={{ opacity: 0, x: -14, height: 0 }}
                animate={{ opacity: 1, x: 0, height: "auto" }}
                transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
              >
                <span className="act-icon">{live ? <span className="spinner" /> : ICON[a.kind]}</span>
                <div className="act-body">
                  <div className="act-text">{a.text}</div>
                  {a.detail && a.detail.length > 0 && (
                    <ul className="act-detail">
                      {a.detail.map((d, j) => (
                        <motion.li key={j} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.08 * j }}>
                          {d}
                        </motion.li>
                      ))}
                    </ul>
                  )}
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
        <div ref={end} />
      </div>
    </aside>
  );
}
