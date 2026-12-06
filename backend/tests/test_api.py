from fastapi.testclient import TestClient

from src.api import app as api_module
from src.api.security import RateLimiter, user_id_for_key
from src.config.settings import get_settings


def test_health_and_auth(monkeypatch):
    with TestClient(api_module.app) as client:
        assert client.get("/health").json()["status"] == "ok"

        monkeypatch.setenv("API_KEYS", "secret1,secret2")
        get_settings.cache_clear()
        assert client.get("/memories", params={"query": "hello"}).status_code == 401
        r = client.get("/memories", params={"query": "hello"}, headers={"X-API-Key": "secret1"})
        assert r.status_code == 200 and r.json()["memory_count"] == 0


def test_user_ids_are_hashed_and_distinct():
    a, b = user_id_for_key("secret1"), user_id_for_key("secret2")
    assert a != b and "secret" not in a


def test_rate_limiter():
    import pytest
    from fastapi import HTTPException

    rl = RateLimiter()
    rl.check("u", limit=2)
    rl.check("u", limit=2)
    with pytest.raises(HTTPException) as e:
        rl.check("u", limit=2)
    assert e.value.status_code == 429
