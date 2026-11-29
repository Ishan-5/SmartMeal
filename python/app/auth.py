"""Password hashing and cookie-backed sessions (port of src/lib/auth.ts)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import Request, Response

from . import db
from .config import get_settings

SESSION_DAYS = 30
SESSION_MAX_AGE = SESSION_DAYS * 24 * 60 * 60


def cookie_name() -> str:
    return "__Host-smartmeal_session" if get_settings().is_production else "smartmeal_session"


def create_salt() -> str:
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    # Node's scryptSync treats the hex salt as UTF-8 bytes, so existing hashes stay valid.
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16_384,
        r=8,
        p=1,
        dklen=64,
        maxmem=64 * 1024 * 1024,
    ).hex()


def verify_password(password: str, user: dict[str, Any]) -> bool:
    expected = str(user.get("passwordHash", ""))
    actual = hash_password(password, str(user.get("salt", "")))
    return hmac.compare_digest(expected, actual)


def session_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _cookie_header(token: str) -> str:
    parts = [
        f"{cookie_name()}={token}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        f"Max-Age={SESSION_MAX_AGE}",
        "Priority=High",
    ]
    if get_settings().is_production:
        parts.append("Secure")
    return "; ".join(parts)


async def start_session(user_id: str, response: Response) -> str:
    token = secrets.token_hex(32)
    expires_at = db.session_expiry(SESSION_DAYS)
    await db.create_session(user_id, session_digest(token), expires_at)
    response.headers.append("set-cookie", _cookie_header(token))
    return token


async def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(cookie_name())
    if token:
        await db.delete_session(session_digest(token))
    expired = f"{cookie_name()}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
    if get_settings().is_production:
        expired += "; Secure"
    response.headers.append("set-cookie", expired)


async def current_user(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(cookie_name())
    if not token:
        return None
    session = await db.find_session(session_digest(token))
    if not session:
        return None
    try:
        expires = datetime.fromisoformat(str(session["expiresAt"]).replace("Z", "+00:00"))
    except ValueError:
        return None
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        return None
    user = await db.find_user_by_id(str(session["userId"]))
    if not user:
        return None
    return {"id": user["id"], "name": user["name"], "email": user["email"]}
