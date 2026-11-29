"""Small in-memory rate limiter, mirroring src/lib/rate-limit.ts."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

_lock = threading.Lock()
_hits: dict[str, list[float]] = {}


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    retry_after_seconds: int


def request_key(ip_headers: dict[str, str] | None = None) -> str:
    headers = ip_headers or {}
    forwarded = headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:120]
    return (headers.get("x-real-ip") or headers.get("x-client-ip") or "anonymous")[:120]


def consume(key: str, limit: int, window_ms: int) -> RateLimitResult:
    now = time.time()
    window = window_ms / 1000
    with _lock:
        hits = [stamp for stamp in _hits.get(key, []) if now - stamp < window]
        if len(hits) >= limit:
            _hits[key] = hits
            retry = max(1, int(window - (now - hits[0])) + 1)
            return RateLimitResult(False, retry)
        hits.append(now)
        _hits[key] = hits
        if len(_hits) > 20_000:
            for stale in [name for name, stamps in _hits.items() if not stamps or now - stamps[-1] > window]:
                _hits.pop(stale, None)
        return RateLimitResult(True, 0)


def reset() -> None:
    """Only useful in tests."""
    with _lock:
        _hits.clear()
