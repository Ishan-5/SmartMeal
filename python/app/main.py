"""FastAPI counterpart to SmartMeal's TypeScript API (phase 1: planning)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException

from .planner import assemble_plan, build_plan
from .sanitizer import sanitise_meals
from .schemas import PlanRequest

app = FastAPI(title="SmartMeal Python API", version="0.1.0")

GROQ_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_TIMEOUT = float(os.getenv("AI_TIMEOUT_MS", "12000")) / 1000

SYSTEM_PROMPT = (
    "You are a practical home cook. Reply with JSON only: "
    '{"days":[{"day":"Mon","name":"Lemon chicken bowls","protein":42,'
    '"minutes":25,"emoji":"🍋","tags":["High protein"],'
    '"ingredients":[{"name":"Chicken breast","quantity":180,"unit":"g"}],'
    '"steps":["Cook the rice","Sear the chicken"]}]}. '
    "Use exactly the requested days, per-serving quantities and units g, pcs, tbsp or ml."
)

SAMPLE_INGREDIENTS = [
    {"name": "Eggs", "quantity": 12, "unit": "pcs"},
    {"name": "Spinach", "quantity": 250, "unit": "g"},
    {"name": "Chicken breast", "quantity": 600, "unit": "g"},
    {"name": "Greek yogurt", "quantity": 500, "unit": "g"},
]


def provider() -> str:
    return "groq" if GROQ_KEY else "local"


async def ask_groq(payload: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=GROQ_TIMEOUT) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_KEY}"},
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                "temperature": 0.2,
                "max_tokens": 4096,
            },
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"]

    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    meals = sanitise_meals(data.get("days"), payload["household"])
    if not meals:
        raise ValueError("No usable meals returned")
    return meals


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "status": "healthy",
        "runtime": "python-fastapi",
        "provider": provider(),
    }


@app.get("/api/status")
def status() -> dict[str, Any]:
    return {
        "ok": True,
        "configurationOk": bool(GROQ_KEY),
        "demoMode": not bool(GROQ_KEY),
        "plan": {"provider": provider(), "model": GROQ_MODEL if GROQ_KEY else None},
    }


@app.post("/api/plan")
async def plan(request: PlanRequest) -> dict[str, Any]:
    payload = request.model_dump()
    if not payload["ingredients"]:
        raise HTTPException(status_code=400, detail="Add at least one ingredient first.")

    if GROQ_KEY:
        try:
            meals = await ask_groq(payload)
            return {**assemble_plan(meals, payload["ingredients"], payload["household"]), "mode": "ai", "provider": "groq"}
        except Exception as error:  # noqa: BLE001 - fallback is intentional
            return {
                **build_plan(payload["ingredients"], payload["household"]),
                "mode": "demo",
                "note": f"AI planning was unavailable ({type(error).__name__}); used the local engine.",
            }

    return {
        **build_plan(payload["ingredients"], payload["household"]),
        "mode": "demo",
        "note": "GROQ_API_KEY is not set; used the local engine.",
    }
