"""Request-boundary helpers shared by the Python API."""

from __future__ import annotations

import hmac
from urllib.parse import urlparse

from fastapi import Request

from .config import Settings, clean_origin, get_settings, production_config_errors


def constant_time_equals(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def is_same_origin(request: Request, settings: Settings | None = None) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True
    config = settings or get_settings()
    parsed = urlparse(origin)
    if clean_origin(origin) in config.allowed_origins():
        return True
    host = request.headers.get("host", "")
    return bool(host and parsed.netloc == host)


def safe_redirect(path: str | None, default: str = "/app") -> str:
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return default
    return path[:300]


def check_production_config(settings: Settings | None = None) -> list[str]:
    config = settings or get_settings()
    if not config.is_production:
        return []
    return production_config_errors(config)
