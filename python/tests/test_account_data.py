from app.account_data import account_export_filename, build_account_export


def test_export_excludes_secrets_and_keeps_expected_shape():
    user = {
        "id": "u1",
        "name": "Ada",
        "email": "ada@example.com",
        "createdAt": "2026-01-01T00:00:00Z",
        "passwordHash": "secret",
        "salt": "secret",
    }
    export = build_account_export(
        user,
        [{"id": "p1", "createdAt": "2026-01-02T00:00:00Z", "plan": {"days": []}, "ingredients": [], "household": {}}],
        2,
        {"source": "landing", "createdAt": "2026-01-03T00:00:00Z"},
    )

    assert export["account"]["email"] == "ada@example.com"
    assert export["plans"][0]["id"] == "p1"
    assert export["sessions"] == {"active": 2}
    assert export["waitlist"]["joined"] is True
    assert "passwordHash" not in export
    assert "salt" not in export


def test_filename_is_safe():
    assert account_export_filename("Ada.Lovelace+test@example.com") == "smartmeal-data-ada-lovelace-test.json"
    assert account_export_filename("@example.com") == "smartmeal-data-account.json"
