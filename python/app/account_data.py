"""Build a safe, downloadable copy of an account."""

from __future__ import annotations

import re
from typing import Any

from .db import now_iso


def build_account_export(
    user: dict[str, Any],
    plans: list[dict[str, Any]],
    session_count: int,
    waitlist: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "exportedAt": now_iso(),
        "account": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "createdAt": user.get("createdAt", ""),
        },
        "plans": [
            {
                "id": saved["id"],
                "createdAt": saved.get("createdAt", ""),
                "plan": saved["plan"],
                "ingredients": saved.get("ingredients", []),
                "household": saved.get("household", {}),
            }
            for saved in plans
        ],
        "sessions": {"active": max(0, int(session_count))},
        "waitlist": (
            {"joined": True, "source": waitlist.get("source", ""), "createdAt": waitlist.get("createdAt", "")}
            if waitlist
            else {"joined": False}
        ),
    }


def account_export_filename(email: str) -> str:
    stem = re.sub(r"[^a-z0-9-_]+", "-", email.split("@")[0].lower()).strip("-")[:40] or "account"
    return f"smartmeal-data-{stem}.json"
