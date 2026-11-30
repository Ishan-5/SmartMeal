"""All SmartMeal API endpoints (port of src/app/api/**/route.ts)."""

from __future__ import annotations

import base64
import json
import os
import re
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from . import ai, auth, db
from .account_data import account_export_filename, build_account_export
from .config import get_settings, inspect_environment
from .logging_utils import log, request_id
from .planner import ALLERGY_OPTIONS, DIET_OPTIONS
from .rate_limit import consume, request_key
from .sanitizer import sanitise_ingredients
from .security import constant_time_equals, is_same_origin, safe_redirect
from .utils import clamp_int, is_valid_email, is_valid_uuid, one_of

router = APIRouter()
STARTED_AT = time.time()

DATA_URL_PATTERN = re.compile(r"^data:([^;,]+);base64,([A-Za-z0-9+/=\s]+)$")
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
UUID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


def fail(status: int, message: str, headers: dict[str, str] | None = None) -> HTTPException:
    return HTTPException(status_code=status, detail=message, headers=headers)


def guard_origin(request: Request) -> None:
    if not is_same_origin(request):
        raise fail(403, "Invalid request origin.")


def limit_request(key: str, count: int, window_ms: int, message: str) -> None:
    result = consume(key, count, window_ms)
    if not result.allowed:
        raise fail(
            429,
            message,
            {"Retry-After": str(result.retry_after_seconds)},
        )


def ip_of(request: Request) -> str:
    return request_key(dict(request.headers))


async def read_json(request: Request, max_bytes: int = 100_000, message: str = "Invalid request.") -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > max_bytes:
        raise fail(413, "That request is too large.")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise fail(400, message)
    if not isinstance(data, dict):
        raise fail(400, message)
    return data


def coerce_household(value: Any) -> dict[str, Any]:
    raw = value if isinstance(value, dict) else {}
    allergies: list[str] = []
    raw_allergies = raw.get("allergies")
    if isinstance(raw_allergies, list):
        for item in raw_allergies:
            if not isinstance(item, str):
                continue
            normalised = item.strip().lower()
            if normalised in ALLERGY_OPTIONS and normalised not in allergies:
                allergies.append(normalised)
    return {
        "people": clamp_int(raw.get("people"), 1, 12, 2),
        "portions": one_of(raw.get("portions"), ("small", "regular", "large"), "regular"),
        "days": clamp_int(raw.get("days"), 1, 7, 7),
        "focus": one_of(raw.get("focus"), ("protein", "balanced", "quick"), "protein"),
        "diet": one_of(raw.get("diet"), DIET_OPTIONS, "omnivore"),
        "allergies": allergies[: len(ALLERGY_OPTIONS)],
    }


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {"id": user["id"], "name": user["name"], "email": user["email"]}


@router.post("/api/auth/signup")
async def signup(request: Request) -> JSONResponse:
    guard_origin(request)
    limit_request(
        f"signup:{ip_of(request)}",
        10,
        3_600_000,
        "Too many accounts created from this network. Please try again later.",
    )
    body = await read_json(request)
    name = str(body.get("name") or "").strip()
    email = str(body.get("email") or "").strip()
    password = str(body.get("password") or "")

    if len(name) < 2:
        raise fail(400, "Please enter your name.")
    if len(email) > 254 or not is_valid_email(email):
        raise fail(400, "Please enter a valid email address.")
    if len(password) < 8 or len(password) > 128:
        raise fail(400, "Use between 8 and 128 characters for your password.")
    if await db.find_user_by_email(email):
        raise fail(409, "An account with that email already exists.")

    try:
        salt = auth.create_salt()
        user = await db.create_user(name, email, auth.hash_password(password, salt), salt)
        response = JSONResponse({"ok": True, "user": public_user(user)})
        await auth.start_session(user["id"], response)
        log("info", "Account created", requestId=request_id(request), userId=user["id"])
        return response
    except Exception:
        raise fail(500, "Could not create your account right now. Please try again.")


