import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchInfo, streamDashboard } from "./api";
import { ActivityFeed } from "./components/ActivityFeed";
import { ChartPanel, PanelSkeleton } from "./components/ChartPanel";
import { InsightsPanel } from "./components/InsightsPanel";
import { KpiCard } from "./components/KpiCard";
import { ReportView } from "./components/ReportView";
import { RulesDrawer } from "./components/RulesDrawer";
import type { Activity, AnalystEvent, AnalystInfo, Insights, Panel, PanelHeader } from "./types";

const SUGGESTIONS = [
  "How did the Diwali season (Oct–Nov 2026) go compared to last year?",
  "Give me a full business review of FY 2025-26",
  "Which cities and categories drive revenue, and where are refunds hurting us?",
  "How healthy is our customer base? Active customers, repeat buyers and churn risk",
];

interface RunState {
  question: string;
  title: string;
  subtitle: string;
  planned: PanelHeader[];
  panels: Panel[];
  failed: string[];
  insights: Insights | null;
  markdown: string;
  activity: Activity[];
  error: string;
}

const EMPTY: RunState = {
  question: "", title: "", subtitle: "", planned: [], panels: [], failed: [],
  insights: null, markdown: "", activity: [], error: "",
};

let nextId = 1;
const act = (kind: Activity["kind"], text: string, detail?: string[]): Activity => ({ id: nextId++, kind, text, detail });
const clip = (s: string, n = 110) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

function reduce(s: RunState, ev: AnalystEvent): RunState {
  const push = (a: Activity) => {
    // Only the newest "status" line stays: milestones stay, chatter is replaced.
    const list = s.activity.length && s.activity[s.activity.length - 1].kind === "status" ? s.activity.slice(0, -1) : s.activity;
    return [...list, a];
  };
  switch (ev.type) {
    case "status":
      return { ...s, activity: push(ev.message.startsWith("Fixing") ? act("repair", ev.message) : act("status", ev.message)) };
    case "memory":
      return {
        ...s,
        activity: push(
          ev.rules.length
            ? act("memory", `Recalled ${ev.rules.length} company rule${ev.rules.length > 1 ? "s" : ""} I learned earlier`, ev.rules.slice(0, 6).map((r: string) => clip(r)))
            : act("memory", "No learned company rules yet: working from the schema alone"),
        ),
      };
    case "plan":
      return {
        ...s, title: ev.title, subtitle: ev.subtitle, planned: ev.panels,
        activity: push(act("plan", `Planned ${ev.panels.length} panels`, ev.approach)),
      };
    case "plan_extended":
      return { ...s, planned: [...s.planned, ...ev.panels] };
    case "panel": {
      const p: Panel = ev.panel;
      const note = p.repairs.length ? ` (fixed ${p.repairs.length}×)` : "";
      return { ...s, panels: [...s.panels, p], activity: push(act("panel", `${p.drilldown ? "Drilled into" : "Built"}: ${p.title}${note}`)) };
    }
    case "panel_error":
      return { ...s, failed: [...s.failed, ev.id], activity: push(act("error", `Skipped "${ev.title}": ${clip(ev.error, 90)}`)) };
    case "observations":
      return { ...s, activity: push(act("observe", "Something stood out, digging deeper", ev.items.map((o: string) => clip(o, 140)))) };
    case "insights":
      return {
        ...s,
        insights: { headline: ev.headline, summary: ev.summary, findings: ev.findings, recommendations: ev.recommendations, caveats: ev.caveats },
        activity: push(act("insight", `Wrote ${ev.findings.length} findings and ${ev.recommendations.length} recommendations`)),
      };
    case "done":
      return { ...s, markdown: ev.report_markdown, activity: push(act("done", `Dashboard and report ready in ${ev.seconds}s`)) };
    case "error":
      return { ...s, error: ev.message, activity: push(act("error", ev.message)) };
    default:
      return s;
  }
}

