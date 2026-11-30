import pytest
from fastapi.testclient import TestClient

from app import main
from app.rate_limit import reset


@pytest.fixture
def client(monkeypatch, tmp_path):
    for key in (
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "OPENAI_API_KEY",
        "AI_PROVIDER",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("APP_URL", "http://localhost:3000")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    monkeypatch.setenv("ADMIN_TOKEN", "super-secret-admin-token")
    reset()
    with TestClient(main.app) as test_client:
        yield test_client
    reset()


PAYLOAD = {
    "ingredients": [
        {"name": "Chicken breast", "quantity": 600, "unit": "g"},
        {"name": "Spinach", "quantity": 250, "unit": "g"},
    ],
    "household": {"people": 2, "portions": "regular", "days": 3, "focus": "protein"},
}


def signup(client, email="ada@example.com"):
    response = client.post(
        "/api/auth/signup", json={"name": "Ada Lovelace", "email": email, "password": "correct-horse"}
    )
    assert response.status_code == 200, response.text
    return response.json()["user"]


def test_health_reports_python_runtime(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["runtime"] == "python-fastapi"
    assert "commit" in body
    assert body["checks"]["database"]["mode"] == "local-json"


def test_status_exposes_demo_mode(client):
    body = client.get("/api/status").json()
    assert body["configurationOk"] is False
    assert body["demoMode"] is True
    assert body["ai"]["plan"]["provider"] == "none"
    assert body["storage"] == "local"


def test_plan_requires_an_ingredient(client):
    response = client.post("/api/plan", json={"ingredients": []})
    assert response.status_code == 400
    assert "ingredient" in response.json()["error"]


def test_plan_uses_local_engine_without_key(client):
    response = client.post("/api/plan", json=PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert len(body["plan"]["days"]) == 3
    assert body["plan"]["summary"]["servings"] == 2


def test_plan_clamps_household_values(client):
    payload = {**PAYLOAD, "household": {**PAYLOAD["household"], "days": 30, "people": 99}}
    response = client.post("/api/plan", json=payload)
    assert response.status_code == 200
    assert response.json()["plan"]["summary"]["days"] == 7
    assert response.json()["plan"]["summary"]["people"] == 12


def test_plan_honours_diet_and_allergies(client):
    payload = {
        **PAYLOAD,
        "household": {
            **PAYLOAD["household"],
            "days": 7,
            "diet": "vegan",
            "allergies": ["dairy", "eggs", "gluten"],
        },
    }
    response = client.post("/api/plan", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    names = {
        ingredient["name"].lower()
        for meal in body["plan"]["days"]
        for ingredient in meal["recipe"]["ingredients"]
    }
    assert not names & {"chicken breast", "greek yogurt", "eggs", "flatbreads"}
    assert body["plan"]["summary"]["diet"] == "vegan"
    assert body["plan"]["summary"]["allergies"] == ["dairy", "eggs", "gluten"]


def test_unknown_diet_defaults_to_omnivore(client):
    payload = {**PAYLOAD, "household": {**PAYLOAD["household"], "diet": "keto"}}
    body = client.post("/api/plan", json=payload).json()
    assert body["plan"]["summary"]["diet"] == "omnivore"


def test_auth_flow(client):
    assert client.get("/api/auth/me").json() == {"user": None}
    user = signup(client)
    assert user["email"] == "ada@example.com"
    assert client.get("/api/auth/me").json()["user"]["id"] == user["id"]

    assert client.post("/api/auth/logout").json() == {"ok": True}
    assert client.get("/api/auth/me").json() == {"user": None}

    response = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "wrong"})
    assert response.status_code == 401
    response = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct-horse"})
    assert response.status_code == 200
    assert "set-cookie" in response.headers


def test_saved_plans_are_owner_scoped(client):
    user = signup(client)
    plan = {"days": [{"day": "Mon", "recipe": {"name": "Eggs"}}], "groceries": [], "summary": {"meals": 1}}
    saved = client.post(
        "/api/plans",
        json={"plan": plan, "ingredients": PAYLOAD["ingredients"], "household": PAYLOAD["household"]},
    )
    assert saved.status_code == 200, saved.text
    plan_id = saved.json()["id"]

    listed = client.get("/api/plans").json()
    assert [item["id"] for item in listed["plans"]] == [plan_id]
    opened = client.get(f"/api/plans/{plan_id}").json()
    assert opened["plan"]["summary"]["meals"] == 1
    assert client.delete(f"/api/plans/{plan_id}").json() == {"ok": True}
    assert client.get("/api/plans").json()["plans"] == []
    assert user["id"]


def test_waitlist_and_admin_csv(client):
    response = client.post("/api/waitlist", json={"email": "fan@example.com", "source": "Landing Page"})
    assert response.json()["alreadyJoined"] is False
    assert client.post("/api/waitlist", json={"email": "fan@example.com"}).json()["alreadyJoined"] is True

    assert client.get("/api/admin/waitlist").status_code == 401
    csv = client.get("/api/admin/waitlist", headers={"Authorization": "Bearer super-secret-admin-token"})
    assert csv.status_code == 200
    assert "fan@example.com" in csv.text
    assert csv.headers["content-type"].startswith("text/csv")


def test_account_export_and_delete(client):
    signup(client, "export@example.com")
    exported = client.get("/api/account/export")
    assert exported.status_code == 200
    assert exported.headers["content-disposition"].startswith('attachment; filename="smartmeal-data-export')
    json_body = exported.json()
    assert json_body["account"]["email"] == "export@example.com"
    assert "passwordHash" not in str(json_body)

    assert client.request("DELETE", "/api/account/delete", json={"password": "wrong", "confirm": True}).status_code == 401
    deleted = client.request("DELETE", "/api/account/delete", json={"password": "correct-horse", "confirm": True})
    assert deleted.status_code == 200
    assert client.get("/api/auth/me").json() == {"user": None}
