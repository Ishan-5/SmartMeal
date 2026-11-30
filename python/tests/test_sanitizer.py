from app.sanitizer import clean_text, sanitise_ingredients, sanitise_meals, sanitise_video_url

HOUSEHOLD = {"people": 2, "portions": "regular", "days": 3, "focus": "protein"}


def test_clean_text_normalises_and_truncates():
    assert clean_text("  Lemon   chicken  ", "Meal", 40) == "Lemon chicken"
    assert clean_text("", "Meal", 40) == "Meal"
    assert clean_text("x" * 100, "Meal", 5) == "xxxxx"


def test_ingredients_are_filtered_and_clamped():
    assert sanitise_ingredients(
        [
            {"name": "Chicken", "quantity": 500, "unit": "g", "confidence": 0.95},
            {"name": "", "quantity": 10, "unit": "g"},
            {"name": "Oil", "quantity": -4, "unit": "javascript:alert(1)", "confidence": 9},
            {"name": "Mystery", "quantity": "many", "unit": "kg"},
        ],
        5,
    ) == [
        {"name": "Chicken", "quantity": 500, "unit": "g", "confidence": 0.95},
        {"name": "Oil", "quantity": 0.1, "unit": "pcs", "confidence": 1},
        {"name": "Mystery", "quantity": 1, "unit": "pcs", "confidence": 0.8},
    ]


def test_only_real_youtube_urls_survive():
    assert "youtube.com/watch" in sanitise_video_url("https://www.youtube.com/watch?v=abc123XYZ")
    assert "youtu.be/abc123XYZ" in sanitise_video_url("https://youtu.be/abc123XYZ")
    assert sanitise_video_url("http://youtube.com/watch?v=abc123XYZ") is None
    assert sanitise_video_url("javascript:alert(1)") is None
    assert sanitise_video_url("https://evil.example/watch?v=abc123XYZ") is None
    assert sanitise_video_url("https://youtube.com/channel/abc123XYZ") is None


def test_meals_get_safe_defaults():
    meals = sanitise_meals(
        [
            {
                "day": "Mon",
                "name": "Lemon chicken",
                "protein": 999,
                "minutes": -5,
                "emoji": "🍋🍋🍋",
                "ingredients": [{"name": "Chicken", "quantity": 180, "unit": "g"}],
                "tags": ["High protein", "x" * 200],
                "steps": "not an array",
            }
        ],
        HOUSEHOLD,
    )

    assert len(meals) == 1
    meal = meals[0]
    assert meal["day"] == "Mon"
    assert meal["protein"] == 100
    assert meal["recipe"]["minutes"] == 1
    assert meal["recipe"]["emoji"] == "🍋🍋"
    assert meal["recipe"]["tags"] == ["High protein", "x" * 30]
    assert meal["recipe"]["steps"] == ["Cook with what you have."]
    assert "youtube.com/results" in meal["recipe"]["videoUrl"]
    assert meal["servings"] == 2


def test_meals_without_ingredients_are_dropped_and_days_are_capped():
    meals = sanitise_meals(
        [
            {"name": "Broken", "ingredients": []},
            {"name": "Good", "ingredients": [{"name": "Eggs", "quantity": 2, "unit": "pcs"}]},
            {"name": "Also good", "ingredients": [{"name": "Spinach", "quantity": 100, "unit": "g"}]},
            {"name": "Too many", "ingredients": [{"name": "Rice", "quantity": 100, "unit": "g"}]},
        ],
        HOUSEHOLD,
    )

    assert [meal["recipe"]["name"] for meal in meals] == ["Good", "Also good"]


def test_meals_violating_diet_or_allergies_are_dropped():
    meals = sanitise_meals(
        [
            {"name": "Chicken soup", "ingredients": [{"name": "Chicken breast", "quantity": 150, "unit": "g"}]},
            {"name": "Yogurt bowl", "ingredients": [{"name": "Greek yogurt", "quantity": 150, "unit": "g"}]},
            {"name": "Safe bowl", "ingredients": [{"name": "Chickpeas", "quantity": 180, "unit": "g"}]},
        ],
        {**HOUSEHOLD, "diet": "vegan", "allergies": ["dairy"]},
    )

    assert [meal["recipe"]["name"] for meal in meals] == ["Safe bowl"]
