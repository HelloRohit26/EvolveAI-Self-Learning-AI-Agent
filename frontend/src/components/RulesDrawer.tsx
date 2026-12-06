import { motion } from "framer-motion";
import type { Mode, Rule } from "../types";

/** What the analyst has learned about this company, from earlier corrections. */
export function RulesDrawer({ rules, mode, onClose }: { rules: Rule[]; mode: Mode; onClose: () => void }) {
  const facts = rules.filter((r) => r.type === "semantic");
  const habits = rules.filter((r) => r.type === "procedural");
  return (
    <motion.div className="drawer-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
      <motion.aside
        className="drawer"
        data-lenis-prevent
        initial={{ x: 420 }}
        animate={{ x: 0 }}
        exit={{ x: 420 }}
        transition={{ type: "spring", damping: 28, stiffness: 260 }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="drawer-head">
          <h3>What I've learned</h3>
          <button className="link" onClick={onClose}>
            Close
          </button>
        </div>
        <p className="muted">
          {mode === "analyst"
            ? "Lessons kept from earlier corrections. They are applied to every dashboard, so the same mistake is not made twice."
            : "Lessons from earlier tasks: facts and better ways of working. Relevant ones are recalled for each new task."}
        </p>
        {rules.length === 0 && mode === "general" && (
          <div className="empty-rules">Nothing learned yet. Give the agent a few tasks: it reflects on each one and keeps what is worth remembering.</div>
        )}
        {rules.length === 0 && mode === "analyst" && (
          <div className="empty-rules">
            Nothing learned yet. Run <code>python -m src.analyst.onboard</code> in the backend folder to give the analyst its
            first week of practice questions with feedback.
          </div>
        )}
        {facts.length > 0 && <div className="eyebrow">{mode === "analyst" ? "Company rules" : "Facts"} ({facts.length})</div>}
        {facts.map((r, i) => (
          <motion.div key={i} className="rule" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.04 * i }}>
            {r.text}
          </motion.div>
        ))}
        {habits.length > 0 && <div className="eyebrow">Ways of working ({habits.length})</div>}
        {habits.map((r, i) => (
          <motion.div key={i} className="rule habit" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.04 * (i + facts.length) }}>
            {r.text}
          </motion.div>
        ))}
      </motion.aside>
    </motion.div>
  );
}