@router.post("/api/auth/login")
async def login(request: Request) -> JSONResponse:
    guard_origin(request)
    limit_request(
        f"login:{ip_of(request)}", 20, 3_600_000, "Too many login attempts. Please try again later."
    )
    body = await read_json(request)
    email = str(body.get("email") or "").strip()
    password = str(body.get("password") or "")

    try:
        user = await db.find_user_by_email(email)
        if not user or not auth.verify_password(password, user):
            log("warn", "Failed login", requestId=request_id(request), email=email[:80])
            raise fail(401, "Email or password is incorrect.")
        response = JSONResponse({"ok": True, "user": public_user(user)})
        await auth.start_session(user["id"], response)
        return response
    except HTTPException:
        raise
    except Exception:
        raise fail(500, "Could not sign in right now. Please try again.")


@router.post("/api/auth/logout")
async def logout(request: Request) -> JSONResponse:
    guard_origin(request)
    response = JSONResponse({"ok": True})
    await auth.end_session(request, response)
    return response


@router.get("/api/auth/me")
async def me(request: Request) -> dict[str, Any]:
    return {"user": await auth.current_user(request)}


@router.post("/api/scan")
async def scan(request: Request) -> dict[str, Any]:
    guard_origin(request)
    if ai.is_ai_enabled():
        limit_request(
            f"scan:{ip_of(request)}", 30, 3_600_000, "Too many scans right now. Please try again in a little while."
        )

    body = await read_json(request, 9 * 1024 * 1024)
    image = body.get("image")
    match = DATA_URL_PATTERN.match(image) if isinstance(image, str) else None
    if not match:
        raise fail(400, "Use a JPG, PNG, WEBP or GIF image.")
    mime_type = match.group(1).lower()
    if mime_type not in ALLOWED_MIMES:
        raise fail(400, "Use a JPG, PNG, WEBP or GIF image.")
    try:
        decoded = base64.b64decode(match.group(2), validate=True)
    except (ValueError, base64.binascii.Error):
        raise fail(400, "Use a JPG, PNG, WEBP or GIF image.")
    if not decoded or len(decoded) > 6 * 1024 * 1024:
        raise fail(413, "That image is too large or empty. Try a smaller photo.")

    try:
        return await ai.recognise_ingredients(image, mime_type)
    except Exception:
        raise fail(500, "Could not read that photo right now. Please try again.")


@router.post("/api/plan")
async def plan(request: Request) -> dict[str, Any]:
    guard_origin(request)
    if ai.is_ai_enabled():
        limit_request(
            f"plan:{ip_of(request)}", 30, 3_600_000, "Too many plans right now. Please try again in a little while."
        )

    body = await read_json(request)
    ingredients = sanitise_ingredients(body.get("ingredients"), 30)
    if not ingredients:
        raise fail(400, "Add at least one ingredient first.")
    household = coerce_household(body.get("household"))
    try:
        return await ai.generate_plan(ingredients, household)
    except Exception:
        raise fail(500, "Could not build your plan right now. Please try again.")


@router.get("/api/plans")
async def list_saved_plans(request: Request) -> dict[str, Any]:
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to see saved plans.")
    try:
        plans = await db.list_plans(user["id"])
        return {
            "plans": [
                {"id": item["id"], "createdAt": item.get("createdAt", ""), "summary": item.get("plan", {}).get("summary", {})}
                for item in plans
            ]
        }
    except Exception:
        raise fail(500, "Could not load saved plans right now.")


