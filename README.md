<p align="center">
  <img src="docs/assets/banner.svg" alt="EvolveAI: a self-learning AI data analyst" width="100%">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-4B4BF5?style=for-the-badge&logo=python&logoColor=white">
  <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-agent%20loop-141414?style=for-the-badge">
  <img alt="Gemini" src="https://img.shields.io/badge/Gemini-LLM-E5489A?style=for-the-badge&logo=googlegemini&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-SSE-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=141414">
  <img alt="Tests" src="https://img.shields.io/badge/tests-124%20passed-B6E36B?style=for-the-badge&logo=pytest&logoColor=141414">
</p>

<p align="center">
  <b>Ask a business question in plain English. Watch an AI analyst plan, query, fix and explain, live.<br>
  Every number on the dashboard comes from a SQL query you can open and check.</b>
</p>

<p align="center">
  <a href="#-main-features">Features</a> ·
  <a href="#-see-it-in-action">Demo</a> ·
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-test-report">Test report</a> ·
  <a href="#-proof-it-learns-the-benchmark">Benchmark</a>
</p>

---

## ✦ What is EvolveAI?

EvolveAI is a **self-improving AI agent**. It solves a task with tools, checks its own
work objectively, retries when the work fails the checks, and turns what it learned
into long-term memory. It keeps memories that help and forgets the ones that don't.

Its main use case is a **Data Analyst Agent**. Ask a business question and it explores a
company database with read-only SQL, builds a live dashboard and a report, and learns
the company's own definitions ("revenue excludes refunds", "ignore test accounts") from
corrections. It doesn't make the same mistake twice.

<p align="center">
  <img src="docs/assets/dashboard-live.gif" alt="A dashboard building itself live: panels appear one by one as their SQL runs" width="760">
  <br><sub>A dashboard building itself live. Each panel appears as soon as its SQL query returns.</sub>
</p>

---

## ✦ Main features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📊 Live AI dashboards</h3>
      Ask a broad question and the analyst designs a whole dashboard. It streams every step
      over Server-Sent Events, so you see panels appear as their queries finish.
      <br><br>
      <b>15 panel types:</b> KPI, gauge, line, area, bar, ranking, stacked, combo, donut,
      treemap, funnel, radar, scatter, heatmap and table. Panels sit in a 12-column bento
      grid, and each dashboard gets a colour palette that suits its topic.
    </td>
    <td width="50%" valign="top">
      <h3>🔢 The model never writes the numbers</h3>
      The model writes SQL. The server runs it and the results become the charts.
      Every panel has <b>View SQL</b>, and the report's appendix lists every query with its data.
      <br><br>
      📍 <b>Pins</b> mark notable points such as "Diwali spike". The server checks that every
      pin sits on a real data point before it's drawn.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🛠️ Fixes its own mistakes</h3>
      If a query fails or returns the wrong shape, the analyst reads the error, rewrites
      the query and tries again. When something stands out, it adds <b>drill-down</b>
      panels that explain it.
    </td>
    <td valign="top">
      <h3>🧠 Learns company rules</h3>
      Corrections become rules in long-term memory (ChromaDB): episodic, semantic and
      procedural. A learning gate keeps only confident lessons. Each memory tracks its
      uses and successes, and memories that keep failing to help are pruned.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🔒 Read-only by design</h3>
      The database is opened with <code>mode=ro</code>, and a SQLite authorizer allows only
      <code>SELECT</code>. There's one statement per call, a query timeout and a row cap.
      Python is switched off in analyst mode, so nothing can get around these guards.
    </td>
    <td valign="top">
      <h3>📄 Reports you can hand over</h3>
      Each dashboard comes with a headline, findings, recommendations and caveats, plus a
      printable report. Export it as <b>PDF</b> or <b>Markdown</b>.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>💻 General mode</h3>
      Give it any task: code, maths or questions. It plans, runs Python to test its code,
      uses an exact calculator, grades its own answer, retries if needed and keeps the
      lessons.
    </td>
    <td valign="top">
      <h3>✨ A web app with motion</h3>
      React, Framer Motion, Three.js and Recharts. Features include 3D hero objects,
      3D card tilt with a mouse spotlight, a full-screen chart view, animated gauges and
      funnels, and waiting animations while the agent works.
    </td>
  </tr>
