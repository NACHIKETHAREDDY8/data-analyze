"""Rate limiting for the expensive endpoints.

`/ask` is not a cheap read: one question can cost up to MAX_ATTEMPTS Claude
calls plus that many code executions against the live database. Left open, a
held-down Run button (or a shared classroom deployment) burns real API spend and
keeps the Mongo connection busy, so the endpoint gets a hard ceiling.

The implementation is a sliding-window counter kept in memory: a deque of hit
timestamps per client, trimmed to the window on each check. That is exact (no
burst leaking across a fixed-window boundary) and needs no extra dependency.
Being in-memory, the limit is per process — fine for one uvicorn worker, which
is how this project runs. Multiple workers would each get their own window and
would need a shared store like Redis instead.
"""

import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from backend import config


class SlidingWindowLimiter:
    """Allows `limit` hits per `window` seconds, per key.

    Thread-safe: FastAPI runs sync endpoints in a threadpool, so several
    requests can call `check` at the same time.
    """

    def __init__(self, limit: int, window: float):
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> tuple[bool, float]:
        """Records a hit for `key`.

        Returns (allowed, retry_after_seconds). `retry_after` is 0 when allowed,
        otherwise how long until the oldest hit falls out of the window.
        """
        if self.limit <= 0:
            return True, 0.0

        now = time.monotonic()
        cutoff = now - self.window

        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= self.limit:
                retry_after = hits[0] + self.window - now
                return False, max(retry_after, 0.0)

            hits.append(now)

            # Keys that have gone quiet would otherwise accumulate forever.
            if len(self._hits) > 1024:
                self._evict_idle(cutoff)

            return True, 0.0

    def _evict_idle(self, cutoff: float) -> None:
        """Drops keys whose every hit has aged out. Caller holds the lock."""
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] <= cutoff]:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_key(request: Request) -> str:
    """Identifies the caller by IP.

    Behind a proxy the socket address is the proxy's, so the first hop in
    X-Forwarded-For wins — only trust that header when the app really is behind
    a proxy you control (RATE_LIMIT_TRUST_FORWARDED), because a client can set
    it freely and give itself a fresh bucket per request.
    """
    if config.RATE_LIMIT_TRUST_FORWARDED:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()

    return request.client.host if request.client else "unknown"


# Per-caller ceiling, and a global one so a handful of distinct IPs can't add up
# to an unbounded Anthropic bill between them.
_per_client = SlidingWindowLimiter(config.RATE_LIMIT_ASK_PER_MINUTE, 60.0)
_global = SlidingWindowLimiter(config.RATE_LIMIT_ASK_GLOBAL_PER_MINUTE, 60.0)


def ask_rate_limit(request: Request) -> None:
    """FastAPI dependency: 429s the request when either ceiling is hit."""
    for limiter, key, scope in (
        (_per_client, client_key(request), "client"),
        (_global, "__global__", "global"),
    ):
        allowed, retry_after = limiter.check(key)
        if not allowed:
            seconds = max(1, int(retry_after + 0.999))
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Rate limit reached ({limiter.limit} questions per minute, "
                    f"{scope}). Try again in {seconds}s."
                ),
                headers={"Retry-After": str(seconds)},
            )


def reset() -> None:
    """Clears both windows. For tests."""
    _per_client.reset()
    _global.reset()
