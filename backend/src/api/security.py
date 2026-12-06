"""API-key auth, per-user memory namespaces and a simple rate limiter."""
import hashlib
import logging
import threading
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, status

from src.config.settings import get_settings

logger = logging.getLogger(__name__)


def user_id_for_key(api_key: str) -> str:
    """Stable, non-reversible namespace id so raw keys never end up in the DB."""
    return "u_" + hashlib.sha256(api_key.encode()).hexdigest()[:16]


class RateLimiter:
    """Sliding-window limiter, in-process. Use Redis for multi-worker deployments."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_sec: float = 60.0) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > window_sec:
                hits.popleft()
            if len(hits) >= limit:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded, try again later.")
            hits.append(now)


rate_limiter = RateLimiter()


def get_user_id(x_api_key: str | None = Header(default=None)) -> str:
    """FastAPI dependency: authenticate and return the caller's memory namespace."""
    keys = get_settings().api_keys
    if not keys:
        return "default"  # dev mode: no keys configured -> single shared local user
    if not x_api_key or x_api_key not in keys:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or invalid X-API-Key header.")
    return user_id_for_key(x_api_key)