def valid_plan(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    days = value.get("days")
    groceries = value.get("groceries")
    summary = value.get("summary")
    if not isinstance(days, list) or not 1 <= len(days) <= 14:
        return False
    if any(not isinstance(day, dict) or not isinstance(day.get("day"), str) or not isinstance(day.get("recipe", {}), dict) or not isinstance(day.get("recipe", {}).get("name"), str) for day in days):
        return False
    if not isinstance(groceries, list) or len(groceries) > 200:
        return False
    return isinstance(summary, dict) and isinstance(summary.get("meals"), (int, float))


@router.post("/api/plans")
async def save_plan(request: Request) -> dict[str, Any]:
    guard_origin(request)
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to save a plan.")
    limit_request(
        f"plans:{user['id']}", 60, 3_600_000, "Too many plans saved. Please try again in a little while."
    )
    body = await read_json(request, 1_000_000, "Invalid request.")
    if not valid_plan(body.get("plan")):
        raise fail(400, "That plan is not in a savable shape.")

    ingredients = [
        item
        for item in (body.get("ingredients") if isinstance(body.get("ingredients"), list) else [])
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    ][:30]
    household = coerce_household(body.get("household"))
    try:
        saved = await db.save_plan(user["id"], body["plan"], ingredients, household)
        return {"ok": True, "id": saved["id"]}
    except Exception:
        raise fail(500, "Could not save your plan right now. Please try again.")


@router.get("/api/plans/{plan_id}")
async def get_saved_plan(plan_id: str, request: Request) -> dict[str, Any]:
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to open saved plans.")
    if not UUID_PATTERN.match(plan_id):
        raise fail(400, "Invalid plan id.")
    try:
        saved = await db.find_plan(user["id"], plan_id)
        if not saved:
            raise fail(404, "Plan not found.")
        return {
            "plan": saved.get("plan", {}),
            "ingredients": saved.get("ingredients", []),
            "household": saved.get("household", {}),
            "createdAt": saved.get("createdAt", ""),
        }
    except HTTPException:
        raise
    except Exception:
        raise fail(500, "Could not open that plan right now.")


@router.delete("/api/plans/{plan_id}")
async def delete_saved_plan(plan_id: str, request: Request) -> dict[str, Any]:
    guard_origin(request)
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to manage saved plans.")
    if not UUID_PATTERN.match(plan_id):
        raise fail(400, "Invalid plan id.")
    try:
        await db.delete_plan(user["id"], plan_id)
        return {"ok": True}
    except Exception:
        raise fail(500, "Could not delete that plan right now.")


@router.get("/api/account/export")
async def export_account(request: Request) -> Response:
    guard_origin(request)
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to export your data.")
    limit_request(
        f"account-export:{user['id']}", 5, 3_600_000, "Too many export requests. Please try again later."
    )
    try:
        full_user = await db.find_user_by_id(user["id"]) or user
        plans = await db.list_plans(user["id"])
        session_count = await db.count_sessions(user["id"])
        waitlist = await db.find_waitlist_entry(user["email"])
        export = build_account_export(full_user, plans, session_count, waitlist)
        log("info", "Account exported", requestId=request_id(request), userId=user["id"])
        return Response(
            json.dumps(export, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{account_export_filename(user["email"])}"',
                "Cache-Control": "no-store",
            },
        )
    except Exception:
        raise fail(500, "Could not export your data right now.")


@router.delete("/api/account/delete")
async def delete_account(request: Request) -> dict[str, Any]:
    guard_origin(request)
    user = await auth.current_user(request)
    if not user:
        raise fail(401, "Sign in to delete your account.")
    limit_request(
        f"account-delete:{user['id']}", 3, 3_600_000, "Too many delete attempts. Please try again later."
    )
    body = await read_json(request, 4096)
    if body.get("confirm") is not True:
        raise fail(400, "Confirm account deletion to continue.")
    password = str(body.get("password") or "")
    full_user = await db.find_user_by_id(user["id"]) or user
    if not password or len(password) > 128 or not auth.verify_password(password, full_user):
        log("warn", "Failed account deletion", requestId=request_id(request), userId=user["id"])
        raise fail(401, "Password is incorrect.")
    try:
        await db.delete_account(user["id"], user["email"])
        response = JSONResponse({"ok": True})
        await auth.end_session(request, response)
        log("info", "Account deleted", requestId=request_id(request), userId=user["id"])
        return response
    except Exception:
        raise fail(500, "Could not delete your account right now.")


@router.post("/api/waitlist")
async def join_waitlist(request: Request) -> dict[str, Any]:
    guard_origin(request)
    limit_request(
        f"waitlist:{ip_of(request)}", 10, 3_600_000, "Too many waitlist requests. Please try again later."
    )
    body = await read_json(request)
    email = str(body.get("email") or "").strip()
    if len(email) > 254 or not is_valid_email(email):
        raise fail(400, "Please enter a valid email address.")
    source = re.sub(r"[^a-z0-9]", "-", str(body.get("source") or "").lower())[:60] or "website"
    try:
        result = await db.add_to_waitlist(email, source)
        return {
            "ok": True,
            "alreadyJoined": not result["added"],
            "message": "You were already on the list." if not result["added"] else "You're on the list.",
        }
    except Exception:
        raise fail(500, "Could not join the waitlist right now. Please try again.")


def csv_cell(value: Any) -> str:
    text = str(value or "")
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"}:
        text = "'" + text
    return '"' + text.replace('"', '""') + '"'


@router.get("/api/admin/waitlist")
async def export_waitlist(request: Request) -> Response:
    settings = get_settings()
    if not settings.admin_token:
        raise fail(404, "CSV export is not enabled.")
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if not token or not constant_time_equals(token, settings.admin_token):
        raise fail(401, "Unauthorized.")
    try:
        entries = await db.list_waitlist()
        rows = ["email,source,created_at"]
        rows.extend(
            f"{csv_cell(entry.get('email'))},{csv_cell(entry.get('source'))},{csv_cell(entry.get('createdAt'))}"
            for entry in entries
        )
        return Response(
            "\n".join(rows) + "\n",
            media_type="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=smartmeal-waitlist.csv",
                "Cache-Control": "no-store",
            },
        )
    except Exception:
        raise fail(500, "Could not export the waitlist right now.")