</table>

---

## ✦ See it in action

<p align="center">
  <img src="docs/assets/intro.gif" alt="Opening the analyst from the landing page: coloured columns wipe in, the logo builds itself, then the columns lift away" width="760">
  <br><sub>From the landing page into the app. The logo's bars become the page transition.</sub>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/assets/landing.png" alt="Landing page"><p align="center"><sub><b>Landing page</b>: an ASCII database made of live SQL</sub></p></td>
    <td width="50%"><img src="docs/assets/app-home.png" alt="Analyst home"><p align="center"><sub><b>Analyst home</b>: ask anything about the business</sub></p></td>
  </tr>
  <tr>
    <td><img src="docs/assets/focus.png" alt="Full-screen chart with a pinned note"><p align="center"><sub><b>Full-screen view</b> with a pinned note</sub></p></td>
    <td><img src="docs/assets/report.png" alt="Printable report"><p align="center"><sub><b>Report</b>: PDF and Markdown export</sub></p></td>
  </tr>
</table>

<details>
<summary><b>🖼️ Show the full dashboard</b></summary>
<br>
<p align="center"><img src="docs/assets/dashboard-board.png" alt="A full dashboard: KPIs, gauges, trend with a pin, funnel, combo, treemap, stacked bars, radar, scatter, heatmap and ranking" width="100%"></p>
</details>

<sub>The screenshots come from a replayed sample run (sample data), so you can see every chart type in one dashboard.</sub>

---

## ✦ How it works

<p align="center">
  <img src="docs/assets/pipeline.svg" alt="Recall, plan, query, repair, dig in, report, then learn rules for next time" width="100%">
</p>

```
Solve:  retrieve memory -> plan -> execute (tool loop) -> evaluate --fail, retries left--> plan again
                                                              \--pass / out of retries--> best attempt
Learn:  reflect -> learn (gated) -> store episode + credit/blame the memories that were used
```

| Part | What it does |
|---|---|
| **Tools** (`backend/src/tools`) | Analyst mode: `list_tables`, `describe_table`, `run_sql` (read-only) and `calculator`. General mode: `calculator` (exact maths, no `eval`), `run_python_code` (subprocess with a timeout), `current_datetime` |
| **Dashboard pipeline** (`backend/src/analyst/dashboard.py`) | Plans panels, sizes and a palette; runs each panel's SQL and repairs it; adds drill-downs and pins; writes insights and the report |
| **Evaluation** (`backend/src/evaluation`) | Objective checks first (syntax check, then running the code blocks), then a judge model (`JUDGE_MODEL`, ideally different from the executor). A failed objective check overrides the judge. |
| **Retry loop** | Up to `MAX_RETRIES` re-plans using the judge's feedback. Returns the best attempt, not just the last one. |
| **Memory** (`backend/src/memory`) | Episodic, semantic and procedural memory in ChromaDB, separated per user. Filters out irrelevant memories by distance, labels failed episodes and prunes memories that don't help. |
| **Learning gate** | From a passed task: lessons with confidence ≥ 0.75. From a failed task: only procedural "do this differently" lessons with confidence ≥ 0.9, never facts. |
| **Cost control** | Skips reflection on a clean first-try pass. The API answers first and learns in the background. |
| **Web app** (`frontend/`) | React 19, Vite, Recharts, Framer Motion, Three.js, Lenis. See [`frontend/README.md`](frontend/README.md). |

---

## ✦ Quick start

**Needs:** Python 3.11+, Node.js 20+ and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
# 1. Backend
cd backend
python -m venv venv
venv\Scripts\activate              # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env             # macOS/Linux: cp .env.example .env   then set GOOGLE_API_KEY
python data/make_demo_db.py        # build the demo database (once)
uvicorn src.api.app:app --port 8000

