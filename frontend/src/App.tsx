import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import Lenis from "lenis";
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchInfo, streamDashboard, streamTask } from "./api";
import { ActivityFeed } from "./components/ActivityFeed";
import { AnalystBuddy } from "./components/AnalystBuddy";
import { ChartPanel, PanelSkeleton } from "./components/ChartPanel";
import { GeneralAnswer } from "./components/GeneralAnswer";
import { Hero3D } from "./components/Hero3D";
import { InsightsPanel } from "./components/InsightsPanel";
import { KpiCard } from "./components/KpiCard";
import { ModeToggle } from "./components/ModeToggle";
import { ReportView } from "./components/ReportView";
import { RulesDrawer } from "./components/RulesDrawer";
import { EMPTY_GENERAL, reduceGeneral, startGeneral, type GeneralRun } from "./generalRun";
import { PALETTES, PaletteContext, panelSize } from "./palettes";
import type { Activity, AnalystEvent, AnalystInfo, Annotation, Insights, Mode, PaletteName, Panel, PanelHeader } from "./types";

const COPY: Record<Mode, { badge: string; line1: string; line2: string; sub: string; note: string; bubble: string; placeholder: string; suggestions: string[]; tokens: string[] }> = {
  analyst: {
    badge: "AI data analyst · Kirana Cart",
    line1: "Ask a business question.",
    line2: "Get a dashboard and a report.",
    sub: "The analyst plans the analysis, queries the database (read-only), fixes its own mistakes, digs into anything unusual, and writes up what it found. Every number traces back to a SQL query.",
    note: "your data, read-only",
    bubble: "every number is SQL",
    tokens: ["SELECT sum(net_paise)", "GROUP BY city", "WHERE status = 'delivered'", "JOIN refunds r", "fy 2025-26", "LIMIT 25", "avg(order_value)", "COUNT(DISTINCT customer_id)", "ORDER BY 2 DESC", "→ drill down"],
    placeholder: "Ask anything about the business, e.g. “Why did refunds go up in November?”",
    suggestions: [
      "How did the Diwali season (Oct–Nov 2026) go compared to last year?",
      "Give me a full business review of FY 2025-26",
      "Which cities and categories drive revenue, and where are refunds hurting us?",
      "How healthy is our customer base? Active customers, repeat buyers and churn risk",
    ],
  },
  general: {
    badge: "General agent · code, maths, anything",
    line1: "Give it a task.",
    line2: "It plans, tests and checks itself.",
    sub: "The agent makes a plan, runs Python to test its code and the calculator for exact maths, grades its own answer, retries if it falls short, and keeps the lessons for next time.",
    note: "plans, tests, retries",
    bubble: "and it remembers",
    tokens: ["def solve(n):", "assert f(3) == 7", "O(n log n)", "return memo[n]", "pytest -q", "EMI = P·r(1+r)ⁿ", "retry ×2", "score 0.93", "for i in range(n)", "✓ self-check"],
    placeholder: "Give a task, e.g. “Write a function that checks if a string is a palindrome”",
    suggestions: [
      "Write a Python function that returns the n-th prime number, with tests",
      "What is the EMI on a ₹25,00,000 loan at 8.5% a year for 20 years?",
      "Write a function that merges overlapping intervals, and test it on edge cases",
      "How many days are there between 15 Aug 1947 and 26 Jan 1950?",
    ],
  },
};

const savedMode = (localStorage.getItem("evolveai.mode") as Mode | null) ?? "analyst";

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
  palette: PaletteName;
  pins: Annotation[];
}

