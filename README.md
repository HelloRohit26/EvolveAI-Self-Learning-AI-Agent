# EVOLVE AI: a self-improving agent

EVOLVE AI solves a task with tools, checks its own work objectively, retries if
the work fails the checks, and turns what it learned into long-term memory that
it reuses (or forgets) based on whether that memory actually helps.

Its main use case is a **Data Analyst Agent**: ask a business question in plain
English, and it explores a company database with read-only SQL tools, answers with
the SQL it used, and learns the company's own metric definitions ("revenue
excludes refunds", "ignore test accounts") from corrections, so it does not repeat
the same mistake next time.

```
Solve:  retrieve memory -> plan -> execute (tool loop) -> evaluate --fail, retries left--> plan again
                                                              \--pass / out of retries--> best attempt
Learn:  reflect -> learn (gated) -> store episode + credit/blame the memories that were used
```

| Part | What it does |
|---|---|
| **Tools** (`src/tools`) | Analyst mode: `list_tables`, `describe_table`, `run_sql` (read-only) and `calculator`. General mode: `calculator` (exact maths, no `eval`), `run_python_code` (subprocess with a timeout), `current_datetime` |
| **Evaluation** (`src/evaluation`) | Objective checks first (syntax check, then actually running code blocks), then a judge model (`JUDGE_MODEL`, ideally different from the executor). A failed objective check overrides the judge. |
| **Retry loop** | Up to `MAX_RETRIES` re-plans using the judge's feedback. Returns the best attempt, not just the last one. |
| **Memory** (`src/memory`) | Episodic, semantic and procedural memory in ChromaDB, separated per user. Irrelevant memories are filtered out by distance. Failed episodes are labelled. Every memory tracks uses and successes, and learned memories that keep not helping are pruned. |
| **Learning gate** | From a passed task: lessons with confidence >= 0.75. From a failed task: only procedural "do this differently" lessons with confidence >= 0.9, never facts. |
| **Cost control** | Reflection and learning are skipped on a clean first-try pass. The API answers first and learns in the background. |

