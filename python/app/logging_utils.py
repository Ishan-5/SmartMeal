"""Tiny structured JSON logger so logs stay parseable on any host."""

from __future__ import annotations

import json
import sys
import uuid
from typing import Any

from fastapi import Request

from .config import get_settings

_LEVELS = {"debug": 10, "info": 20, "warn": 30, "error": 40}


def request_id(request: Request) -> str:
    return request.headers.get("x-request-id") or uuid.uuid4().hex


def log(level: str, message: str, **fields: Any) -> None:
    threshold = _LEVELS.get(get_settings().log_level, 20)
    if _LEVELS.get(level, 20) < threshold:
        return
    record = {"level": level, "message": message, **fields}
    sys.stdout.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()
