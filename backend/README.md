# EVOLVE AI: a self-improving agent

EVOLVE AI solves a task with tools, checks its own work objectively, retries if
the work fails the checks, and turns what it learned into long-term memory that
it reuses (or forgets) based on whether that memory actually helps.

```
Solve:  retrieve memory -> plan -> execute (tool loop) -> evaluate --fail, retries left--> plan again
                                                              \--pass / out of retries--> best attempt
Learn:  reflect -> learn (gated) -> store episode + credit/blame the memories that were used
```

| Part | What it does |
|---|---|
| **Tools** (`src/tools`) | `calculator` (exact maths, no `eval`), `run_python_code` (subprocess with a timeout), `current_datetime` |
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
python main.py                                  # interactive CLI
uvicorn src.api.app:app --reload                # HTTP API  ->  http://localhost:8000/docs
pytest -q                                       # offline tests (no API key or cost)
python -m benchmarks.run_benchmark --limit 2    # quick benchmark (costs a few API calls)
python -m benchmarks.run_benchmark              # full: baseline vs learning
```

### API

| Endpoint | |
|---|---|
| `GET /health` | liveness |
| `POST /run` `{"task": "...", "use_memory": true, "learn": true}` | solve, return result, learn in the background |
| `POST /run/stream` | same, as Server-Sent Events (`progress`, `done`, `error`) |
| `GET /memories?query=...` | search the caller's own memories |

Send `X-API-Key` when `API_KEYS` is set. Each key gets its own memory namespace.

## Proving it improves: the benchmark

`benchmarks/tasks.json` holds tasks with ground-truth checks (exact numbers, unit
tests, exact JSON). The **learning** mode first runs the *train* tasks with
learning on, then scores the *test* tasks using that memory. The **baseline** mode
scores the same test tasks with no memory. The report includes:

- `pass_rate` for each mode and `learning_gain` (the difference between them)
- `judge_agreement` / `judge_false_pass`: how often the agent's own judge agreed
  with the ground truth. A high false-pass count means the judge is too lenient.
- `first_try_pass_rate` / `avg_attempts`: learning often shows up first as *fewer retries*.
- `--repeats 3` runs everything 3 times and reports mean and std, because LLM results are noisy.

To add tasks, edit `benchmarks/make_tasks.py` and regenerate. Every numeric answer is
computed by code, and every coding task carries a reference solution;
`pytest tests/test_benchmark_tasks.py` proves the answer key is correct. Add tasks from
your real use case: the benchmark is only as meaningful as its tasks.

## Production notes

- `run_python_code` is **process isolation, not a security sandbox**. For a public
  deployment, run the server in a locked-down container (no network, read-only
  filesystem, CPU and memory limits) or use a hosted sandbox. Otherwise set `ENABLE_CODE_TOOL=false`.
- The rate limiter is in-process. With several workers, use Redis.
- ChromaDB `PersistentClient` is for a single node. Use a Chroma server or pgvector when you scale out.
