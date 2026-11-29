from app.planner import build_plan, serving_count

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
