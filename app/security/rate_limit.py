import logging
import threading
import time

from fastapi import Request

from app.config import Settings
from app.errors import AppError

logger = logging.getLogger(__name__)


class InMemoryWindowLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, tuple[int, float]] = {}

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        with self._lock:
            count, reset_at = self._hits.get(key, (0, now + window_seconds))
            if now > reset_at:
                count, reset_at = 0, now + window_seconds
            count += 1
            self._hits[key] = (count, reset_at)
            return count <= limit


_memory_limiter = InMemoryWindowLimiter()


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()[:80]
    if request.client:
        return request.client.host
    return "unknown"


def enforce_rate_limit(request: Request, scope: str, limit: int, settings: Settings) -> None:
    if limit <= 0:
        return
    window_seconds = 60
    identity = _client_ip(request)
    bucket = int(time.time() // window_seconds)
    key = f"rate:{scope}:{identity}:{bucket}"
    allowed = _memory_limiter.allow(key, limit, window_seconds)
    if not allowed:
        raise AppError(429, "rate_limited", "Too many requests; try again later")