@router.get("/api/health")
async def health(request: Request) -> JSONResponse:
    environment = inspect_environment()
    try:
        database = await db.probe()
    except Exception as error:
        database = {"ok": False, "mode": db.storage_mode(), "error": str(error)[:200]}
    providers = ai.provider_info()
    ai_ok = providers["scan"]["live"] and providers["plan"]["live"]
    healthy = environment["ok"] and database["ok"] and (not get_settings().is_production or ai_ok)
    if not healthy:
        log(
            "warn",
            "Health check degraded",
            requestId=request_id(request),
            database=database,
            providers=providers,
        )
    body = {
        "ok": healthy,
        "status": "healthy" if healthy else "degraded",
        "runtime": "python-fastapi",
        "requestId": request.headers.get("x-request-id") or request_id(request),
        "timestamp": db.now_iso(),
        "uptimeSeconds": round(time.time() - STARTED_AT, 2),
        "version": os.getenv("npm_package_version", "0.1.0"),
        "commit": (os.getenv("RENDER_GIT_COMMIT") or os.getenv("VERCEL_GIT_COMMIT_SHA") or "")[:7],
        "checks": {"environment": environment, "database": database, "ai": {"ok": ai_ok, **providers}},
    }
    return JSONResponse(body, status_code=200 if healthy else 503, headers={"Cache-Control": "no-store"})


@router.get("/api/status")
async def status() -> dict[str, Any]:
    providers = ai.provider_info()
    configured = ai.is_ai_enabled()
    return {
        "ok": True,
        "configurationOk": configured,
        "demoMode": not configured,
        "ai": providers,
        "storage": db.storage_mode(),
        "waitlistExport": bool(get_settings().admin_token),
    }


@router.get("/")
async def root() -> dict[str, Any]:
    return {"ok": True, "service": "SmartMeal Python API"}
