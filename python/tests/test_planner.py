from app.planner import build_plan, meal_allowed, recipe_diets, serving_count

INVENTORY = [
    {"name": "Eggs", "quantity": 12, "unit": "pcs"},
    {"name": "Spinach", "quantity": 500, "unit": "g"},
    {"name": "Chicken breast", "quantity": 1000, "unit": "g"},
    {"name": "Greek yogurt", "quantity": 1000, "unit": "g"},
    {"name": "Brown rice", "quantity": 1000, "unit": "g"},
    {"name": "Flatbreads", "quantity": 20, "unit": "pcs"},
    {"name": "Lemons", "quantity": 10, "unit": "pcs"},
    {"name": "Cherry tomatoes", "quantity": 500, "unit": "g"},
    {"name": "Olive oil", "quantity": 20, "unit": "tbsp"},
]

HOUSEHOLD = {"people": 2, "portions": "regular", "days": 3, "focus": "protein"}


def test_serving_count_scales_portions():
    assert serving_count({"people": 2, "portions": "small"}) == 2
    assert serving_count({"people": 2, "portions": "large"}) == 2
    assert serving_count({"people": 3, "portions": "large"}) == 4


def test_build_plan_returns_scaled_plan_and_grocery_gaps():
    plan = build_plan(INVENTORY, HOUSEHOLD)

    assert len(plan["days"]) == 3
    assert plan["summary"]["meals"] == 3
    assert plan["summary"]["servings"] == 2
    assert all(meal["recipe"]["videoUrl"].startswith("https://www.youtube.com") for meal in plan["days"])
    assert plan["groceries"]
    for item in plan["groceries"]:
        assert item["buy"] == max(0, item["need"] - item["have"])
        assert item["category"] in {"protein", "dairy", "vegetable", "grain", "fruit", "pantry"}


def ingredient_names(plan):
    return {
        ingredient["name"].lower()
        for meal in plan["days"]
        for ingredient in meal["recipe"]["ingredients"]
    }


def test_vegetarian_plan_excludes_meat_and_fish():
    names = ingredient_names(build_plan(INVENTORY, {**HOUSEHOLD, "diet": "vegetarian"}))
    assert not names & {"chicken breast", "salmon"}


def test_vegan_plan_excludes_all_animal_products():
    names = ingredient_names(build_plan(INVENTORY, {**HOUSEHOLD, "diet": "vegan", "days": 7}))
    assert not names & {"chicken breast", "salmon", "eggs", "greek yogurt", "feta"}


def test_gluten_free_plan_excludes_flatbreads():
    names = ingredient_names(build_plan(INVENTORY, {**HOUSEHOLD, "diet": "gluten-free"}))
    assert "flatbreads" not in names


def test_allergies_filter_recipes_even_with_seven_days():
    names = ingredient_names(
        build_plan(INVENTORY, {**HOUSEHOLD, "days": 7, "allergies": ["dairy", "eggs", "gluten"]})
    )
    assert not names & {"greek yogurt", "eggs", "flatbreads"}


def test_meal_allowed_and_recipe_diets():
    chicken = {"recipe": {"ingredients": [{"name": "Chicken breast"}]}}
    salad = {"recipe": {"ingredients": [{"name": "Spinach"}, {"name": "Chickpeas"}]}}
    assert not meal_allowed(chicken, {"diet": "vegetarian"})
    assert meal_allowed(salad, {"diet": "vegan", "allergies": ["dairy", "gluten"]})
    assert "gluten-free" in recipe_diets({"ingredients": [{"name": "Brown rice"}]})
    assert "gluten-free" not in recipe_diets({"ingredients": [{"name": "Flatbreads"}]})


def meal_with(*ingredients: str):
    return {"recipe": {"ingredients": [{"name": name} for name in ingredients]}}


def test_hidden_allergen_sources_are_caught():
    assert not meal_allowed(meal_with("Seitan"), {"allergies": ["gluten"]})
    assert not meal_allowed(meal_with("Plain flour"), {"allergies": ["gluten"]})
    assert not meal_allowed(meal_with("Tempeh"), {"allergies": ["soy"]})
    assert not meal_allowed(meal_with("Firm tofu"), {"allergies": ["soy"]})
    assert not meal_allowed(meal_with("Miso paste"), {"allergies": ["soy"]})
    assert not meal_allowed(meal_with("Almonds"), {"allergies": ["nuts"]})
    assert not meal_allowed(meal_with("Peanut butter"), {"allergies": ["nuts"]})
    assert not meal_allowed(meal_with("Prawns"), {"allergies": ["shellfish"]})
    assert not meal_allowed(meal_with("Mayonnaise"), {"allergies": ["eggs"]})
    assert not meal_allowed(meal_with("Egg white"), {"allergies": ["eggs"]})
    assert not meal_allowed(meal_with("Cheddar"), {"allergies": ["dairy"]})
    assert not meal_allowed(meal_with("Wholemeal bread"), {"allergies": ["gluten"]})
    assert not meal_allowed(meal_with("Chicken thigh"), {"diet": "vegetarian"})
    assert not meal_allowed(meal_with("Ghee"), {"diet": "vegan"})
    assert not meal_allowed(meal_with("Gelatin"), {"diet": "vegetarian"})


def test_allergen_matching_ignores_safe_lookalikes():
    assert meal_allowed(meal_with("Eggplant", "Coconut milk"), {"allergies": ["eggs", "dairy", "nuts"]})
    assert meal_allowed(meal_with("Rice flour", "Coconut oil"), {"allergies": ["dairy"]})


def test_summary_reports_preferences():
    plan = build_plan(INVENTORY, {**HOUSEHOLD, "diet": "vegan", "allergies": ["nuts", "dairy"]})
    assert plan["summary"]["diet"] == "vegan"
    assert plan["summary"]["allergies"] == ["dairy", "nuts"]
