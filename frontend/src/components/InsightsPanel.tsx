import { motion } from "framer-motion";
import type { Insights } from "../types";

const TONE = { positive: "▲", negative: "▼", neutral: "●" } as const;

export function InsightsPanel({ insights, onOpenReport }: { insights: Insights; onOpenReport: () => void }) {
  return (
    <motion.section
      className="insights"
      initial={{ opacity: 0, y: 30 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="headline card">
        <div className="headline-glow" />
        <div className="eyebrow">Key takeaway</div>
        <h2>{insights.headline}</h2>
        <p>{insights.summary}</p>
        <button className="btn primary" onClick={onOpenReport}>
          Open full report →
        </button>
      </div>

      <div className="findings">
        {insights.findings.map((f, i) => (
          <motion.div
            key={i}
            className={`card finding ${f.tone}`}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 + i * 0.1, duration: 0.5 }}
          >
            <div className="finding-head">
              <span className="tone">{TONE[f.tone]}</span>
              <h4>{f.title}</h4>
            </div>
            <p>{f.detail}</p>
          </motion.div>
        ))}
      </div>

      <div className="recs card">
        <div className="eyebrow">Recommended next steps</div>
        <ol>
          {insights.recommendations.map((r, i) => (
            <motion.li key={i} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.4 + i * 0.08 }}>
              {r}
            </motion.li>
          ))}
        </ol>
        {insights.caveats.length > 0 && (
          <div className="caveats">
            <div className="eyebrow">Caveats</div>
            {insights.caveats.map((c, i) => (
              <p key={i} className="muted">
                {c}
              </p>
            ))}
          </div>
        )}
      </div>
    </motion.section>
  );
}