export default function App() {
  const [info, setInfo] = useState<AnalystInfo | null>(null);
  const [backendDown, setBackendDown] = useState(false);
  const [input, setInput] = useState("");
  const [useMemory, setUseMemory] = useState(true);
  const [run, setRun] = useState<RunState>(EMPTY);
  const [running, setRunning] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [showReport, setShowReport] = useState(false);
  const [showRules, setShowRules] = useState(false);
  const abort = useRef<AbortController | null>(null);

  const loadInfo = useCallback(() => {
    fetchInfo().then((i) => { setInfo(i); setBackendDown(false); }).catch(() => setBackendDown(true));
  }, []);
  useEffect(loadInfo, [loadInfo]);

  useEffect(() => {
    if (!running) return;
    const t0 = Date.now() - seconds * 1000;
    const id = setInterval(() => setSeconds((Date.now() - t0) / 1000), 250);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || running) return;
    abort.current?.abort();
    abort.current = new AbortController();
    setRun({ ...EMPTY, question: q, activity: [act("status", "Starting the analysis")] });
    setSeconds(0);
    setRunning(true);
    setInput("");
    try {
      await streamDashboard(q, useMemory, (ev) => setRun((s) => reduce(s, ev)), abort.current.signal);
    } catch (e: any) {
      if (e?.name !== "AbortError") setRun((s) => reduce(s, { type: "error", message: e?.message || "Could not reach the backend." }));
    } finally {
      setRunning(false);
      loadInfo();
    }
  };

  const started = run.question !== "";
  const built = new Set(run.panels.map((p) => p.id));
  const pending = run.planned.filter((p) => !built.has(p.id) && !run.failed.includes(p.id));
  const kpis = run.panels.filter((p) => p.kind === "kpi");
  const charts = run.panels.filter((p) => p.kind !== "kpi");
  const rules = info?.rules ?? [];

  return (
    <div className="app">
      <div className="bg-orbs" aria-hidden>
        <span className="orb o1" />
        <span className="orb o2" />
        <span className="orb o3" />
      </div>

      <header className="topbar no-print">
        <div className="brand" onClick={() => !running && setRun(EMPTY)}>
          <div className="logo">
            <svg viewBox="0 0 32 32" width="18" height="18"><path d="M7 22l6-7 5 4 7-10" stroke="white" strokeWidth="2.8" fill="none" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </div>
          <span>EvolveAI <b>Analyst</b></span>
        </div>
        <div className="top-pills">
          {info?.available && (
            <span className="pill" title={info.tables.map((t) => `${t.name}: ${t.rows.toLocaleString("en-IN")} rows`).join("\n")}>
              <span className="dot live" /> {info.database} · {info.tables.length} tables
            </span>
          )}
          <button className="pill brain" onClick={() => setShowRules(true)}>
            🧠 {rules.length} rule{rules.length === 1 ? "" : "s"} learned
          </button>
          <label className="switch" title="Apply the company rules learned from earlier corrections">
            <input type="checkbox" checked={useMemory} onChange={(e) => setUseMemory(e.target.checked)} disabled={running} />
            <span className="track"><span className="thumb" /></span>
            Memory
          </label>
        </div>
      </header>

      {backendDown && (
        <div className="banner no-print">
          Backend is not running. In <code>backend</code>, start it with <code>uvicorn src.api.app:app --reload</code>, then{" "}
          <button className="link" onClick={loadInfo}>retry</button>.
        </div>
      )}
      {info && !info.available && (
        <div className="banner no-print">
          No database yet. In <code>backend</code>, run <code>python data/make_demo_db.py</code> and restart the server.
        </div>
      )}

      <LayoutGroup>
        <AnimatePresence mode="wait">
          {!started ? (
            <motion.main key="hero" className="hero" exit={{ opacity: 0, y: -30 }} transition={{ duration: 0.35 }}>
              <motion.div className="hero-badge" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
                AI data analyst · Kirana Cart
              </motion.div>
              <motion.h1 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05, duration: 0.7 }}>
                Ask a business question.<br />
                <span className="grad">Get a dashboard and a report.</span>
              </motion.h1>
              <motion.p className="hero-sub" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 }}>
                The analyst plans the analysis, queries the database (read-only), fixes its own mistakes, digs into anything unusual,
                and writes up what it found. Every number traces back to a SQL query.
              </motion.p>
              <AskBox value={input} onChange={setInput} onAsk={ask} running={running} big />
              <div className="suggestions">
                {SUGGESTIONS.map((s, i) => (
                  <motion.button key={s} className="suggestion" onClick={() => ask(s)}
                    initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 + i * 0.07 }}
                    whileHover={{ y: -3 }}>
                    {s}
                  </motion.button>
                ))}
              </div>
            </motion.main>
          ) : (
            <motion.main key="work" className="workspace" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.4 }}>
              <ActivityFeed items={run.activity} running={running} seconds={seconds} />
              <section className="board">
                <div className="board-top no-print">
                  <AskBox value={input} onChange={setInput} onAsk={ask} running={running} />
                </div>
                <div className="board-title">
                  <div className="eyebrow">{run.question}</div>
                  <AnimatePresence mode="wait">
                    {run.title ? (
                      <motion.div key="t" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
                        <h1>{run.title}</h1>
                        <p className="muted">{run.subtitle}</p>
                      </motion.div>
                    ) : (
                      <motion.h1 key="p" className="thinking" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                        {run.error ? "Something went wrong" : "Designing your dashboard…"}
                      </motion.h1>
                    )}
                  </AnimatePresence>
                  {run.error && <div className="banner inline">{run.error}</div>}
                </div>

                <div className="kpi-row">
                  {kpis.map((p, i) => <KpiCard key={p.id} panel={p} index={i} />)}
                  <AnimatePresence>
                    {pending.filter((p) => p.kind === "kpi").map((p, i) => <PanelSkeleton key={p.id} title={p.title} kind="kpi" index={i} />)}
                  </AnimatePresence>
                </div>

                <div className="chart-grid">
                  {charts.map((p, i) => <ChartPanel key={p.id} panel={p} index={i} />)}
                  <AnimatePresence>
                    {pending.filter((p) => p.kind !== "kpi").map((p, i) => <PanelSkeleton key={p.id} title={p.title} kind={p.kind} index={i} />)}
                  </AnimatePresence>
                </div>

                {run.insights ? (
                  <InsightsPanel insights={run.insights} onOpenReport={() => setShowReport(true)} />
                ) : (
                  run.panels.length > 0 && running && (
                    <motion.div className="writing" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                      <span className="spinner" /> The analyst is reviewing the results…
                    </motion.div>
                  )
                )}
              </section>
            </motion.main>
          )}
        </AnimatePresence>
      </LayoutGroup>

      <AnimatePresence>
        {showReport && run.insights && (
          <ReportView title={run.title} subtitle={run.subtitle} question={run.question} insights={run.insights}
            panels={run.panels} markdown={run.markdown} onClose={() => setShowReport(false)} />
        )}
      </AnimatePresence>
      <AnimatePresence>{showRules && <RulesDrawer rules={rules} onClose={() => setShowRules(false)} />}</AnimatePresence>
    </div>
  );
}

function AskBox({ value, onChange, onAsk, running, big }: {
  value: string; onChange: (v: string) => void; onAsk: (q: string) => void; running: boolean; big?: boolean;
}) {
  return (
    <motion.form layoutId="askbox" className={`ask ${big ? "big" : ""}`} onSubmit={(e) => { e.preventDefault(); onAsk(value); }}>
      <input value={value} onChange={(e) => onChange(e.target.value)} disabled={running}
        placeholder={running ? "The analyst is working…" : "Ask anything about the business, e.g. “Why did refunds go up in November?”"} />
      <button className="btn primary" disabled={running || !value.trim()}>
        {running ? <span className="spinner light" /> : "Analyse"}
      </button>
    </motion.form>
  );
}
