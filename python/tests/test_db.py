import pytest

from app import db as database


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    return database


@pytest.mark.asyncio
async def test_users_and_sessions(store):
    user = await store.create_user("Ada", "Ada@Example.com", "hash", "salt")
    assert user["email"] == "ada@example.com"
    assert (await store.find_user_by_email("ada@example.com"))["id"] == user["id"]
    assert (await store.find_user_by_id(user["id"]))["name"] == "Ada"

    token = "a" * 64
    await store.create_session(user["id"], token, store.session_expiry(1))
    assert (await store.find_session(token))["userId"] == user["id"]
    assert await store.count_sessions(user["id"]) == 1

    await store.delete_session(token)
    assert await store.find_session(token) is None


@pytest.mark.asyncio
async def test_waitlist_is_duplicate_safe(store):
    first = await store.add_to_waitlist("FAN@example.com", "landing")
    second = await store.add_to_waitlist("fan@example.com", "landing")
    assert first["added"] is True
    assert second["added"] is False
    assert (await store.find_waitlist_entry("fan@example.com"))["source"] == "landing"


@pytest.mark.asyncio
async def test_plans_are_owner_scoped(store):
    owner = await store.create_user("Owner", "owner@example.com", "hash", "salt")
    other = await store.create_user("Other", "other@example.com", "hash", "salt")
    plan = {"days": [], "groceries": []}

    saved = await store.save_plan(owner["id"], plan, [], {"days": 7})
    assert len(await store.list_plans(owner["id"])) == 1
    assert await store.find_plan(other["id"], saved["id"]) is None
    assert await store.find_plan(owner["id"], saved["id"]) is not None

    await store.delete_plan(other["id"], saved["id"])
    assert await store.find_plan(owner["id"], saved["id"]) is not None
    await store.delete_plan(owner["id"], saved["id"])
    assert await store.list_plans(owner["id"]) == []


@pytest.mark.asyncio
async def test_delete_account_removes_linked_records(store):
    user = await store.create_user("Ada", "ada@example.com", "hash", "salt")
    await store.create_session(user["id"], "b" * 64, store.session_expiry(1))
    await store.add_to_waitlist("ada@example.com", "website")
    await store.save_plan(user["id"], {"days": []}, [], {})

    await store.delete_account(user["id"], "ada@example.com")

    assert await store.find_user_by_id(user["id"]) is None
    assert await store.find_session("b" * 64) is None
    assert await store.find_waitlist_entry("ada@example.com") is None
    assert await store.list_plans(user["id"]) == []
