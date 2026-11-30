"""Local meal planner: a small Python port of src/lib/plan.ts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PORTION_FACTOR = {"small": 0.8, "regular": 1.0, "large": 1.2}

DIET_OPTIONS = ("omnivore", "vegetarian", "vegan", "gluten-free")
ALLERGY_OPTIONS = ("dairy", "eggs", "gluten", "nuts", "soy", "fish", "shellfish")
DIET_LABELS = {
    "omnivore": "Everything",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "gluten-free": "Gluten-free",
}
ALLERGY_LABELS = {
    "dairy": "dairy",
    "eggs": "eggs",
    "gluten": "gluten",
    "nuts": "nuts",
    "soy": "soy",
    "fish": "fish",
    "shellfish": "shellfish",
}

ALIASES = {
    "chicken breast": "chicken breast",
    "chicken": "chicken breast",
    "greek yogurt": "greek yogurt",
    "greek yoghurt": "greek yogurt",
    "yogurt": "greek yogurt",
    "cherry tomatoes": "cherry tomatoes",
    "tomato": "cherry tomatoes",
    "tomatoes": "cherry tomatoes",
    "lemons": "lemons",
    "lemon": "lemons",
    "eggs": "eggs",
    "egg": "eggs",
    "spinach": "spinach",
    "brown rice": "brown rice",
    "rice": "brown rice",
    "flatbreads": "flatbreads",
    "flatbread": "flatbreads",
    "olive oil": "olive oil",
    "oil": "olive oil",
    "mixed herbs": "mixed herbs",
    "herbs": "mixed herbs",
    "chickpeas": "chickpeas",
    "chickpea": "chickpeas",
    "salmon": "salmon",
    "quinoa": "quinoa",
    "feta": "feta",
    "avocado": "avocado",
}

RECIPES: list[dict[str, Any]] = [
    {
        "id": "lemon-chicken-bowls",
        "name": "Lemon chicken bowls",
        "protein": 42,
        "minutes": 25,
        "emoji": "🍋",
        "tags": ["High protein", "One bowl"],
        "ingredients": [
            {"name": "Chicken breast", "quantity": 180, "unit": "g"},
            {"name": "Brown rice", "quantity": 70, "unit": "g"},
            {"name": "Spinach", "quantity": 60, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the rice.", "Sear the chicken with spinach and lemon.", "Serve over rice."],
    },
    {
        "id": "herby-egg-skillet",
        "name": "Herby egg skillet",
        "protein": 31,
        "minutes": 15,
        "emoji": "🍳",
        "tags": ["Quick", "High protein"],
        "ingredients": [
            {"name": "Eggs", "quantity": 2, "unit": "pcs"},
            {"name": "Spinach", "quantity": 80, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 60, "unit": "g"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Wilt the vegetables.", "Scramble in the eggs.", "Finish with herbs."],
    },
    {
        "id": "greek-yogurt-flatbreads",
        "name": "Greek yogurt flatbreads",
        "protein": 28,
        "minutes": 10,
        "emoji": "🥙",
        "tags": ["No cook", "Quick"],
        "ingredients": [
            {"name": "Greek yogurt", "quantity": 150, "unit": "g"},
            {"name": "Flatbreads", "quantity": 1, "unit": "pcs"},
            {"name": "Spinach", "quantity": 40, "unit": "g"},
            {"name": "Lemons", "quantity": 0.25, "unit": "pcs"},
        ],
        "steps": ["Warm the flatbreads.", "Spread with yogurt.", "Add spinach and lemon."],
    },
    {
        "id": "spinach-chicken-wraps",
        "name": "Spinach chicken wraps",
        "protein": 38,
        "minutes": 18,
        "emoji": "🌯",
        "tags": ["High protein", "Family friendly"],
        "ingredients": [
            {"name": "Chicken breast", "quantity": 150, "unit": "g"},
            {"name": "Flatbreads", "quantity": 1, "unit": "pcs"},
            {"name": "Spinach", "quantity": 50, "unit": "g"},
            {"name": "Greek yogurt", "quantity": 40, "unit": "g"},
        ],
        "steps": ["Cook the chicken.", "Warm the flatbreads.", "Fill with chicken and yogurt."],
    },
    {
        "id": "chicken-grain-salad",
        "name": "Chicken & grain salad",
        "protein": 40,
        "minutes": 20,
        "emoji": "🥗",
        "tags": ["High protein", "Meal prep"],
        "ingredients": [
            {"name": "Chicken breast", "quantity": 160, "unit": "g"},
            {"name": "Brown rice", "quantity": 70, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 80, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
        ],
        "steps": ["Cook the rice.", "Sear and slice the chicken.", "Toss with lemon."],
    },
    {
        "id": "yogurt-egg-bowl",
        "name": "Yogurt & egg bowl",
        "protein": 30,
        "minutes": 12,
        "emoji": "🥣",
        "tags": ["Breakfast", "Quick"],
        "ingredients": [
            {"name": "Eggs", "quantity": 2, "unit": "pcs"},
            {"name": "Greek yogurt", "quantity": 120, "unit": "g"},
            {"name": "Spinach", "quantity": 40, "unit": "g"},
        ],
        "steps": ["Cook the eggs.", "Spread yogurt in a bowl.", "Add spinach and eggs."],
    },
    {
        "id": "herby-chicken-traybake",
        "name": "Herby chicken traybake",
        "protein": 45,
        "minutes": 30,
        "emoji": "🍗",
        "tags": ["High protein", "Batch cook"],
        "ingredients": [
            {"name": "Chicken breast", "quantity": 200, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 100, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Heat the oven to 200°C.", "Toss everything with oil and lemon.", "Roast until cooked through."],
    },
    {
        "id": "lemon-chickpea-bowls",
        "name": "Lemon chickpea bowls",
        "protein": 30,
        "minutes": 20,
        "emoji": "🍋",
        "tags": ["Vegan", "High protein"],
        "ingredients": [
            {"name": "Chickpeas", "quantity": 180, "unit": "g"},
            {"name": "Brown rice", "quantity": 60, "unit": "g"},
            {"name": "Spinach", "quantity": 60, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the rice.", "Warm the chickpeas with spinach and lemon.", "Serve over rice."],
    },
    {
        "id": "chickpea-quinoa-bowls",
        "name": "Chickpea quinoa bowls",
        "protein": 29,
        "minutes": 22,
        "emoji": "🥙",
        "tags": ["Vegan", "Gluten free"],
        "ingredients": [
            {"name": "Chickpeas", "quantity": 160, "unit": "g"},
            {"name": "Quinoa", "quantity": 70, "unit": "g"},
            {"name": "Spinach", "quantity": 60, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the quinoa.", "Toss chickpeas and spinach with lemon.", "Spoon over the quinoa."],
    },
    {
        "id": "quinoa-avocado-salad",
        "name": "Quinoa avocado salad",
        "protein": 23,
        "minutes": 15,
        "emoji": "🥑",
        "tags": ["Vegan", "No cook"],
        "ingredients": [
            {"name": "Quinoa", "quantity": 80, "unit": "g"},
            {"name": "Avocado", "quantity": 0.5, "unit": "pcs"},
            {"name": "Cherry tomatoes", "quantity": 80, "unit": "g"},
            {"name": "Spinach", "quantity": 50, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
        ],
        "steps": ["Cook the quinoa and let it cool.", "Chop the vegetables.", "Toss everything with lemon."],
    },
    {
        "id": "tomato-quinoa-bowls",
        "name": "Tomato quinoa bowls",
        "protein": 22,
        "minutes": 18,
        "emoji": "🍅",
        "tags": ["Vegan", "Gluten free"],
        "ingredients": [
            {"name": "Quinoa", "quantity": 80, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 100, "unit": "g"},
            {"name": "Spinach", "quantity": 50, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the quinoa.", "Warm the tomatoes and spinach.", "Finish with lemon and oil."],
    },
    {
        "id": "garden-rice-bowls",
        "name": "Garden rice bowls",
        "protein": 20,
        "minutes": 16,
        "emoji": "🥗",
        "tags": ["Vegan", "Gluten free"],
        "ingredients": [
            {"name": "Brown rice", "quantity": 80, "unit": "g"},
            {"name": "Avocado", "quantity": 0.5, "unit": "pcs"},
            {"name": "Spinach", "quantity": 60, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 60, "unit": "g"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the rice.", "Slice the avocado and tomatoes.", "Build bowls and drizzle with oil."],
    },
    {
        "id": "simple-garden-bowl",
        "name": "Simple garden bowl",
        "protein": 24,
        "minutes": 12,
        "emoji": "🥬",
        "tags": ["Vegan", "Gluten free", "Allergy safe"],
        "ingredients": [
            {"name": "Brown rice", "quantity": 70, "unit": "g"},
            {"name": "Spinach", "quantity": 80, "unit": "g"},
            {"name": "Cherry tomatoes", "quantity": 80, "unit": "g"},
            {"name": "Lemons", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": ["Cook the rice.", "Wilt the spinach and tomatoes.", "Serve with lemon and oil."],
    },
]


def normalise_name(name: str) -> str:
    clean = " ".join(name.lower().strip().split())
    if clean in ALIASES:
        return ALIASES[clean]
    if clean.endswith("es"):
        clean = clean[:-2]
    if clean.endswith("s"):
        clean = clean[:-1]
    return clean


def _ingredient_set(*names: str) -> set[str]:
    """Canonical ingredient names, singularised the same way recipes are.

    Every entry goes through ``normalise_name`` so a set can use the spelling a
    cook would say while matching the form the AI actually returns ("almonds"
    and "almond" both become "almond").
    """

    return {normalise_name(name) for name in names}


DAIRY_ITEMS = _ingredient_set(
    "greek yogurt",
    "yogurt",
    "feta",
    "milk",
    "buttermilk",
    "condensed milk",
    "evaporated milk",
    "cheese",
    "cream cheese",
    "sour cream",
    "ice cream",
    "cream",
    "butter",
    "ghee",
    "halloumi",
    "mozzarella",
    "parmesan",
    "ricotta",
    "cheddar",
    "paneer",
    "brie",
    "double cream",
    "heavy cream",
    "creme fraiche",
    "kefir",
    "whey",
    "custard",
)
EGG_ITEMS = _ingredient_set(
    "eggs",
    "egg white",
    "egg yolk",
    "boiled egg",
    "fried egg",
    "scrambled egg",
    "mayonnaise",
    "mayo",
    "omelette",
    "frittata",
    "meringue",
)
GLUTEN_ITEMS = _ingredient_set(
    "flatbreads",
    "bread",
    "breadcrumbs",
    "pasta",
    "spaghetti",
    "macaroni",
    "noodles",
    "udon",
    "soba",
    "wheat",
    "flour",
    "plain flour",
    "white flour",
    "wholemeal flour",
    "all-purpose flour",
    "self-raising flour",
    "wheat flour",
    "bread flour",
    "whole wheat",
    "whole wheat bread",
    "wholemeal",
    "wholemeal bread",
    "wholewheat",
    "sourdough",
    "sourdough bread",
    "naan",
    "pita",
    "bagel",
    "bread roll",
    "semolina",
    "barley",
    "rye",
    "couscous",
    "seitan",
    "panko",
    "tortilla",
    "cracker",
    "croissant",
    "pastry",
    "cake",
    "waffle",
    "pancake",
    "beer",
    "malt",
)
NUT_ITEMS = _ingredient_set(
    "nuts",
    "almond",
    "almond milk",
    "peanut",
    "peanut butter",
    "cashew",
    "cashew cream",
    "walnut",
    "hazelnut",
    "pecan",
    "pistachio",
    "pine nut",
    "macadamia",
    "brazil nut",
    "nut butter",
    "pesto",
    "marzipan",
)
SOY_ITEMS = _ingredient_set(
    "tofu",
    "firm tofu",
    "silken tofu",
    "extra firm tofu",
    "extra-firm tofu",
    "smoked tofu",
    "tempeh",
    "edamame",
    "soy",
    "soy sauce",
    "soy milk",
    "soybean",
    "soy protein",
    "tamari",
    "miso",
    "miso paste",
    "natto",
)
FISH_ITEMS = _ingredient_set(
    "salmon",
    "fish",
    "fish sauce",
    "tuna",
    "cod",
    "anchovy",
    "sardine",
    "mackerel",
    "trout",
    "sea bass",
    "halibut",
    "haddock",
    "worcestershire sauce",
)
SHELLFISH_ITEMS = _ingredient_set(
    "shellfish",
    "shrimp",
    "prawn",
    "crab",
    "lobster",
    "scallop",
    "mussel",
    "clam",
    "oyster",
    "squid",
    "calamari",
    "crayfish",
)
MEAT_ITEMS = _ingredient_set(
    "chicken breast",
    "chicken",
    "chicken thigh",
    "chicken wing",
    "beef",
    "ground beef",
    "mince",
    "pork",
    "turkey",
    "lamb",
    "bacon",
    "ham",
    "sausage",
    "meatball",
    "salami",
    "pepperoni",
    "prosciutto",
    "chorizo",
    "duck",
    "venison",
    "gelatin",
    "lard",
) | FISH_ITEMS | SHELLFISH_ITEMS
ANIMAL_PRODUCTS = DAIRY_ITEMS | EGG_ITEMS | _ingredient_set("honey", "gelatin", "lard")

ALLERGEN_INGREDIENTS = {
    "dairy": DAIRY_ITEMS,
    "eggs": EGG_ITEMS,
    "gluten": GLUTEN_ITEMS,
    "nuts": NUT_ITEMS,
    "soy": SOY_ITEMS,
    "fish": FISH_ITEMS,
    "shellfish": SHELLFISH_ITEMS,
}


def category_for(name: str) -> str:
    normalised = normalise_name(name)
    if normalised in {"chicken breast", "eggs", "salmon", "feta", "chickpeas"}:
        return "protein"
    if normalised in {"greek yogurt", "feta"}:
        return "dairy"
    if normalised in {"spinach", "cherry tomatoes", "avocado"}:
        return "vegetable"
    if normalised in {"brown rice", "quinoa", "flatbreads"}:
        return "grain"
    if normalised in {"lemons"}:
        return "fruit"
    return "pantry"


def recipe_ingredient_names(recipe: dict[str, Any]) -> set[str]:
    items = recipe.get("ingredients", [])
    if not isinstance(items, list):
        return set()
    return {
        normalise_name(str(item.get("name", "")))
        for item in items
        if isinstance(item, dict) and item.get("name")
    }


def meal_ingredient_names(meal: dict[str, Any]) -> set[str]:
    recipe = meal.get("recipe", {})
    return recipe_ingredient_names(recipe if isinstance(recipe, dict) else {})


def recipe_diets(recipe: dict[str, Any]) -> set[str]:
    names = recipe_ingredient_names(recipe)
    diets = {"omnivore"}
    if not names & MEAT_ITEMS:
        diets.add("vegetarian")
    if not names & MEAT_ITEMS and not names & ANIMAL_PRODUCTS:
        diets.add("vegan")
    if not names & GLUTEN_ITEMS:
        diets.add("gluten-free")
    return diets


def recipe_allergens(recipe: dict[str, Any]) -> set[str]:
    names = recipe_ingredient_names(recipe)
    return {
        allergen
        for allergen, ingredients in ALLERGEN_INGREDIENTS.items()
        if names & ingredients
    }


def normalised_diet(household: dict[str, Any]) -> str:
    value = str(household.get("diet", "omnivore")).strip().lower()
    return value if value in DIET_OPTIONS else "omnivore"


def household_allergies(household: dict[str, Any]) -> set[str]:
    raw = household.get("allergies", [])
    if not isinstance(raw, list):
        return set()
    return {
        value.strip().lower()
        for value in raw
        if isinstance(value, str) and value.strip().lower() in ALLERGY_OPTIONS
    }


def meal_allowed(meal: dict[str, Any], household: dict[str, Any]) -> bool:
    names = meal_ingredient_names(meal)
    diet = normalised_diet(household)
    if diet == "vegetarian" and names & MEAT_ITEMS:
        return False
    if diet == "vegan" and (names & MEAT_ITEMS or names & ANIMAL_PRODUCTS):
        return False
    if diet == "gluten-free" and names & GLUTEN_ITEMS:
        return False
    for allergen in household_allergies(household):
        if names & ALLERGEN_INGREDIENTS.get(allergen, set()):
            return False
    return True


def eligible_recipes(household: dict[str, Any]) -> list[dict[str, Any]]:
    diet = normalised_diet(household)
    allergies = household_allergies(household)
    return [
        recipe
        for recipe in RECIPES
        if diet in recipe_diets(recipe) and not recipe_allergens(recipe) & allergies
    ]


def serving_count(household: dict[str, Any]) -> int:
    people = max(1, min(12, int(household.get("people", 2))))
    factor = PORTION_FACTOR.get(str(household.get("portions", "regular")), 1.0)
    return max(1, round(people * factor))


def round_quantity(value: float, unit: str) -> float | int:
    if value <= 0:
        return 0
    if unit == "pcs":
        return max(1, int(value if value.is_integer() else value + 1))
    if unit in {"g", "ml"}:
        return int(value // 10 * 10 + (10 if value % 10 else 0))
    return round(value, 1)


def youtube_search_url(name: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(f'{name} recipe')}"


def score_recipe(recipe: dict[str, Any], inventory: list[dict[str, Any]], household: dict[str, Any]) -> float:
    have = {normalise_name(str(item["name"])): float(item.get("quantity", 0)) for item in inventory}
    servings = serving_count(household)
    coverage = 0.0
    for item in recipe["ingredients"]:
        available = have.get(normalise_name(item["name"]), 0.0)
        needed = float(item["quantity"]) * servings
        if available >= needed:
            coverage += 1
        elif available > 0:
            coverage += 0.45

    inventory_score = (coverage / max(1, len(recipe["ingredients"]))) * 60
    focus = household.get("focus", "protein")
    if focus == "quick":
        return inventory_score + max(0.0, 30.0 - float(recipe["minutes"]))
    if focus == "balanced":
        return inventory_score + min(30.0, float(recipe["protein"]) * 0.6) + len(recipe["tags"]) * 2
    return inventory_score + min(30.0, float(recipe["protein"]) * 0.6)


def assemble_plan(meals: list[dict[str, Any]], inventory: list[dict[str, Any]], household: dict[str, Any]) -> dict[str, Any]:
    linked = []
    for meal in meals:
        updated = dict(meal)
        updated["recipe"] = dict(meal["recipe"])
        updated["recipe"]["videoUrl"] = meal["recipe"].get("videoUrl") or youtube_search_url(meal["recipe"]["name"])
        linked.append(updated)

    totals: dict[tuple[str, str], dict[str, Any]] = {}
    for meal in linked:
        for item in meal["recipe"]["ingredients"]:
            key = (normalise_name(item["name"]), item["unit"])
            amount = float(item["quantity"]) * meal["servings"]
            if key in totals:
                totals[key]["need"] += amount
            else:
                totals[key] = {"name": item["name"], "unit": item["unit"], "need": amount}

    have = {normalise_name(str(item["name"])): float(item.get("quantity", 0)) for item in inventory}
    groceries = []
    for item in totals.values():
        available = have.get(normalise_name(item["name"]), 0.0)
        buy = round_quantity(max(0.0, item["need"] - available), item["unit"])
        if buy > 0:
            groceries.append(
                {
                    "name": item["name"],
                    "unit": item["unit"],
                    "need": round_quantity(item["need"], item["unit"]),
                    "have": round_quantity(available, item["unit"]),
                    "buy": buy,
                    "category": category_for(item["name"]),
                }
            )
    groceries.sort(key=lambda item: (item["category"], item["name"]))

    avg_protein = round(sum(meal["protein"] for meal in linked) / len(linked)) if linked else 0
    return {
        "days": linked,
        "groceries": groceries,
        "usedIngredients": [item["name"] for item in inventory],
        "summary": {
            "meals": len(linked),
            "avgProtein": avg_protein,
            "groceryItems": len(groceries),
            "people": household.get("people", 2),
            "days": household.get("days", 7),
            "servings": serving_count(household),
            "diet": normalised_diet(household),
            "allergies": [item for item in ALLERGY_OPTIONS if item in household_allergies(household)],
        },
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def build_plan(inventory: list[dict[str, Any]], household: dict[str, Any]) -> dict[str, Any]:
    days = max(1, min(7, int(household.get("days", 7))))
    servings = serving_count(household)
    allowed = eligible_recipes(household) or list(RECIPES)
    used: set[str] = set()
    meals: list[dict[str, Any]] = []

    for index in range(days):
        candidates = [recipe for recipe in allowed if recipe["id"] not in used]
        if not candidates:
            used.clear()
            candidates = list(allowed)
        ranked = sorted(
            candidates,
            key=lambda recipe: score_recipe(recipe, inventory, household),
            reverse=True,
        )
        recipe = ranked[0]
        used.add(recipe["id"])
        meals.append(
            {
                "day": DAYS[index % len(DAYS)],
                "recipe": recipe,
                "servings": servings,
                "protein": recipe["protein"],
            }
        )

    return assemble_plan(meals, inventory, household)
