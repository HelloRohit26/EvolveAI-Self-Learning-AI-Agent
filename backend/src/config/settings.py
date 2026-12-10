"""Single source of configuration for EVOLVE AI.

Every value can be overridden from the environment or `backend/.env`.
Nothing here talks to the network at import time, so importing a module
never crashes just because an API key is missing.
"""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM ---
    GOOGLE_API_KEY: str = ""
    MODEL: str = "gemini-4-hydrogen"  # fast and cheap for agentic work; carbon is ~3x the price
    # A different judge model reduces self-preference bias. Defaults to MODEL.
    JUDGE_MODEL: str = ""
    LLM_TIMEOUT_SEC: float = 120.0
    # Retries for temporary provider errors (503 overloaded, 429, timeouts)
    LLM_MAX_ATTEMPTS: int = Field(5, ge=1, le=10)
    LLM_RETRY_BASE_DELAY: float = 3.0  # seconds; doubles each retry (3, 6, 12, 24)

    # --- Agent loop ---
    PASS_THRESHOLD: float = Field(0.7, ge=0.0, le=1.0)
    MAX_RETRIES: int = Field(2, ge=0, le=5)
    MAX_TOOL_ITERATIONS: int = Field(12, ge=1, le=30)
    # Skip reflection/learning when the first attempt already scored this high.
    SKIP_REFLECTION_ABOVE: float = Field(0.9, ge=0.0, le=1.0)

    # --- Data analyst ---
    # When ANALYST_MODE is on and the database exists, the agent gets read-only SQL tools.
    ANALYST_MODE: bool = True
    ANALYST_DB_PATH: Path = BASE_DIR / "data" / "kirana_cart.db"
    SQL_TIMEOUT_SEC: float = 10.0
    SQL_MAX_ROWS: int = 50
    # Dashboards: cap the model's thinking per step (tokens). Unlimited thinking took 2+ minutes
    # per step with no better result; 1024 keeps a full dashboard to about a minute or two.
    DASHBOARD_THINKING_BUDGET: int = 1024

    # --- Tools ---
    ENABLE_CODE_TOOL: bool = True
    CODE_TIMEOUT_SEC: float = 10.0

    # --- Memory ---
    MEMORY_DIR: Path = BASE_DIR / "chroma_db"
    MEMORY_TOP_K: int = 3
    # Chroma's default space is squared L2 on normalized embeddings (0..4).
    # 1.0 ~= cosine similarity 0.5. Anything further away is not injected.
    RETRIEVAL_MAX_DISTANCE: float = 1.0
    DEDUP_DISTANCE: float = 0.15
    # "Handbook recall": if the task names an entity (company, client, product) that at
    # least ENTITY_MIN_MEMORIES learned rules mention, include up to ENTITY_RULES_MAX of them.
    ENTITY_MIN_MEMORIES: int = 2
    ENTITY_RULES_MAX: int = 8
    # A learned memory that was used this many times and helped less than
    # PRUNE_MIN_SUCCESS_RATE of the time gets deleted.
    PRUNE_MIN_USES: int = 5
    PRUNE_MIN_SUCCESS_RATE: float = 0.3

    # --- API ---
    API_KEYS: str = ""  # comma separated; empty = no auth (local dev only)
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    RATE_LIMIT_PER_MINUTE: int = 10
    LOG_LEVEL: str = "INFO"

    @property
    def judge_model(self) -> str:
        return self.JUDGE_MODEL or self.MODEL

    @property
    def api_keys(self) -> List[str]:
        return [k.strip() for k in self.API_KEYS.split(",") if k.strip()]

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=8)
def get_llm(temperature: float | None = None, model: str | None = None,
            thinking_budget: int | None = None):
    """Create (and cache) a chat model. Fails only when actually called without a key."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    s = get_settings()
    if not s.GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY is missing. Add it to backend/.env.")
    kwargs = {
        "model": model or s.MODEL,
        "google_api_key": s.GOOGLE_API_KEY,
        "timeout": s.LLM_TIMEOUT_SEC,
        "max_retries": 2,
    }
    if temperature is not None:
        kwargs["temperature"] = temperature
    if thinking_budget is not None:
        kwargs["thinking_budget"] = thinking_budget
    return ChatGoogleGenerativeAI(**kwargs)


def get_judge_llm():
    return get_llm(temperature=0.0, model=get_settings().judge_model)
