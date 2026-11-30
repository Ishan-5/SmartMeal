"""Free-tier AI orchestration (port of src/lib/ai.ts)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from .config import get_settings
from .demo_data import SAMPLE_INGREDIENTS
from .logging_utils import log
from .planner import (
    ALLERGY_LABELS,
    ALLERGY_OPTIONS,
    DIET_LABELS,
    assemble_plan,
    build_plan,
    household_allergies,
    normalised_diet,
)
from .sanitizer import sanitise_ingredients, sanitise_meals

AiProvider = str
PROVIDERS = ("groq", "openrouter", "gemini", "openai")


class FatalAiError(Exception):
    """A bad key or model: retrying another model would not help."""


def _keys() -> dict[str, str]:
    settings = get_settings()
    return {
        "groq": settings.groq_key,
        "openrouter": settings.openrouter_key,
        "gemini": settings.gemini_key,
        "openai": settings.openai_key,
    }


def configured(provider: str) -> bool:
    return provider in PROVIDERS and bool(_keys().get(provider))


def get_scan_provider() -> str:
    settings = get_settings()
    if settings.scan_provider in PROVIDERS:
        return settings.scan_provider
    if settings.openrouter_key:
        return "openrouter"
    if settings.gemini_key:
        return "gemini"
    return "none"


def get_plan_provider() -> str:
    settings = get_settings()
    if settings.ai_provider == "demo":
        return "none"
    forced = settings.plan_provider if settings.plan_provider in PROVIDERS else settings.ai_provider
    if forced in PROVIDERS:
        return forced
    for provider in ("groq", "openrouter", "gemini", "openai"):
        if configured(provider):
            return provider
    return "none"


def is_ai_enabled() -> bool:
    return configured(get_scan_provider()) or configured(get_plan_provider())


def provider_info() -> dict[str, Any]:
    scan, plan = get_scan_provider(), get_plan_provider()
    settings = get_settings()
    models = {
        "groq": settings.groq_model,
        "openrouter": settings.openrouter_model,
        "gemini": settings.gemini_model,
        "openai": settings.openai_model,
        "none": None,
    }
    return {
        "scan": {"provider": scan, "live": configured(scan), "model": models[scan] if configured(scan) else None},
        "plan": {"provider": plan, "live": configured(plan), "model": models[plan] if configured(plan) else None},
    }


def parse_json(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*", "", text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"```\s*$", "", cleaned).strip()
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("AI response was not a JSON object")
    return data


async def _chat_completion(url: str, headers: dict[str, str], payload: dict[str, Any], timeout_seconds: float) -> str:
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        response = await client.post(url, headers=headers, json=payload)
    if not response.is_success:
        raise RuntimeError(f"AI request failed ({response.status_code}): {response.text[:200]}")
    data = response.json()
    text = (data.get("choices") or [{}])[0].get("message", {}).get("content")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("AI provider returned an empty response")
    return text


async def ask_groq(system: str, prompt: str, image: dict[str, str] | None = None) -> str:
    if image:
        raise RuntimeError("Groq provider does not accept images")
    settings = get_settings()
    return await _chat_completion(
        "https://api.groq.com/openai/v1/chat/completions",
        {"Content-Type": "application/json", "Authorization": f"Bearer {settings.groq_key}"},
        {
            "model": settings.groq_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 4096,
        },
        settings.ai_timeout_ms / 1000,
    )


async def ask_openrouter(system: str, prompt: str, image: dict[str, str] | None = None) -> str:
    settings = get_settings()
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    if image:
        content.append({"type": "image_url", "image_url": {"url": image["dataUrl"], "detail": "low"}})

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.openrouter_key}",
        "HTTP-Referer": settings.app_url or "http://localhost:3000",
        "X-Title": "SmartMeal",
    }
    models = list(dict.fromkeys([settings.openrouter_model, settings.openrouter_fallback_model]))
    last_error: Exception | None = None

    for model in models:
        if not model:
            continue
        try:
            return await _chat_completion(
                "https://openrouter.ai/api/v1/chat/completions",
                headers,
                {
                    "model": model,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
                    "temperature": 0.2,
                    "max_tokens": 4096,
                    "reasoning": {"effort": "low"},
                },
                settings.scan_timeout_ms / 1000,
            )
        except Exception as error:
            last_error = error
            log("warn", "OpenRouter model failed, trying backup", model=model, error=str(error)[:200])
            if re.search(r"\((400|401|403|404)\)", str(error)) or isinstance(error, FatalAiError):
                break
    raise last_error or RuntimeError("OpenRouter is unavailable")


async def ask_gemini(system: str, prompt: str, image: dict[str, str] | None = None) -> str:
    settings = get_settings()
    parts: list[dict[str, Any]] = [{"text": prompt}]
    if image:
        parts.append(
            {"inline_data": {"mime_type": image.get("mimeType") or "image/jpeg", "data": image["dataUrl"].split(",", 1)[-1]}}
        )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        f"?key={settings.gemini_key}"
    )
    async with httpx.AsyncClient(timeout=settings.ai_timeout_ms / 1000) as client:
        response = await client.post(
            url,
            headers={"Content-Type": "application/json"},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            },
        )
    if not response.is_success:
        raise RuntimeError(f"Gemini failed ({response.status_code}): {response.text[:200]}")
    data = response.json()
    text = "".join(
        part.get("text", "") for part in (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    )
    if not text:
        raise RuntimeError(data.get("promptFeedback", {}).get("blockReason") or "Gemini returned an empty response")
    return text


async def ask_openai(system: str, prompt: str, image: dict[str, str] | None = None) -> str:
    settings = get_settings()
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    if image:
        content.append({"type": "image_url", "image_url": {"url": image["dataUrl"], "detail": "low"}})
    return await _chat_completion(
        "https://api.openai.com/v1/chat/completions",
        {"Content-Type": "application/json", "Authorization": f"Bearer {settings.openai_key}"},
        {
            "model": settings.openai_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        settings.ai_timeout_ms / 1000,
    )


async def ask_chain(order: list[str], system: str, prompt: str, image: dict[str, str] | None = None) -> str:
    seen: set[str] = set()
    candidates = []
    for provider in order:
        if provider in seen or not configured(provider):
            continue
        seen.add(provider)
        candidates.append(provider)
    if not candidates:
        raise RuntimeError("No AI provider configured")

    last_error: Exception | None = None
    for provider in candidates:
        try:
            if provider == "groq":
                return await ask_groq(system, prompt, image)
            if provider == "openrouter":
                return await ask_openrouter(system, prompt, image)
            if provider == "gemini":
                return await ask_gemini(system, prompt, image)
            return await ask_openai(system, prompt, image)
        except Exception as error:
            last_error = error
            log("warn", "AI provider failed, trying next", provider=provider, error=str(error)[:200])
    raise last_error or RuntimeError("All AI providers failed")


SCAN_SYSTEM = (
    "You identify food ingredients in photos for a meal planning app. Reply with JSON only, no markdown: "
    '{"ingredients":[{"name":"Eggs","quantity":12,"unit":"pcs","confidence":0.95}]}. '
    "Estimate realistic household quantities. Use only units g, pcs, tbsp or ml. "
    "Include only food items clearly visible in the photo."
)


async def recognise_ingredients(data_url: str, mime_type: str) -> dict[str, Any]:
    if not configured(get_scan_provider()):
        return {
            "ingredients": SAMPLE_INGREDIENTS,
            "mode": "demo",
            "note": "Demo recognition — add an OpenRouter key to recognise your own photos.",
        }
    try:
        raw = await ask_chain(
            [get_scan_provider(), "openrouter", "gemini", "openai"],
            SCAN_SYSTEM,
            "List the food ingredients visible in this photo with realistic quantities.",
            {"dataUrl": data_url, "mimeType": mime_type},
        )
        ingredients = sanitise_ingredients(parse_json(raw).get("ingredients"))
        if not ingredients:
            raise RuntimeError("No ingredients found")
        return {"ingredients": ingredients, "mode": "ai"}
    except Exception as error:
        log("warn", "Recognition fell back to demo", error=str(error)[:200])
        return {
            "ingredients": SAMPLE_INGREDIENTS,
            "mode": "demo",
            "note": "AI recognition was unavailable, so we used a sample inventory.",
        }


def _focus_rule(focus: str) -> str:
    if focus == "protein":
        return "FOCUS: protein-first. EVERY meal must have 28-45g protein. Never return a meal below 28g."
    if focus == "quick":
        return "FOCUS: quick. EVERY meal must take under 20 minutes."
    return "FOCUS: balanced. Mix protein, vegetables and grains across the week."


HIDDEN_ALLERGEN_SOURCES = {
    "dairy": "milk, cheese, butter, cream, yogurt, ghee",
    "eggs": "eggs, mayonnaise, meringue",
    "gluten": "wheat, flour, bread, pasta, noodles, couscous, seitan, barley, rye",
    "nuts": "almonds, cashews, peanuts, walnuts, pesto",
    "soy": "tofu, tempeh, edamame, miso, soy sauce, tamari",
    "fish": "fish, fish sauce, anchovies, Worcestershire sauce",
    "shellfish": "shrimp, prawns, crab, lobster, mussels, squid",
}


def _diet_rule(household: dict[str, Any]) -> str:
    diet = normalised_diet(household)
    allergies = [item for item in ALLERGY_OPTIONS if item in household_allergies(household)]
    rules: list[str] = []
    if diet == "vegetarian":
        rules.append("DIET: VEGETARIAN. Never use meat, poultry, fish, shellfish, gelatin or lard.")
    elif diet == "vegan":
        rules.append(
            "DIET: VEGAN. Never use meat, poultry, fish, shellfish, eggs, dairy, honey, gelatin, "
            "lard or any other animal product."
        )
    elif diet == "gluten-free":
        rules.append(
            "DIET: GLUTEN-FREE. Never use wheat, flour, bread, flatbreads, pasta, noodles, barley, "
            "rye, couscous or seitan."
        )
    else:
        rules.append(f"DIET: {DIET_LABELS[diet]}. No restrictions.")
    for item in allergies:
        sources = HIDDEN_ALLERGEN_SOURCES.get(item)
        suffix = f" This includes {sources}." if sources else ""
        rules.append(f"ALLERGY: never use {ALLERGY_LABELS[item]}.{suffix}")
    return " ".join(rules)


PLAN_SYSTEM_BASE = (
    "You are a practical home cook planning real household dinners. "
    "Obey the household diet and allergy rules exactly. "
    'Reply with JSON only, no markdown: {"days":[{"day":"Mon","name":"Lemon chicken bowls","protein":42,'
    '"minutes":25,"emoji":"🍋","tags":["High protein"],"videoUrl":"",'
    '"ingredients":[{"name":"Chicken breast","quantity":180,"unit":"g"}],"steps":["Cook the rice","Sear the chicken"]}]}. '
    "Ingredient quantities are PER SERVING. Use only units g, pcs, tbsp or ml. "
    "Create exactly the requested number of days, Monday onwards. "
    "Use at least 2 available ingredients in every meal. Add at most 3 new ingredients per meal, "
    "and only for protein or a staple you cannot skip. "
    "Include one short emoji and 2-4 short steps per meal. Leave videoUrl empty unless you know a real YouTube URL."
)


def _has_low_protein(value: dict[str, Any]) -> bool:
    days = value.get("days")
    if not isinstance(days, list):
        return False
    return any(float(day.get("protein", 100) or 0) < 28 for day in days if isinstance(day, dict))


async def generate_plan(inventory: list[dict[str, Any]], household: dict[str, Any]) -> dict[str, Any]:
    provider = get_plan_provider()
    if not configured(provider):
        return {"plan": build_plan(inventory, household), "mode": "demo"}

    system = (
        f"{PLAN_SYSTEM_BASE} {_focus_rule(str(household.get('focus', 'protein')))} "
        f"{_diet_rule(household)}"
    )
    payload = {
        "available": inventory,
        "people": household.get("people", 2),
        "portions": household.get("portions", "regular"),
        "days": household.get("days", 7),
        "focus": household.get("focus", "protein"),
        "diet": normalised_diet(household),
        "allergies": [item for item in ALLERGY_OPTIONS if item in household_allergies(household)],
    }
    chain = list(dict.fromkeys([provider, "groq", "openrouter", "gemini", "openai"]))

    try:
        parsed = parse_json(await ask_chain(chain, system, json.dumps(payload)))
        correction_note: str | None = None
        if household.get("focus") == "protein" and _has_low_protein(parsed):
            parsed = parse_json(
                await ask_chain(
                    chain,
                    f"{system} CORRECTION: the previous plan had meals below 28g protein. "
                    "Return the same number of days with every meal at 28-45g protein.",
                    json.dumps({**payload, "correction": "Every meal must be 28-45g protein."}),
                )
            )
            if _has_low_protein(parsed):
                correction_note = "Some meals could not reach 28g protein with these ingredients."

        days = parsed.get("days")
        if not isinstance(days, list) or not days:
            raise RuntimeError("No days returned")
        meals = sanitise_meals(days, household)
        if not meals:
            raise RuntimeError("No usable meals returned")

        return {
            "plan": assemble_plan(meals, inventory, household),
            "mode": "ai",
            **({"note": correction_note} if correction_note else {}),
        }
    except Exception as error:
        log("warn", "Planning fell back to local engine", error=str(error)[:200])
        return {
            "plan": build_plan(inventory, household),
            "mode": "demo",
            "note": "AI planning was unavailable, so we used the local planning engine.",
        }
