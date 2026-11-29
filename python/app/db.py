"""Supabase REST adapter with a local JSON fallback (port of src/lib/db.ts)."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .config import get_settings
from .logging_utils import log

WriteLock = asyncio.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def empty_db() -> dict[str, list[dict[str, Any]]]:
    return {"users": [], "sessions": [], "waitlist": [], "plans": []}


def db_path() -> Path:
    settings = get_settings()
    directory = settings.data_dir if settings.data_dir.is_absolute() else Path.cwd() / settings.data_dir
    return directory / "db.json"


def storage_mode() -> str:
    return "supabase" if get_settings().database_enabled else "local"


def enc(value: str) -> str:
    return quote(str(value), safe="")


async def sb_query(path: str, method: str = "GET", body: Any = None) -> Any:
    settings = get_settings()
    key = settings.supabase_service_key
    url = f"{settings.supabase_url.rstrip('/')}/rest/v1/{path}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.request(method, url, headers=headers, json=body)
    if not response.is_success:
        raise RuntimeError(f"Supabase {method} {path} failed: {response.text[:300]}")
    if not response.content:
        return []
    return response.json()


def _read_local_sync() -> dict[str, list[dict[str, Any]]]:
    try:
        parsed = json.loads(db_path().read_text(encoding="utf-8"))
        return {
            "users": parsed.get("users") or [],
            "sessions": parsed.get("sessions") or [],
            "waitlist": parsed.get("waitlist") or [],
            "plans": parsed.get("plans") or [],
        }
    except Exception:
        log("error", "Could not read local database; starting with empty data.")
        return empty_db()


def _write_local_sync(database: dict[str, list[dict[str, Any]]]) -> None:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(database, indent=2, ensure_ascii=False), encoding="utf-8")


async def local_read() -> dict[str, list[dict[str, Any]]]:
    return await asyncio.to_thread(_read_local_sync)


async def local_write(database: dict[str, list[dict[str, Any]]]) -> None:
    await asyncio.to_thread(_write_local_sync, database)


async def read_all() -> dict[str, list[dict[str, Any]]]:
    if not get_settings().database_enabled:
        return await local_read()
    users, sessions, waitlist, plans = await asyncio.gather(
        sb_query("users?select=*&order=createdAt.desc"),
        sb_query("sessions?select=*"),
        sb_query("waitlist?select=*&order=createdAt.desc"),
        sb_query("plans?select=*&order=createdAt.desc&limit=50"),
    )
    return {"users": users, "sessions": sessions, "waitlist": waitlist, "plans": plans}


async def probe() -> dict[str, Any]:
    if get_settings().database_enabled:
        await sb_query("users?select=id&limit=1")
        return {"ok": True, "mode": "supabase"}
    return {"ok": not get_settings().is_production, "mode": "local-json"}


async def create_user(name: str, email: str, password_hash: str, salt: str) -> dict[str, Any]:
    user = {
        "id": str(uuid.uuid4()),
        "name": name,
        "email": email.lower(),
        "passwordHash": password_hash,
        "salt": salt,
        "createdAt": now_iso(),
    }
    if get_settings().database_enabled:
        rows = await sb_query("users?select=*", "POST", user)
        return rows[0] if rows else user
    async with WriteLock:
        database = await local_read()
        database["users"].append(user)
        await local_write(database)
    return user


async def find_user_by_email(email: str) -> dict[str, Any] | None:
    normalised = email.lower()
    if get_settings().database_enabled:
        rows = await sb_query(f"users?select=*&email=eq.{enc(normalised)}&limit=1")
        return rows[0] if rows else None
    database = await local_read()
    return next((user for user in database["users"] if user["email"] == normalised), None)


async def find_user_by_id(user_id: str) -> dict[str, Any] | None:
    if get_settings().database_enabled:
        rows = await sb_query(f"users?select=*&id=eq.{enc(user_id)}&limit=1")
        return rows[0] if rows else None
    database = await local_read()
    return next((user for user in database["users"] if user["id"] == user_id), None)


async def create_session(user_id: str, token: str, expires_at: str) -> None:
    if get_settings().database_enabled:
        await sb_query(f"sessions?expiresAt=lt.{enc(now_iso())}", "DELETE")
        await sb_query(f"sessions?userId=eq.{enc(user_id)}", "DELETE")
        await sb_query("sessions?select=*", "POST", {"token": token, "userId": user_id, "expiresAt": expires_at})
        return
    async with WriteLock:
        database = await local_read()
        now = datetime.now(timezone.utc)
        database["sessions"] = [
            session
            for session in database["sessions"]
            if session["userId"] != user_id and datetime.fromisoformat(session["expiresAt"].replace("Z", "+00:00")) >= now
        ]
        database["sessions"].append({"token": token, "userId": user_id, "expiresAt": expires_at})
        await local_write(database)


async def find_session(token: str) -> dict[str, Any] | None:
    if get_settings().database_enabled:
        rows = await sb_query(f"sessions?select=*&token=eq.{enc(token)}&limit=1")
        return rows[0] if rows else None
    database = await local_read()
    return next((session for session in database["sessions"] if session["token"] == token), None)


async def delete_session(token: str) -> None:
    if get_settings().database_enabled:
        await sb_query(f"sessions?token=eq.{enc(token)}", "DELETE")
        return
    async with WriteLock:
        database = await local_read()
        database["sessions"] = [session for session in database["sessions"] if session["token"] != token]
        await local_write(database)


async def count_sessions(user_id: str) -> int:
    if get_settings().database_enabled:
        rows = await sb_query(f"sessions?select=token&userId=eq.{enc(user_id)}")
        return len(rows)
    database = await local_read()
    now = datetime.now(timezone.utc)
    return sum(
        1
        for session in database["sessions"]
        if session["userId"] == user_id and datetime.fromisoformat(session["expiresAt"].replace("Z", "+00:00")) >= now
    )


async def add_to_waitlist(email: str, source: str) -> dict[str, Any]:
    normalised = email.lower()
    if get_settings().database_enabled:
        existing = await sb_query(f"waitlist?select=*&email=eq.{enc(normalised)}&limit=1")
        if existing:
            return {"added": False, "entry": existing[0]}
        entry = {"id": str(uuid.uuid4()), "email": normalised, "source": source, "createdAt": now_iso()}
        rows = await sb_query("waitlist?select=*", "POST", entry)
        return {"added": True, "entry": rows[0] if rows else entry}
    async with WriteLock:
        database = await local_read()
        existing = next((entry for entry in database["waitlist"] if entry["email"] == normalised), None)
        if existing:
            return {"added": False, "entry": existing}
        entry = {"id": str(uuid.uuid4()), "email": normalised, "source": source, "createdAt": now_iso()}
        database["waitlist"].append(entry)
        await local_write(database)
        return {"added": True, "entry": entry}


async def find_waitlist_entry(email: str) -> dict[str, Any] | None:
    normalised = email.lower()
    if get_settings().database_enabled:
        rows = await sb_query(f"waitlist?select=*&email=eq.{enc(normalised)}&limit=1")
        return rows[0] if rows else None
    database = await local_read()
    return next((entry for entry in database["waitlist"] if entry["email"] == normalised), None)


async def list_waitlist() -> list[dict[str, Any]]:
    if get_settings().database_enabled:
        return await sb_query("waitlist?select=*&order=createdAt.desc")
    database = await local_read()
    return sorted(database["waitlist"], key=lambda entry: entry.get("createdAt", ""), reverse=True)


async def _trim_plans(user_id: str) -> None:
    rows = await sb_query(
        f"plans?select=id&userId=eq.{enc(user_id)}&order=createdAt.desc"
    )
    stale = [f'"{row["id"]}"' for row in rows[50:]]
    if stale:
        await sb_query(f'plans?id=in.{enc("(" + ",".join(stale) + ")")}', "DELETE")


async def save_plan(
    user_id: str, plan: dict[str, Any], ingredients: list[dict[str, Any]], household: dict[str, Any]
) -> dict[str, Any]:
    saved = {
        "id": str(uuid.uuid4()),
        "userId": user_id,
        "plan": plan,
        "ingredients": ingredients,
        "household": household,
        "createdAt": now_iso(),
    }
    if get_settings().database_enabled:
        rows = await sb_query("plans?select=*", "POST", saved)
        await _trim_plans(user_id)
        return rows[0] if rows else saved
    async with WriteLock:
        database = await local_read()
        own = [saved, *[item for item in database["plans"] if item["userId"] == user_id]][:50]
        others = [item for item in database["plans"] if item["userId"] != user_id]
        database["plans"] = [*own, *others]
        await local_write(database)
    return saved


async def list_plans(user_id: str) -> list[dict[str, Any]]:
    if get_settings().database_enabled:
        return await sb_query(
            f"plans?select=*&userId=eq.{enc(user_id)}&order=createdAt.desc&limit=50"
        )
    database = await local_read()
    return sorted(
        (item for item in database["plans"] if item["userId"] == user_id),
        key=lambda item: item.get("createdAt", ""),
        reverse=True,
    )


async def find_plan(user_id: str, plan_id: str) -> dict[str, Any] | None:
    if get_settings().database_enabled:
        rows = await sb_query(
            f"plans?select=*&id=eq.{enc(plan_id)}&userId=eq.{enc(user_id)}&limit=1"
        )
        return rows[0] if rows else None
    database = await local_read()
    return next(
        (item for item in database["plans"] if item["id"] == plan_id and item["userId"] == user_id), None
    )


async def delete_plan(user_id: str, plan_id: str) -> None:
    if get_settings().database_enabled:
        await sb_query(f"plans?id=eq.{enc(plan_id)}&userId=eq.{enc(user_id)}", "DELETE")
        return
    async with WriteLock:
        database = await local_read()
        database["plans"] = [
            item for item in database["plans"] if not (item["id"] == plan_id and item["userId"] == user_id)
        ]
        await local_write(database)


async def delete_account(user_id: str, email: str) -> None:
    normalised = email.lower()
    if get_settings().database_enabled:
        await asyncio.gather(
            sb_query(f"plans?userId=eq.{enc(user_id)}", "DELETE"),
            sb_query(f"sessions?userId=eq.{enc(user_id)}", "DELETE"),
            sb_query(f"waitlist?email=eq.{enc(normalised)}", "DELETE"),
        )
        await sb_query(f"users?id=eq.{enc(user_id)}", "DELETE")
        return
    async with WriteLock:
        database = await local_read()
        database["users"] = [user for user in database["users"] if user["id"] != user_id]
        database["sessions"] = [session for session in database["sessions"] if session["userId"] != user_id]
        database["plans"] = [plan for plan in database["plans"] if plan["userId"] != user_id]
        database["waitlist"] = [entry for entry in database["waitlist"] if entry["email"] != normalised]
        await local_write(database)


def session_expiry(days: int = 30) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat().replace("+00:00", "Z")