const EMPTY: RunState = {
  question: "", title: "", subtitle: "", planned: [], panels: [], failed: [],
  insights: null, markdown: "", activity: [], error: "", palette: "indigo", pins: [],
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
        palette: ev.palette in PALETTES ? ev.palette : "indigo",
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
    case "annotations":
      return ev.items?.length
        ? { ...s, pins: [...s.pins, ...ev.items], activity: push(act("observe", `Pinned ${ev.items.length} note${ev.items.length > 1 ? "s" : ""} on the charts`, ev.items.map((a: Annotation) => clip(`${a.x}: ${a.note}`)))) }
        : s;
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
  const [mode, setModeState] = useState<Mode>(savedMode === "general" ? "general" : "analyst");
  const [run, setRun] = useState<RunState>(EMPTY);
  const [gen, setGen] = useState<GeneralRun>(EMPTY_GENERAL);
  const [running, setRunning] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [showReport, setShowReport] = useState(false);
  const [showRules, setShowRules] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const [curtain, setCurtain] = useState(true);
  const lenisRef = useRef<Lenis | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setCurtain(false), 820);
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return () => clearTimeout(t);
    const lenis = new Lenis({ lerp: 0.09, smoothWheel: true, wheelMultiplier: 0.9 });
    lenisRef.current = lenis;
    let frame = requestAnimationFrame(function raf(time) {
      lenis.raf(time);
      frame = requestAnimationFrame(raf);
    });
    return () => { clearTimeout(t); cancelAnimationFrame(frame); lenis.destroy(); };
  }, []);

  const loadInfo = useCallback(() => {
    fetchInfo(mode).then((i) => { setInfo(i); setBackendDown(false); }).catch(() => setBackendDown(true));
  }, [mode]);

  const setMode = (m: Mode) => {
    if (running) return;
    localStorage.setItem("evolveai.mode", m);
    setModeState(m);
    toTop();
    setInput("");
  };
  useEffect(loadInfo, [loadInfo]);

  useEffect(() => {
    if (!running) return;
    const t0 = Date.now() - seconds * 1000;
    const id = setInterval(() => setSeconds((Date.now() - t0) / 1000), 250);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  const toTop = () => {
    if (lenisRef.current) lenisRef.current.scrollTo(0, { immediate: true });
    else window.scrollTo(0, 0);
  };

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || running) return;
    abort.current?.abort();
    abort.current = new AbortController();
    setSeconds(0);
    toTop();
    setRunning(true);
    setInput("");
    try {
      if (mode === "analyst") {
        setRun({ ...EMPTY, question: q, activity: [act("status", "Starting the analysis")] });
        await streamDashboard(q, useMemory, (ev) => setRun((s) => reduce(s, ev)), abort.current.signal);
      } else {
        setGen(startGeneral(q));
        await streamTask(q, "general", useMemory, (ev) => setGen((s) => reduceGeneral(s, ev)), abort.current.signal);
      }
    } catch (e: any) {
      if (e?.name !== "AbortError") {
        const message = e?.message || "Could not reach the backend.";
        if (mode === "analyst") setRun((s) => reduce(s, { type: "error", message }));
        else setGen((s) => reduceGeneral(s, { type: "error", detail: message }));
      }
    } finally {
      setRunning(false);
      loadInfo();
    }
  };

  const started = mode === "analyst" ? run.question !== "" : gen.task !== "";
  const copy = COPY[mode];
  const built = new Set(run.panels.map((p) => p.id));
  const pending = run.planned.filter((p) => !built.has(p.id) && !run.failed.includes(p.id));
  const byId = new Map(run.panels.map((p) => [p.id, p]));
  const pal = PALETTES[run.palette];
  const rules = info?.rules ?? [];
  const lastAct = run.activity[run.activity.length - 1];
  const reviewing = run.panels.length > 0 && pending.length === 0;
  const analystStatus = lastAct && (lastAct.kind === "status" || lastAct.kind === "repair")
    ? lastAct.text : reviewing ? "Reviewing the results" : "Planning the dashboard";

  return (
    <div className={`app ${running ? "working" : ""}`}>
      <AnimatePresence>
        {curtain && <Curtain key="curtain" />}
      </AnimatePresence>

      <div className="tokens" aria-hidden>
        {copy.tokens.map((t, i) => (
          <span key={`${mode}-${t}`} className="tok"
            style={{ "--x": `${[4, 78, 12, 86, 3, 72, 22, 90, 8, 64][i]}%`, "--y": `${[16, 12, 44, 38, 72, 66, 88, 84, 30, 92][i]}%`, "--d": (i % 5) / 4 } as React.CSSProperties}>
            {t}
          </span>
        ))}
      </div>

      <header className="topbar no-print">
        <div className="brand" onClick={() => { if (!running) { setRun(EMPTY); setGen(EMPTY_GENERAL); toTop(); } }}>
          <div className="logo"><Logo /></div>
          <span>EvolveAI <b>{mode === "analyst" ? "Analyst" : "Agent"}</b></span>
        </div>
        <ModeToggle mode={mode} onChange={setMode} disabled={running} />
        <div className="top-pills">
          {mode === "analyst" && info?.available && (
            <span className="pill" title={info.tables.map((t) => `${t.name}: ${t.rows.toLocaleString("en-IN")} rows`).join("\n")}>
              <span className="dot live" /> {info.database} · {info.tables.length} tables
            </span>
          )}
          <button className="pill brain" onClick={() => setShowRules(true)}>
            🧠 {rules.length} {mode === "analyst" ? "rule" : "lesson"}{rules.length === 1 ? "" : "s"} learned
          </button>
          <label className="switch" title="Use what the agent learned from earlier tasks">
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
      {mode === "analyst" && info && !info.available && (
        <div className="banner no-print">
          No database yet. In <code>backend</code>, run <code>python data/make_demo_db.py</code> and restart the server.
        </div>
      )}

      <LayoutGroup>
        <AnimatePresence mode="wait">
          {!started ? (
            <motion.main key={`hero-${mode}`} className="hero" exit={{ opacity: 0, y: -40, filter: "blur(6px)" }} transition={{ duration: 0.4, ease: [0.76, 0, 0.24, 1] }}>
              <motion.div className="hero-badge" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
                {copy.badge}
              </motion.div>
              <h1>
                <Words text={copy.line1} delay={0.15} /><br />
                <span className="grey"><Words text={copy.line2} delay={0.4} /></span>
              </h1>
              <motion.p className="hero-sub" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.75, duration: 0.6 }}>
                {copy.sub}
              </motion.p>
              <motion.div className="hero-stage" initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.35, type: "spring", stiffness: 90, damping: 16 }}>
                <Hero3D mode={mode} busy={running} className="hero-canvas" />
                <div className="annotation">
                  {copy.note}
                  <svg viewBox="0 0 120 70"><path d="M4 10 C 40 4, 80 20, 108 56" /><path d="M96 54 L 109 58 L 108 44" /></svg>
                </div>
                <motion.div className="speech" initial={{ opacity: 0, scale: 0.6, rotate: -6 }} animate={{ opacity: 1, scale: 1, rotate: 0 }}
                  transition={{ delay: 1.1, type: "spring", stiffness: 260, damping: 14 }}>
                  <span className="speech-icon">✦</span>
                  <span className="speech-text">{copy.bubble}</span>
                </motion.div>
              </motion.div>
              <AskBox value={input} onChange={setInput} onAsk={ask} running={running} placeholder={copy.placeholder} big />
              <div className="suggestions">
                {copy.suggestions.map((s, i) => (
                  <motion.button key={s} className="suggestion" onClick={() => ask(s)}
                    initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.9 + i * 0.07, type: "spring", stiffness: 160, damping: 18 }}
                    whileHover={{ y: -3, rotate: i % 2 ? 0.6 : -0.6 }} whileTap={{ scale: 0.98 }}>
                    {s}
                  </motion.button>
                ))}
              </div>
            </motion.main>
          ) : mode === "general" ? (
            <motion.main key="work-general" className="workspace" initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}>
              <ActivityFeed items={gen.activity} running={running} seconds={seconds} mode={mode} />
              <section className="board">
                <div className="board-top no-print">
                  <AskBox value={input} onChange={setInput} onAsk={ask} running={running} placeholder={copy.placeholder} />
                </div>
                <GeneralAnswer run={gen} running={running} />
              </section>
            </motion.main>
          ) : (
            <motion.main key="work" className="workspace" initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}>
              <ActivityFeed items={run.activity} running={running} seconds={seconds} mode={mode} />
              <section className="board">
                <div className="board-top no-print">
                  <AskBox value={input} onChange={setInput} onAsk={ask} running={running} placeholder={copy.placeholder} />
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

                <AnimatePresence>
                  {running && run.planned.length === 0 && !run.error && (
                    <AnalystBuddy key="planning" status={analystStatus} />
                  )}
                </AnimatePresence>

                <PaletteContext.Provider value={pal}>
                  <div className="bento" style={{ "--accent": pal.accent, "--accent-soft": pal.soft } as React.CSSProperties}>
                    <AnimatePresence>
                      {run.planned.filter((h) => !run.failed.includes(h.id)).map((h, i) => {
                        const p = byId.get(h.id);
                        if (!p) return <PanelSkeleton key={h.id} title={h.title} kind={h.kind} size={panelSize(h)} index={i} />;
                        return p.kind === "kpi"
                          ? <KpiCard key={h.id} panel={p} index={i} />
                          : <ChartPanel key={h.id} panel={p} index={i} pins={run.pins.filter((a) => a.panel_id === p.id)} />;
                      })}
                    </AnimatePresence>
                  </div>
                </PaletteContext.Provider>

                {run.insights ? (
                  <InsightsPanel insights={run.insights} onOpenReport={() => setShowReport(true)} />
                ) : (
                  reviewing && running && (
                    <div className="insights"><AnalystBuddy key="reviewing" status={analystStatus} /></div>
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
      <AnimatePresence>{showRules && <RulesDrawer rules={rules} mode={mode} onClose={() => setShowRules(false)} />}</AnimatePresence>
    </div>
  );
}

function AskBox({ value, onChange, onAsk, running, placeholder, big }: {
  value: string; onChange: (v: string) => void; onAsk: (q: string) => void; running: boolean; placeholder: string; big?: boolean;
}) {
  return (
    <motion.form layoutId="askbox" className={`ask ${big ? "big" : ""}`} onSubmit={(e) => { e.preventDefault(); onAsk(value); }}>
      <input value={value} onChange={(e) => onChange(e.target.value)} disabled={running}
        placeholder={running ? "The agent is working…" : placeholder} />
      <button className="btn primary" disabled={running || !value.trim()}>
        {running ? <span className="spinner light" /> : "Go"}
      </button>
    </motion.form>
  );
}

const EASE_IO = [0.76, 0, 0.24, 1] as const;
const COLS = ["#4B4BF5", "#E5489A", "#B6E36B", "#4B4BF5", "#E5489A"];

/** Arrival from the landing page: the logo's bars do a little data-bounce, then the
 *  ink columns lift away one by one and a coloured wave trails behind them. */
function Curtain() {
  return (
    <motion.div className="curtain" exit={{ opacity: 1 }} transition={{ duration: 1.25 }}>
      {COLS.map((c, i) => (
        <span key={i} className="cur-col" style={{ "--i": i } as React.CSSProperties}>
          <motion.b style={{ background: c }} exit={{ y: "-101%" }} transition={{ duration: 0.8, ease: EASE_IO, delay: 0.22 + i * 0.05 }} />
          <motion.em exit={{ y: "-101%" }} transition={{ duration: 0.8, ease: EASE_IO, delay: 0.1 + i * 0.05 }} />
        </span>
      ))}
      <motion.div className="curtain-inner" exit={{ y: -36, opacity: 0, filter: "blur(6px)" }} transition={{ duration: 0.4, ease: EASE_IO }}>
        <div className="curtain-mark">
          <svg viewBox="0 0 20 20" aria-hidden>
            {[{ x: 2, y: 10, h: 8 }, { x: 8, y: 5, h: 13 }, { x: 14, y: 1, h: 17 }].map((b, i) => (
              <motion.rect key={i} x={b.x} y={b.y} width="4" height={b.h} rx="2" fill={COLS[i]}
                style={{ transformBox: "fill-box", originY: 1 }}
                animate={{ scaleY: [1, 0.35, 1.25, 0.9, 1] }}
                transition={{ duration: 0.75, delay: 0.05 + i * 0.07, ease: "easeInOut" }} />
            ))}
          </svg>
          <span className="curtain-word">
            {[..."EvolveAI"].map((ch, i) => (
              <motion.i key={i} animate={{ y: [0, -7, 0] }} transition={{ duration: 0.45, delay: 0.15 + i * 0.035, ease: "easeOut" }}>{ch}</motion.i>
            ))}
          </span>
        </div>
        <div className="curtain-meta">
          <motion.b initial={{ opacity: 1 }} animate={{ opacity: [1, 0, 1] }} transition={{ duration: 0.4, delay: 0.2 }}>
            <motion.span initial={{ opacity: 1 }} animate={{ opacity: 0 }} transition={{ delay: 0.4, duration: 0.01 }} style={{ position: "absolute" }}>100%</motion.span>
            <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.4, duration: 0.01 }}>ready ✓</motion.span>
          </motion.b>
          <span> · analyst online</span>
        </div>
      </motion.div>
    </motion.div>
  );
}

function Logo() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden>
      <rect x="2" y="10" width="4" height="8" rx="2" /><rect x="8" y="5" width="4" height="13" rx="2" /><rect x="14" y="1" width="4" height="17" rx="2" className="hi" />
    </svg>
  );
}

/** Headline words rise in one after another, with a little spring. */
function Words({ text, delay = 0 }: { text: string; delay?: number }) {
  return (
    <>
      {text.split(" ").map((w, i, all) => (
        <motion.span key={`${w}-${i}`} className="word" initial={{ opacity: 0, y: "0.6em", rotate: 4 }} animate={{ opacity: 1, y: 0, rotate: 0 }}
          transition={{ delay: delay + i * 0.06, type: "spring", stiffness: 180, damping: 18 }}>
          {w}{i < all.length - 1 ? "\u00a0" : ""}
        </motion.span>
      ))}
    </>
  );
}
