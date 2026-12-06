import pytest

from src.config.settings import get_llm, get_settings


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Every test gets its own memory folder and fresh settings; no real LLM key needed."""
    monkeypatch.setenv("MEMORY_DIR", str(tmp_path / "mem"))
    monkeypatch.setenv("API_KEYS", "")
    monkeypatch.setenv("LLM_RETRY_BASE_DELAY", "0")
    get_settings.cache_clear()
    get_llm.cache_clear()
    yield
    get_settings.cache_clear()
    get_llm.cache_clear()
