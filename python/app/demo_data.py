"""Demo inventory used when no vision provider is available."""

from __future__ import annotations

from typing import Any

SAMPLE_INGREDIENTS: list[dict[str, Any]] = [
    {"name": "Eggs", "quantity": 12, "unit": "pcs", "confidence": 0.98, "category": "protein"},
    {"name": "Spinach", "quantity": 250, "unit": "g", "confidence": 0.96, "category": "vegetable"},
    {"name": "Chicken breast", "quantity": 600, "unit": "g", "confidence": 0.94, "category": "protein"},
    {"name": "Greek yogurt", "quantity": 500, "unit": "g", "confidence": 0.92, "category": "dairy"},
    {"name": "Cherry tomatoes", "quantity": 300, "unit": "g", "confidence": 0.89, "category": "vegetable"},
    {"name": "Brown rice", "quantity": 400, "unit": "g", "confidence": 0.87, "category": "grain"},
    {"name": "Lemons", "quantity": 4, "unit": "pcs", "confidence": 0.85, "category": "fruit"},
    {"name": "Flatbreads", "quantity": 6, "unit": "pcs", "confidence": 0.83, "category": "grain"},
    {"name": "Olive oil", "quantity": 12, "unit": "tbsp", "confidence": 0.8, "category": "pantry"},
    {"name": "Mixed herbs", "quantity": 6, "unit": "tbsp", "confidence": 0.78, "category": "pantry"},
]

SAMPLE_PHOTO = "/images/recognised-ingredients.svg"
