"""EVOLVE AI HTTP API.

Run:  uvicorn src.api.app:app --reload   (from the backend folder)
"""
import dataclasses
import json
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from src.agent.graph import build_learn_graph, build_solve_graph
from src.agent.nodes import AgentServices
from src.agent.state import AgentState
from src.analyst.dashboard import DashboardAgent, is_data_rule
from src.api.schemas import DashboardRequest, MemoryQueryResponse, TaskRequest, TaskResponse
from src.api.security import get_user_id, rate_limiter
from src.config.llm_calls import is_transient
from src.config.settings import get_llm, get_settings
from src.tools.registry import analyst_tools, general_tools

settings = get_settings()
logging.basicConfig(level=settings.LOG_LEVEL.upper(),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("evolve-ai.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    services = AgentServices.create()
    app.state.services = services
    # One graph pair per mode; both share the same memory. Each request picks its mode.
    modes = {"general": general_tools(), "analyst": analyst_tools()}
    app.state.graphs = {}
    for mode, tools in modes.items():
        if tools is None:
            continue
        mode_services = dataclasses.replace(services, tools=tools, llm=None)
        app.state.graphs[mode] = (build_solve_graph(mode_services), build_learn_graph(mode_services))
    app.state.default_mode = "analyst" if settings.ANALYST_MODE and "analyst" in app.state.graphs else "general"
    app.state.db = None
    if settings.ANALYST_DB_PATH.exists():
        from src.tools.sql_db import ReadOnlyDatabase

        app.state.db = ReadOnlyDatabase(settings.ANALYST_DB_PATH, timeout_sec=settings.SQL_TIMEOUT_SEC,
                                        max_rows=settings.SQL_MAX_ROWS)
    else:
        logger.warning("No analyst database at %s: dashboards are off (python data/make_demo_db.py)",
                       settings.ANALYST_DB_PATH)
    if not settings.api_keys:
        logger.warning("API_KEYS is empty: auth is OFF. Do not expose this server publicly.")
    yield


app = FastAPI(title="EVOLVE AI API", description="Self-improving AI agent", version="0.7.0",
              lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


def _graphs(mode: str | None):
    """(solve, learn) graphs for the requested mode, or the server default."""
    mode = mode or app.state.default_mode
    if mode not in app.state.graphs:
        raise HTTPException(503, "Analyst mode needs a database. Run: python data/make_demo_db.py")
    return app.state.graphs[mode]


def _run_learning(learn_graph, state: dict) -> dict:
    try:
        return learn_graph.invoke(state)
    except Exception:  # noqa: BLE001 - background task must never crash the worker
        logger.exception("Background learning failed for task %r", state.get("task", "")[:80])
        return {}


def _initial_state(req: TaskRequest, user_id: str) -> AgentState:
    return AgentState(task=req.task, user_id=user_id, use_memory=req.use_memory, learn=req.learn,
                      acceptance_checks=req.acceptance_checks)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "EVOLVE AI Backend"}


@app.post("/run", response_model=TaskResponse)
def run_task(req: TaskRequest, background: BackgroundTasks, user_id: str = Depends(get_user_id)):
    """Solve the task (with retries), return the answer, then learn from it in the background."""
    rate_limiter.check(user_id, settings.RATE_LIMIT_PER_MINUTE)
    request_id = uuid.uuid4().hex[:12]
    solve, learn = _graphs(req.mode)
    try:
        result = solve.invoke(_initial_state(req, user_id))
    except Exception as exc:
        logger.exception("[%s] agent run failed", request_id)
        if is_transient(exc):
            raise HTTPException(503, f"AI provider is busy, please retry shortly. Reference id: {request_id}")
        raise HTTPException(500, f"Agent execution failed. Reference id: {request_id}")

    if req.learn:
        background.add_task(_run_learning, learn, result)

    return TaskResponse(
        request_id=request_id,
        task=result["task"],
        plan=result.get("plan", []),
        final_output=result.get("final_output") or "",
        attempts=result.get("attempt", 0),
        execution_time_sec=round(result.get("execution_time_sec", 0.0), 2),
        tool_calls=result.get("tool_log", []),
        evaluation=result.get("evaluation"),
        learning_scheduled=req.learn,
    )


@app.post("/run/stream")
def run_task_stream(req: TaskRequest, user_id: str = Depends(get_user_id)):
    """Server-Sent Events: a 'step' event after each graph step (memory, plan, tool calls,
    evaluation), 'done' with the answer, then 'learned' once the agent has learned from it."""
    rate_limiter.check(user_id, settings.RATE_LIMIT_PER_MINUTE)
    request_id = uuid.uuid4().hex[:12]
    solve, learn = _graphs(req.mode)

    def events():
        state: dict = {}
        try:
            for mode, chunk in solve.stream(_initial_state(req, user_id), stream_mode=["updates", "values"]):
                if mode == "values":
                    state = chunk
                    continue
                for node, update in chunk.items():
                    step = _describe_step(node, update or {})
                    if step:
                        yield _sse("step", step)
            ev = state.get("evaluation")
            yield _sse("done", {"request_id": request_id, "final_output": state.get("final_output"),
                                "evaluation": ev.model_dump() if ev else None,
                                "attempts": state.get("attempt", 0), "plan": state.get("plan", [])})
            if req.learn and state:
                learned = _run_learning(learn, state)
                outcome = learned.get("learning")
                yield _sse("learned", {
                    "rules": [{"type": k.target_memory, "text": k.content} for k in outcome.promoted_items]
                    if outcome else [],
                    "reflected": bool(learned.get("reflection")),
                })
        except Exception as exc:
            logger.exception("[%s] streamed run failed", request_id)
            detail = ("The AI provider is busy or unreachable, please try again in a minute."
                      if is_transient(exc) else "Agent execution failed.")
            yield _sse("error", {"request_id": request_id, "detail": detail})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _split_tool_call(entry: str) -> dict:
    """'name({json args}) -> result' into parts. Code in the args may itself contain ') -> '
    (type hints), so split at the end of the JSON arguments."""
    name = entry.split("(", 1)[0]
    cut = entry.find("}) -> ")
    result = entry[cut + 6:] if cut != -1 else entry.rsplit(" -> ", 1)[-1]
    return {"name": name, "result": result[:240]}


def _describe_step(node: str, update: dict) -> dict | None:
    """A small, UI-friendly summary of what one graph step did."""
    if node == "retrieve_memory":
        lines = [l[2:] for l in (update.get("memory_context") or "").splitlines() if l.startswith("- ")]
        return {"node": node, "memories": len(update.get("memory_ids") or []), "items": [l[:160] for l in lines[:5]]}
    if node == "planner":
        return {"node": node, "attempt": update.get("attempt", 1), "plan": update.get("plan", [])}
    if node == "executor":
        return {"node": node, "tool_calls": [_split_tool_call(t) for t in update.get("tool_log") or []],
                "seconds": round(update.get("execution_time_sec") or 0, 1)}
    if node == "evaluate":
        ev = update.get("evaluation")
        if not ev:
            return None
        return {"node": node, "passed": ev.passed, "score": ev.overall_score, "feedback": ev.feedback[:400],
                "errors": ev.verification.errors[:3] if ev.verification else []}
    return None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@app.get("/memories", response_model=MemoryQueryResponse)
def search_memories(
    query: str = Query(..., min_length=2),
    top_k: int = Query(3, ge=1, le=10),
    user_id: str = Depends(get_user_id),
):
    """Search the caller's own memories (other users' memories are never returned)."""
    services: AgentServices = app.state.services
    ctx = services.memory.retrieve_context(query=query, top_k=top_k, user_id=user_id)
    return MemoryQueryResponse(query=query, context=ctx.text or "No relevant memories.",
                               memory_count=services.memory.store.count(user_id))


# ------------------------------------------------------------------ analyst dashboards
@app.get("/analyst/info")
def analyst_info(mode: str = Query("analyst", pattern="^(analyst|general)$"),
                 user_id: str = Depends(get_user_id)):
    """What the analyst can see (tables) and what the agent has learned: database rules in
    analyst mode, every other lesson in general mode."""
    db = app.state.db
    services: AgentServices = app.state.services
    data = services.memory.store.collection.get(
        where={"$and": [{"user_id": user_id}, {"memory_type": {"$in": ["semantic", "procedural"]}}]},
        include=["documents", "metadatas"])
    tables = [n for n, _, _ in db.tables()] if db else []
    rules = [{"type": m["memory_type"], "text": d, "uses": m.get("uses", 0)}
             for d, m in zip(data["documents"], data["metadatas"])
             if is_data_rule(d, tables) == (mode == "analyst")]
    return {
        "available": db is not None,
        "database": settings.ANALYST_DB_PATH.name,
        "tables": [{"name": n, "rows": c} for n, c, _ in db.tables()] if db else [],
        "rules": rules,
        "memory_count": services.memory.store.count(user_id),
    }


@app.post("/analyst/dashboard/stream")
def dashboard_stream(req: DashboardRequest, user_id: str = Depends(get_user_id)):
    """Build a dashboard live. Server-Sent Events; see src/analyst/dashboard.py for event types."""
    if app.state.db is None:
        raise HTTPException(503, "No analyst database. Run: python data/make_demo_db.py")
    rate_limiter.check(user_id, settings.RATE_LIMIT_PER_MINUTE)
    request_id = uuid.uuid4().hex[:12]
    services: AgentServices = app.state.services
    agent = DashboardAgent(get_llm(thinking_budget=settings.DASHBOARD_THINKING_BUDGET),
                           app.state.db, services.memory)

    def events():
        try:
            for ev in agent.run(req.question, user_id=user_id, use_memory=req.use_memory):
                yield _sse(ev["type"], ev)
        except Exception as exc:
            logger.exception("[%s] dashboard failed", request_id)
            msg = ("The AI provider is busy or unreachable, please try again in a minute."
                   if is_transient(exc) else "The analyst hit an error while building the dashboard.")
            yield _sse("error", {"type": "error", "message": msg, "request_id": request_id})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