# 2. Frontend (second terminal)
cd frontend
npm install
npm run dev                        # open http://localhost:5173
```

> `pip install -r requirements.txt` also works from the repo root. The root file points to `backend/requirements.txt`.

**Other ways to run it** (from `backend/`):

```bash
python main.py                                                 # interactive CLI
uvicorn src.api.app:app --reload                               # API docs at http://localhost:8000/docs
python -m src.analyst.onboard                                  # teach the analyst the house rules (~10 min)
python -m benchmarks.run_benchmark --suite analyst --limit 1   # quick benchmark (a few API calls)
python -m benchmarks.run_benchmark --suite analyst             # full: baseline vs learning
```

---

## ✦ The demo company: Kirana Cart

`backend/data/make_demo_db.py` builds **Kirana Cart**, a fictional Indian online grocery
store: a SQLite database with about 1,800 customers and two and a half years of orders,
generated from a fixed seed. Like real company data, it's messy:

- `orders` is a legacy table that stopped updating in June 2025. `orders_v2` is current.
- Money columns are stored in **paise**, not rupees.
- Only `delivered` orders count.
- 40 internal QA accounts (`@kiranacart.test`) place large fake orders.
- Partial refunds live in a separate `refunds` table.
- The business reports by Indian financial year (April to March).

None of this is written in the schema. A new analyst, human or AI, gets these wrong until
someone corrects them, and that's exactly what the agent learns. Run **onboarding**
(`python -m src.analyst.onboard`) to teach it these rules once. The **Memory** switch in the
app turns the learned rules on and off, so you can see the difference.

To use your own data, point `ANALYST_DB_PATH` at a SQLite file. Set `ANALYST_MODE=false`
to go back to the general tools.

---

## ✦ Test report

All tests run **offline**: they use fake models, so they need no API key and cost nothing.

```bash
cd backend && pytest -q
```

<p align="center"><img alt="124 passed" src="https://img.shields.io/badge/pytest-124%20passed%20·%200%20failed-B6E36B?style=for-the-badge&logo=pytest&logoColor=141414"></p>

| Test file | What it checks | Tests | Result |
|---|---|---:|:---:|
| `test_analyst.py` | Demo database is deterministic and messy on purpose, read-only SQL tools (writes blocked, row limit, timeout), every revenue rule changes the answer | 33 | ✅ 33/33 |
| `test_benchmark_tasks.py` | Every benchmark answer is right: reference solutions pass their own checks | 46 | ✅ 46/46 |
| `test_dashboard.py` | Dashboard pipeline with a scripted model: planning, query repair, drill-downs, new chart shapes, palette, sizes, pins on real points, report | 11 | ✅ 11/11 |
| `test_memory.py` | Save and recall, per-user isolation, irrelevant memories kept out, failed episodes labelled, unhelpful memories pruned, entity recall | 7 | ✅ 7/7 |
| `test_llm_calls.py` | Retry on provider outages, recovery from messy structured output | 7 | ✅ 7/7 |
| `test_tools_and_verifier.py` | Safe calculator (rejects unsafe input), Python tool (errors and timeouts), verifier and benchmark checks | 8 | ✅ 8/8 |
| `test_api.py` | Health and API-key auth, hashed user ids, rate limiter, streaming picks the right mode | 5 | ✅ 5/5 |
| `test_graph.py` | Agent graph: retries, best-attempt selection, tool loop, learning | 4 | ✅ 4/4 |
| `test_acceptance.py` | Acceptance checks reach the agent as reviewer feedback | 3 | ✅ 3/3 |
| **Total** | | **124** | **✅ 124 passed in ~60 s** |

**Frontend:** `npx tsc -b` (type check) ✅ and `npm run build` ✅.

<sub>Run on 7 Dec 2026 with Python 3.14 on Windows 11.</sub>

---

## ✦ Proof it learns: the benchmark

Every task has a ground-truth check: an exact number, unit tests or exact JSON. In
**learning** mode the agent first runs the *train* tasks with learning on, then scores the
*test* tasks using that memory. **Baseline** mode scores the same test tasks with no memory.
Test tasks get **no** feedback, so the agent only passes them if it remembered the lesson.

| Suite | What it tests | Baseline (no memory) | With learning |
|---|---|---|---|
| `analyst` (8 test questions) | Business questions on Kirana Cart | 6/8 correct · 29 tool calls · ~4.5 min each | **8/8 correct · 8.4 tool calls · ~1.7 min each** |
| `private` (10 test tasks) | Rules of a fictional company that no model can know in advance | 1/10 | **10/10** |
| `general` (18 test tasks) | Maths, code and format puzzles | 100% | 100%, with fewer retries |

In the analyst baseline, the agent's own judge passed both wrong answers. With memory, the
judge and the ground truth agreed on all 8. These are single Gemini runs, so treat them as
indicative; use `--repeats 3` for mean and spread.

<details>
<summary><b>What the benchmark report contains</b></summary>

- `pass_rate` for each mode and `learning_gain` (the difference between them)
- `judge_agreement` / `judge_false_pass`: how often the agent's own judge agreed with the ground truth
- `first_try_pass_rate` / `avg_attempts`: learning often shows up first as *fewer retries*
- `avg_tool_calls` / `avg_seconds`: memory also shows up as less exploring
- `--repeats 3` runs everything 3 times and reports mean and std
- Tasks lost to provider or network errors are skipped, not counted as failures

To add tasks, edit `benchmarks/make_tasks.py`, `make_private_tasks.py` or
`make_analyst_tasks.py` and regenerate. `pytest tests/test_benchmark_tasks.py` proves the
answer key is correct.
</details>

---

## ✦ API

| Endpoint | |
|---|---|
| `POST /analyst/dashboard/stream` | Builds a dashboard live (Server-Sent Events: `plan`, `panel`, `annotations`, `insights`, `done`, …) |
| `GET /analyst/info` | Tables and learned rules |
| `POST /run` `{"task": "...", "mode": "general", "use_memory": true, "learn": true}` | Solves a task, returns the result and learns in the background |
| `POST /run/stream` | Same as `/run`, as Server-Sent Events |
| `GET /memories?query=...` | Searches the caller's own memories |
| `GET /health` | Liveness check |

When `API_KEYS` is set, send an `X-API-Key` header. Each key gets its own memory namespace.

---

## ✦ Project structure

```
EvolveAI/
├── backend/
│   ├── src/
│   │   ├── agent/        LangGraph solve-and-learn loop
│   │   ├── analyst/      dashboard pipeline, onboarding, schemas
│   │   ├── api/          FastAPI app (SSE streaming)
│   │   ├── memory/       ChromaDB memory manager
│   │   ├── evaluation/   objective checks + judge
│   │   └── tools/        read-only SQL, calculator, Python
│   ├── benchmarks/       baseline vs learning benchmark
│   ├── data/             demo database generator
│   ├── tests/            124 offline tests
│   └── requirements.txt
├── frontend/             React app + landing page
├── docs/assets/          README images and animations
└── requirements.txt      → backend/requirements.txt
```

## ✦ Production notes

- `run_python_code` gives **process isolation, not a security sandbox**. For a public
  deployment, use a locked-down container or a hosted sandbox, or set `ENABLE_CODE_TOOL=false`.
- For a real company database, also give the agent a database user with read-only grants on
  only the tables it needs.
- The rate limiter is in-process. With several workers, use Redis.
- ChromaDB `PersistentClient` is for a single node. Use a Chroma server or pgvector when you scale out.
- `DASHBOARD_THINKING_BUDGET` (default 1024 tokens) caps how long the model thinks per step.

<p align="center">
  <sub>Built with LangGraph, Gemini, FastAPI and React · <a href="https://github.com/HelloRohit26/EvolveAI-Self-Learning-AI-Agent">github.com/HelloRohit26/EvolveAI-Self-Learning-AI-Agent</a></sub>
</p>
