import { motion } from "framer-motion";
import type { Mode } from "../types";

const MODES: { id: Mode; label: string; title: string }[] = [
  { id: "analyst", label: "📊 Analyst", title: "Business questions on the company database: dashboards and reports" },
  { id: "general", label: "💻 General", title: "Maths, code and anything else: plans, runs code to test it, checks itself" },
];

export function ModeToggle({ mode, onChange, disabled }: { mode: Mode; onChange: (m: Mode) => void; disabled: boolean }) {
  return (
    <div className={`mode-toggle ${disabled ? "disabled" : ""}`} role="tablist" aria-label="Agent mode">
      {MODES.map((m) => (
        <button key={m.id} role="tab" aria-selected={mode === m.id} title={m.title} disabled={disabled} onClick={() => onChange(m.id)}
          className={mode === m.id ? "active" : ""}>
          {mode === m.id && <motion.span layoutId="mode-pill" className="mode-pill" transition={{ type: "spring", stiffness: 400, damping: 32 }} />}
          <span className="mode-label">{m.label}</span>
        </button>
      ))}
    </div>
  );
}
