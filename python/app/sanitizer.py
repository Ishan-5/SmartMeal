"""Validation for untrusted AI responses (Python port of ai-output.ts)."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from .planner import DAYS, meal_allowed, youtube_search_url

ALLOWED_UNITS = {"g", "pcs", "tbsp", "ml"}


def clean_text(value: Any, fallback: str, max_length: int) -> str:
    text = " ".join(str(value or "").split()).strip()
    return text[:max_length] or fallback


def clamp(value: Any, minimum: float, maximum: float, fallback: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return min(maximum, max(minimum, number))


def sanitise_ingredients(value: Any, limit: int = 20) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    items: list[dict[str, Any]] = []
    for entry in value:
        item = entry if isinstance(entry, dict) else {}
        name = clean_text(item.get("name"), "", 80)
        unit = clean_text(item.get("unit"), "pcs", 16).lower()
        if not name:
            continue
        items.append(
            {
                "name": name,
                "quantity": clamp(item.get("quantity"), 0.1, 100_000, 1),
                "unit": unit if unit in ALLOWED_UNITS else "pcs",
                "confidence": clamp(item.get("confidence"), 0, 1, 0.8),
            }
        )
    return items[:limit]


def sanitise_video_url(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme != "https":
        return None

    host = parsed.hostname or ""
    video_id = ""
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"} and parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    else:
        return None

    return value.strip() if re.fullmatch(r"[\w-]{6,}", video_id) else None


def clean_list(value: Any, limit: int, max_length: int, fallback: list[str]) -> list[str]:
    if not isinstance(value, list):
        return fallback
    items = [clean_text(entry, "", max_length) for entry in value]
    items = [item for item in items if item][:limit]
    return items or fallback


def sanitise_meals(value: Any, household: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    meals: list[dict[str, Any]] = []
    max_days = max(1, min(7, int(household.get("days", 7))))

    for index, entry in enumerate(value[:max_days]):
        item = entry if isinstance(entry, dict) else {}
        ingredients = sanitise_ingredients(item.get("ingredients"), 8)
        if not ingredients:
            continue

        name = clean_text(item.get("name"), f"Protein bowl {index + 1}", 80)
        protein = clamp(item.get("protein"), 1, 100, 30)
        minutes = clamp(item.get("minutes"), 1, 180, 20)
        emoji = "".join(list(clean_text(item.get("emoji"), "🍽️", 8))[:2]) or "🍽️"
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

        meal = {
            "day": clean_text(item.get("day"), DAYS[index % len(DAYS)], 12),
            "recipe": {
                "id": f"ai-meal-{index}-{slug}",
                "name": name,
                "protein": protein,
                "minutes": minutes,
                "emoji": emoji,
                "tags": clean_list(item.get("tags"), 4, 30, ["AI planned"]),
                "videoUrl": sanitise_video_url(item.get("videoUrl")) or youtube_search_url(name),
                "ingredients": [
                    {key: ingredient[key] for key in ("name", "quantity", "unit")}
                    for ingredient in ingredients
                ],
                "steps": clean_list(item.get("steps"), 6, 180, ["Cook with what you have."]),
            },
            "servings": household.get("people", 2),
            "protein": protein,
        }
        if not meal_allowed(meal, household):
            continue
        meals.append(meal)

    return meals
