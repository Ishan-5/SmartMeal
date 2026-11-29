"""Parse pasted shopping lists into editable inventory items."""

from __future__ import annotations

import re
from typing import Any

UNIT_ALIASES = {"kg": "kg", "g": "g", "ml": "ml", "l": "l", "tbsp": "tbsp", "tsp": "tsp", "pcs": "pcs"}
ENTRY_PATTERN = re.compile(r"^(\d+(?:\.\d+)?)\s*(kg|g|ml|l|tbsp|tsp|pcs)?\s*(.*)$", re.IGNORECASE)
MAX_ENTRIES = 40


def parse_ingredient_list(value: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for entry in re.split(r"[\n,;]+", value or ""):
        entry = entry.strip()
        if not entry:
            continue
        if len(items) >= MAX_ENTRIES:
            break

        match = ENTRY_PATTERN.match(entry)
        name = (match.group(3) if match else entry).strip()
        if not name:
            continue

        unit = (match.group(2).lower() if match and match.group(2) else "pcs")
        items.append(
            {
                "name": name[:80],
                "quantity": float(match.group(1)) if match else 1.0,
                "unit": UNIT_ALIASES.get(unit, "pcs"),
                "confidence": 1.0,
            }
        )
    return items
