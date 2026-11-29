"""Small shared helpers used by the Python API."""

from __future__ import annotations

import re
from urllib.parse import quote_plus

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
UUID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


def is_valid_email(value: str) -> bool:
    return bool(EMAIL_PATTERN.match(value.strip()))


def is_valid_uuid(value: str) -> bool:
    return bool(UUID_PATTERN.match(value))


def initialise_name(name: str) -> str:
    return "".join(part[:1].upper() for part in name.strip().split() if part)[:2]


def youtube_search_url(recipe_name: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(f'{recipe_name} recipe')}"


def clamp_int(value: object, minimum: int, maximum: int, fallback: int) -> int:
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return fallback
    return min(maximum, max(minimum, number))


def one_of(value: object, allowed: tuple[str, ...], fallback: str) -> str:
    return value if isinstance(value, str) and value in allowed else fallback