## Setup

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (source venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
copy .env.example .env         # then set GOOGLE_API_KEY
```

## Run

```bash
python data/make_demo_db.py                     # build the demo database (once)
python main.py                                  # interactive CLI
uvicorn src.api.app:app --reload                # HTTP API  ->  http://localhost:8000/docs
pytest -q                                       # offline tests (no API key or cost)
python -m benchmarks.run_benchmark --suite analyst --limit 1   # quick benchmark (a few API calls)
python -m benchmarks.run_benchmark --suite analyst             # full: baseline vs learning
```

## Data Analyst mode

`data/make_demo_db.py` builds **Kirana Cart**, a fictional Indian online grocery
store (SQLite, about 1,800 customers and two and a half years of orders). The data is
generated from a fixed seed, and it is messy in the ways real company data is:

- `orders` is a legacy table that stopped updating in June 2025; `orders_v2` is current.
- Money columns are stored in **paise**, not rupees.
- Only `delivered` orders count; cancelled, returned and pending orders do not.
- 40 internal QA accounts (`@kiranacart.test`) place large fake orders.
- Partial refunds live in a separate `refunds` table.
- The business reports by Indian financial year (April to March).

None of this is written in the schema. A new analyst, human or AI, gets these wrong
until someone corrects them, and that is exactly what the agent learns.

Ask it things like *"What was Kirana Cart's net revenue in July 2026?"* or *"How
many active customers did Mumbai have on 31 August 2026?"*. It inspects the tables,
runs SQL, checks odd results, and replies with the answer plus the final SQL query.

**Safety.** The agent can only read. The database is opened with `mode=ro`, and a
SQLite authorizer allows only `SELECT`, so `INSERT`, `UPDATE`, `DELETE`, `DROP`,
`ATTACH` and `PRAGMA` writes are refused. Only one statement runs per call, slow
queries are stopped after `SQL_TIMEOUT_SEC`, and results are capped at
`SQL_MAX_ROWS`. The Python tool is turned off in analyst mode, because code could
open the file directly and bypass all of this.

To use your own data, point `ANALYST_DB_PATH` at a SQLite file (absolute path).
Set `ANALYST_MODE=false` to go back to the general tools.

## Live dashboards and reports

Ask a broad question (*"How did the Diwali season go compared to last year?"*) and
the analyst builds a whole dashboard, live, in the web app (`../frontend`):

```
plan the dashboard (KPIs + charts, using learned company rules)
  -> run each panel's SQL; if it fails or returns the wrong shape, fix the query and retry
  -> look at the results, note what stands out, add drill-down panels that explain it
  -> write headline, findings, recommendations and caveats -> full report
```

**The model never writes the numbers.** It writes SQL; the server runs it on the
database and the results become the charts. Every panel has a "View SQL" button, and
the report's appendix holds every query and its data, so any number can be checked.

| Piece | Where |
|---|---|
| Pipeline | `src/analyst/dashboard.py` (`DashboardAgent.run` yields events) |
| API | `POST /analyst/dashboard/stream` (Server-Sent Events), `GET /analyst/info` (tables and learned rules) |
| UI | `frontend/`: React, Recharts, Framer Motion. Live agent activity, animated KPIs and charts, report with PDF and Markdown export |

Give the analyst its company knowledge once with **onboarding**: it answers the
analyst benchmark's practice questions with reviewer feedback and keeps the rules it
learns (about 10 minutes):

```bash
python -m src.analyst.onboard
```

Without onboarding, dashboards still work, but the analyst does not know house rules
such as "exclude internal test accounts". The Memory switch in the UI turns the
learned rules on and off, so you can see the difference.

Run the app (two terminals):

```bash
uvicorn src.api.app:app --port 8000          # in backend/
npm install && npm run dev                    # in frontend/  ->  http://localhost:5173
```

`DASHBOARD_THINKING_BUDGET` (default 1024 tokens) caps how long the model thinks per
step. Unlimited thinking took over two minutes per step without better results.

### API

| Endpoint | |
|---|---|
| `GET /health` | liveness |
| `POST /run` `{"task": "...", "mode": "general", "use_memory": true, "learn": true}` | solve, return result, learn in the background. `mode` is `analyst` (SQL tools) or `general` (Python, calculator); empty = `ANALYST_MODE` |
| `POST /run/stream` | same, as Server-Sent Events: `step` (memory, plan, tool calls, self-check), `done`, `learned`, `error` |
| `GET /memories?query=...` | search the caller's own memories |

Send `X-API-Key` when `API_KEYS` is set. Each key gets its own memory namespace.

## Proving it improves: the benchmark

Every task has a ground-truth check (an exact number, unit tests or exact JSON). The
**learning** mode first runs the *train* tasks with learning on, then scores the
*test* tasks using that memory. The **baseline** mode scores the same test tasks
with no memory. There are three suites (`--suite`):

| Suite | What it tests |
|---|---|
| `analyst` | Business questions on Kirana Cart. Answers come from reference SQL run on the database. |
| `private` | Rules of a fictional logistics company that no model can know in advance. |
| `general` | Maths, code and format puzzles: the model's own skill. |

In `analyst` and `private`, training tasks get reviewer feedback (the failed check
is shown to the agent, like a senior analyst saying "that number is wrong"). Test
tasks get **no** feedback, so they pass only if the agent remembered the lesson.

### Results so far (Gemini, single runs)

| Suite | Baseline (no memory) | With learning |
|---|---|---|
| `analyst` (8 test questions) | 6/8 correct, 29 tool calls and ~4.5 min per question | **8/8 correct, 8.4 tool calls and ~1.7 min per question** |
| `private` (10 test tasks) | 1/10 | **10/10** |
| `general` (18 test tasks) | 100% | 100%, with fewer retries |

In the analyst baseline, the agent's own judge passed both wrong answers; with
memory, judge and ground truth agreed on all 8. These are single runs, so treat them
as indicative; use `--repeats 3` for mean and spread.

The report includes:

- `pass_rate` for each mode and `learning_gain` (the difference between them)
- `judge_agreement` / `judge_false_pass`: how often the agent's own judge agreed
  with the ground truth. A high false-pass count means the judge is too lenient.
- `first_try_pass_rate` / `avg_attempts`: learning often shows up first as *fewer retries*.
- `avg_tool_calls` / `avg_seconds`: memory also shows up as less exploring.
- `--repeats 3` runs everything 3 times and reports mean and std, because LLM results are noisy.
- Tasks lost to provider or network errors are skipped, not counted as failures. After
  3 such tasks in a row the run stops and saves nothing.

To add tasks, edit `benchmarks/make_tasks.py`, `make_private_tasks.py` or
`make_analyst_tasks.py` and regenerate. Every numeric answer is
computed by code, and every coding task carries a reference solution;
`pytest tests/test_benchmark_tasks.py` proves the answer key is correct. Add tasks from
your real use case: the benchmark is only as meaningful as its tasks.

## Production notes

- `run_python_code` is **process isolation, not a security sandbox**. For a public
  deployment, run the server in a locked-down container (no network, read-only
  filesystem, CPU and memory limits) or use a hosted sandbox. Otherwise set `ENABLE_CODE_TOOL=false`.
- For a real company database, also give the agent a database user with read-only
  grants on only the tables it needs. Do not rely on the app-level guard alone.
- The rate limiter is in-process. With several workers, use Redis.
- ChromaDB `PersistentClient` is for a single node. Use a Chroma server or pgvector when you scale out.
