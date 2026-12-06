"""Small in-process rate limiter (sliding window).

Direct Act runs as a single local process, so an in-memory limiter is enough to
stop password guessing and runaway clients. Limits are per key (IP, account,
user) and deterministic; the clock is injectable for tests.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
        self._clock = clock

    def hit(self, key: str, limit: int, window_s: float) -> float:
        """Record one event. Returns 0 when allowed, else seconds until retry."""
        now = self._clock()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] >= window_s:
                q.popleft()
            if len(q) >= limit:
                return max(0.1, window_s - (now - q[0]))
            q.append(now)
            if len(self._hits) > 50_000:          # bound memory under abuse
                for k in list(self._hits)[:10_000]:
                    if not self._hits[k]:
                        del self._hits[k]
            return 0.0

    def count(self, key: str, window_s: float) -> int:
        now = self._clock()
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return 0
            while q and now - q[0] >= window_s:
                q.popleft()
            return len(q)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # No proxy headers are trusted: Direct Act is served directly (localhost).
    return request.client.host if request.client else "unknown"


def enforce(key: str, limit: int, window_s: float, message: str = "Too many requests. Please wait and try again.") -> None:
    retry = limiter.hit(key, limit, window_s)
    if retry:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=message,
                            headers={"Retry-After": str(int(retry) + 1)})
