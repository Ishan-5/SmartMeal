import json

import pytest

from app import ai


HOUSEHOLD = {"people": 2, "portions": "regular", "days": 3, "focus": "protein"}
INVENTORY = [{"name": "Eggs", "quantity": 12, "unit": "pcs"}]


def test_provider_selection(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("GROQ_API_KEY", "groq-key")
    monkeypatch.setenv("AI_PROVIDER", "")
    monkeypatch.setenv("AI_SCAN_PROVIDER", "")
    monkeypatch.setenv("AI_PLAN_PROVIDER", "")
    assert ai.get_scan_provider() == "openrouter"
    assert ai.get_plan_provider() == "groq"
    assert ai.is_ai_enabled()

    monkeypatch.setenv("AI_PROVIDER", "demo")
    assert ai.get_plan_provider() == "none"


def test_parse_json_strips_fences():
    assert ai.parse_json('```json\n{"days": []}\n```') == {"days": []}


def test_diet_rule_is_included_for_the_ai():
    rule = ai._diet_rule({"diet": "vegan", "allergies": ["nuts", "dairy", "unknown"]})
    assert "VEGAN" in rule
    assert "nuts" in rule
    assert "dairy" in rule
    assert "unknown" not in rule

    plain = ai._diet_rule({})
    assert "No restrictions" in plain


def test_diet_rule_names_hidden_allergen_sources():
    rule = ai._diet_rule({"diet": "vegan", "allergies": ["gluten", "soy", "shellfish"]})
    assert "seitan" in rule
    assert "tempeh" in rule
    assert "prawns" in rule
    assert "gelatin" in rule


@pytest.mark.asyncio
async def test_demo_paths_never_call_provider(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("AI_PROVIDER", "")

    scan = await ai.recognise_ingredients("data:image/jpeg;base64,AAAA", "image/jpeg")
    assert scan["mode"] == "demo"
    assert scan["ingredients"]

    plan = await ai.generate_plan(INVENTORY, HOUSEHOLD)
    assert plan["mode"] == "demo"
    assert len(plan["plan"]["days"]) == 3


@pytest.mark.asyncio
async def test_ask_chain_falls_back_and_deduplicates(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")
    calls: list[str] = []

    async def failing(system, prompt, image=None):
        calls.append("groq")
        raise RuntimeError("nope")

    async def working(system, prompt, image=None):
        calls.append("openrouter")
        return json.dumps({"days": [{"name": "Eggs", "ingredients": [{"name": "Eggs", "quantity": 2}]}]})

    monkeypatch.setattr(ai, "ask_groq", failing)
    monkeypatch.setattr(ai, "ask_openrouter", working)
    result = await ai.ask_chain(["groq", "groq", "openrouter", "groq"], "system", "prompt")
    assert json.loads(result)["days"]
    assert calls == ["groq", "openrouter"]
