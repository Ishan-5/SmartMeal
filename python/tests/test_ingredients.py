from app.ingredients import parse_ingredient_list


def test_parses_mixed_separators_and_units():
    items = parse_ingredient_list("2 eggs\n500 g spinach; 3 tbsp oil, 1.5kg chicken")

    assert [(item["name"], item["quantity"], item["unit"]) for item in items] == [
        ("eggs", 2.0, "pcs"),
        ("spinach", 500.0, "g"),
        ("oil", 3.0, "tbsp"),
        ("chicken", 1.5, "kg"),
    ]
    assert all(item["confidence"] == 1.0 for item in items)


def test_caps_the_list_and_skips_blank_entries():
    items = parse_ingredient_list("\n\n" + "\n".join(f"{index} item{index}" for index in range(50)))
    assert len(items) == 40
    assert items[0]["name"] == "item0"
