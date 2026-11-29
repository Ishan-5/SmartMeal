"""Environment configuration for the Python backend.

Values are read per request so tests (and local restarts) can change them
without reloading the module.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(env(name, str(default)))
    except ValueError:
        return default
    return min(maximum, max(minimum, value))


def clean_origin(value: str) -> str | None:
    from urllib.parse import urlparse

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


@dataclass(frozen=True)
class Settings:
    app_url: str
    supabase_url: str
    supabase_service_key: str
    data_dir: Path
    admin_token: str
    groq_key: str
    groq_model: str
    openrouter_key: str
    openrouter_model: str
    openrouter_fallback_model: str
    gemini_key: str
    gemini_model: str
    openai_key: str
    openai_model: str
    scan_provider: str
    plan_provider: str
    ai_provider: str
    ai_timeout_ms: int
    scan_timeout_ms: int
    log_level: str

    @property
    def is_production(self) -> bool:
        return self.app_url.startswith("https://")

    @property
    def database_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.groq_key or self.openrouter_key)

    def allowed_origins(self) -> set[str]:
        origins = {"http://localhost:3000", "http://127.0.0.1:3000"}
        for value in (self.app_url, env("VERCEL_URL") and f"https://{env('VERCEL_URL')}"):
            origin = clean_origin(value) if value else None
            if origin:
                origins.add(origin)
        return origins

    @classmethod
    def from_env(cls) -> "Settings":
        raw_data_dir = env("DATA_DIR", "./data") or "./data"
        return cls(
            app_url=env("APP_URL", "http://localhost:3000"),
            supabase_url=env("SUPABASE_URL"),
            supabase_service_key=env("SUPABASE_SERVICE_ROLE_KEY"),
            data_dir=Path(raw_data_dir),
            admin_token=env("ADMIN_TOKEN"),
            groq_key=env("GROQ_API_KEY"),
            groq_model=env("GROQ_MODEL", "openai/gpt-oss-120b"),
            openrouter_key=env("OPENROUTER_API_KEY"),
            openrouter_model=env("OPENROUTER_MODEL", "particle-ai/particle-1:free"),
            openrouter_fallback_model=env(
                "OPENROUTER_FALLBACK_MODEL", "nvidia/nemotron-3.5-super-vl:free"
            ),
            gemini_key=env("GEMINI_API_KEY") or env("GOOGLE_API_KEY"),
            gemini_model=env("GEMINI_MODEL", "gemini-2.5-flash"),
            openai_key=env("OPENAI_API_KEY"),
            openai_model=env("OPENAI_MODEL", "gpt-4o-mini"),
            scan_provider=env("AI_SCAN_PROVIDER").lower(),
            plan_provider=env("AI_PLAN_PROVIDER").lower(),
            ai_provider=env("AI_PROVIDER").lower(),
            ai_timeout_ms=env_int("AI_TIMEOUT_MS", 12_000, 1_000, 60_000),
            scan_timeout_ms=env_int("AI_SCAN_TIMEOUT_MS", 18_000, 1_000, 60_000),
            log_level=env("LOG_LEVEL", "info").lower(),
        )


def get_settings() -> Settings:
    return Settings.from_env()


def production_config_errors(settings: Settings) -> list[str]:
    errors: list[str] = []
    origin = clean_origin(settings.app_url)
    if not origin:
        errors.append("APP_URL must be a valid http(s) URL")
    if settings.is_production and not settings.database_enabled:
        errors.append("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required in production")
    return errors


def inspect_environment(settings: Settings | None = None) -> dict[str, Any]:
    config = settings or get_settings()
    if not config.is_production:
        return {"ok": True, "errors": [], "warnings": []}

    errors = production_config_errors(config)
    if not clean_origin(config.app_url) or not config.app_url.startswith("https://"):
        errors.append("APP_URL must use https in production")

    warnings: list[str] = []
    if not config.openrouter_key:
        warnings.append("OPENROUTER_API_KEY is not set; photo demo mode is active")
    if not config.groq_key:
        warnings.append("GROQ_API_KEY is not set; planning demo mode is active")
    if len(config.admin_token) < 16:
        warnings.append("ADMIN_TOKEN is missing or short; CSV export is disabled")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def redact(values: Iterable[str]) -> list[str]:
    return [f"{value[:4]}…" if len(value) > 8 else "…" for value in values]
