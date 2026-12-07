# tests/test_setup_smoke.py
"""Smoke tests: prove the test environment itself is wired correctly."""

from app.database import SessionLocal


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "message": "Application is running"}


def test_app_is_bound_to_the_test_database(test_engine):
    assert SessionLocal.kw["bind"] is test_engine
    assert "test" in test_engine.url.database.lower()


def test_database_starts_empty(client):
    response = client.get("/api/expenses")

    assert response.status_code == 200
    assert response.get_json() == {"expenses": [], "total": 0}


def test_make_expense_fixture_is_visible_through_the_api(client, make_expense):
    created = make_expense(description="Coffee", amount="45.00", category="Food")

    response = client.get(f"/api/expenses/{created['id']}")

    assert response.status_code == 200
    assert response.get_json() == created
    assert created["id"] == 1  # IDs restart for every test