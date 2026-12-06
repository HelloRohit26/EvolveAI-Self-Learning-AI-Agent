import { motion } from "framer-motion";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import "katex/dist/katex.min.css";
import type { GeneralRun } from "../generalRun";
import { WaitingBuddy } from "./WaitingBuddy";

function CodeBlock({ children, className }: { children?: React.ReactNode; className?: string }) {
  const [copied, setCopied] = useState(false);
  const text = String(children ?? "").replace(/\n$/, "");
  const lang = /language-(\w+)/.exec(className ?? "")?.[1];
  return (
    <div className="code-block">
      <div className="code-head">
        <span>{lang ?? "code"}</span>
        <button
          className="link"
          onClick={() => {
            navigator.clipboard.writeText(text);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
        >
          {copied ? "Copied ✓" : "Copy"}
        </button>
      </div>
      <pre>
        <code>{text}</code>
      </pre>
    </div>
  );
}

/** The general agent's answer, with its plan and self-check result. */
export function GeneralAnswer({ run, running }: { run: GeneralRun; running: boolean }) {
  const ev = run.evaluation;
  return (
    <div className="general">
      <div className="board-title">
        <div className="eyebrow">General mode</div>
        <h1 className="task-title">{run.task}</h1>
      </div>

      {run.plan.length > 0 && (
        <motion.div className="card plan-card" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
          <div className="eyebrow">{run.attempt > 1 ? `Plan · attempt ${run.attempt}` : "Plan"}</div>
          <ol>
            {run.plan.map((p, i) => (
              <motion.li key={`${run.attempt}-${i}`} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.06 }}>
                {p.replace(/^\d+\.\s*/, "")}
              </motion.li>
            ))}
          </ol>
        </motion.div>
      )}

      {run.answer ? (
        <motion.div className="card answer-card" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}>
          <div className="answer-head">
            <div className="eyebrow">Answer</div>
            {ev && (
              <div className="answer-badges">
                <span className={`chip ${ev.passed ? "ok" : "warn"}`}>{ev.passed ? "✓ Passed self-check" : "⚠ Did not fully pass"}</span>
                <span className="chip">score {ev.overall_score.toFixed(2)}</span>
                <span className="chip">{run.attempts} attempt{run.attempts > 1 ? "s" : ""}</span>
              </div>
            )}
          </div>
          <div className="markdown">
            <ReactMarkdown
              remarkPlugins={[remarkGfm, remarkMath]}
              rehypePlugins={[rehypeKatex]}
              components={{
                code({ className, children }) {
                  const block = /language-/.test(className ?? "") || String(children).includes("\n");
                  return block ? <CodeBlock className={className}>{children}</CodeBlock> : <code>{children}</code>;
                },
                pre({ children }) {
                  return <>{children}</>;
                },
              }}
            >
              {run.answer}
            </ReactMarkdown>
          </div>
          {ev && !ev.passed && ev.feedback && <div className="answer-feedback">Reviewer note: {ev.feedback}</div>}
        </motion.div>
      ) : (
        running && (
          <motion.div className="card answer-card skeleton-answer" initial={{ opacity: 0, y: 20, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ type: "spring", stiffness: 140, damping: 18 }}>
            <WaitingBuddy status={[...run.activity].reverse().find((a) => a.kind === "status")?.text ?? "Working on it"} />
          </motion.div>
        )
      )}

      {run.learned && run.learned.length > 0 && (
        <motion.div className="card learned-card" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
          <div className="eyebrow">🧠 Learned from this task</div>
          {run.learned.map((r, i) => (
            <div key={i} className="rule">
              {r.text}
            </div>
          ))}
        </motion.div>
      )}
    </div>
  );
}
