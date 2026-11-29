from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)

PAYLOAD = {
    "ingredients": [
        {"name": "Chicken breast", "quantity": 600, "unit": "g"},
        {"name": "Spinach", "quantity": 250, "unit": "g"},
    ],
    "household": {"people": 2, "portions": "regular", "days": 3, "focus": "protein"},
}


def test_health_reports_python_runtime():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["runtime"] == "python-fastapi"


def test_status_exposes_demo_mode(monkeypatch):
    monkeypatch.setattr(main, "GROQ_KEY", None)
    body = client.get("/api/status").json()
    assert body["configurationOk"] is False
    assert body["demoMode"] is True
    assert body["plan"]["provider"] == "local"


def test_plan_requires_an_ingredient():
    response = client.post("/api/plan", json={"ingredients": []})
    assert response.status_code == 400
    assert "ingredient" in response.json()["detail"]


def test_plan_uses_local_engine_without_key(monkeypatch):
    monkeypatch.setattr(main, "GROQ_KEY", None)
    response = client.post("/api/plan", json=PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert len(body["days"]) == 3
    assert body["summary"]["servings"] == 2
    assert body["summary"]["people"] == 2


def test_plan_rejects_invalid_household():
    payload = {**PAYLOAD, "household": {**PAYLOAD["household"], "days": 30}}
    response = client.post("/api/plan", json=payload)
    assert response.status_code == 422
