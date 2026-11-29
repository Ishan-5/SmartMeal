import pytest
from fastapi import Request, Response

from app import auth, db


NODE_SCRYPT = "e237ec18983d95b3bf9aa15608892078ecaa0491a0c38069c41d655a18e4a6e962ba8759024c2ee07ff930cb48e3098b8b502582ad387a53bb0ef91e92798248"


def test_password_hash_matches_node_scrypt():
    assert auth.hash_password("password", "deadbeefdeadbeef") == NODE_SCRYPT
    assert auth.verify_password("password", {"passwordHash": NODE_SCRYPT, "salt": "deadbeefdeadbeef"})
    assert not auth.verify_password("wrong", {"passwordHash": NODE_SCRYPT, "salt": "deadbeefdeadbeef"})


def test_salt_and_token_are_random_hex():
    assert len(auth.create_salt()) == 32
    token = auth.session_digest("a" * 64)
    assert len(token) == 64
    assert token != auth.session_digest("b" * 64)


@pytest.mark.asyncio
async def test_session_cookie_round_trip(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    monkeypatch.setenv("APP_URL", "http://localhost:3000")

    user = await db.create_user("Ada", "ada@example.com", "hash", "salt")
    response = Response()
    token = await auth.start_session(user["id"], response)
    cookie = response.headers["set-cookie"]
    assert auth.cookie_name() in cookie
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie

    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"cookie", f"{auth.cookie_name()}={token}".encode())],
            "query_string": b"",
        }
    )
    assert (await auth.current_user(request))["email"] == "ada@example.com"

    logout_response = Response()
    await auth.end_session(request, logout_response)
    assert "Max-Age=0" in logout_response.headers["set-cookie"]
    assert await auth.current_user(request) is None
