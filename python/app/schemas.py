"""Request models for the Python API."""

from typing import Literal

from pydantic import BaseModel, Field


class IngredientRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0, le=100_000)
    unit: str = Field(default="pcs", max_length=16)
    confidence: float | None = Field(default=None, ge=0, le=1)


class HouseholdRequest(BaseModel):
    people: int = Field(default=2, ge=1, le=12)
    portions: Literal["small", "regular", "large"] = "regular"
    days: int = Field(default=7, ge=1, le=7)
    focus: Literal["protein", "balanced", "quick"] = "protein"
    diet: Literal["omnivore", "vegetarian", "vegan", "gluten-free"] = "omnivore"
    allergies: list[
        Literal["dairy", "eggs", "gluten", "nuts", "soy", "fish", "shellfish"]
    ] = Field(default_factory=list, max_length=7)


class PlanRequest(BaseModel):
    ingredients: list[IngredientRequest] = Field(default_factory=list, max_length=30)
    household: HouseholdRequest = Field(default_factory=HouseholdRequest)
