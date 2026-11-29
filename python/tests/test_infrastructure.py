from dataclasses import replace

from fastapi import Request

from app.config import Settings, clean_origin, env_int, production_config_errors
from app.rate_limit import consume, request_key, reset
from app.security import constant_time_equals, is_same_origin, safe_redirect


def test_origin_parsing_rejects_javascript_schemes():
    assert clean_origin("https://smartmeal.example/app") == "https://smartmeal.example"
    assert clean_origin("javascript:alert(1)") is None
    assert clean_origin("not a url") is None


def test_env_int_clamps_and_falls_back(monkeypatch):
    monkeypatch.setenv("TEST_INT", "abc")
    assert env_int("TEST_INT", 12, 1, 100) == 12
    monkeypatch.setenv("TEST_INT", "999")
    assert env_int("TEST_INT", 12, 1, 100) == 100


def test_production_requires_app_url_and_database():
    settings = Settings.from_env()
    assert production_config_errors(settings) == []
    broken = replace(settings, app_url="not-a-url", supabase_url="", supabase_service_key="")
    assert production_config_errors(broken) != []


def test_constant_time_equals():
    assert constant_time_equals("secret", "secret")
    assert not constant_time_equals("secret", "other")


def test_same_origin_check():
    settings = replace(Settings.from_env(), app_url="http://localhost:3000")
    request = Request(
        {"type": "http", "method": "POST", "path": "/", "headers": [(b"origin", b"http://localhost:3000")], "query_string": b""}
    )
    assert is_same_origin(request, settings)

    hostile = Request(
        {"type": "http", "method": "POST", "path": "/", "headers": [(b"origin", b"https://evil.example")], "query_string": b""}
    )
    assert not is_same_origin(hostile, settings)


def test_safe_redirect_only_allows_local_paths():
    assert safe_redirect("/app?tab=plans") == "/app?tab=plans"
    assert safe_redirect("https://evil.example") == "/app"
    assert safe_redirect("//evil.example") == "/app"


def test_rate_limit_windows(monkeypatch):
    reset()
    assert consume("test", 2, 60_000).allowed
    assert consume("test", 2, 60_000).allowed
    blocked = consume("test", 2, 60_000)
    assert not blocked.allowed
    assert blocked.retry_after_seconds >= 1
    reset()


def test_request_key_prefers_forwarded_for():
    assert request_key({"x-forwarded-for": "1.2.3.4, 5.6.7.8"}) == "1.2.3.4"
    assert request_key({}) == "anonymous"
