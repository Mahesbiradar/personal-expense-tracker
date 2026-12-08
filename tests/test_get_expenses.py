# tests/test_get_expenses.py
"""Tests for GET /api/expenses (list) and GET /api/expenses/<id> (single)."""

from contextlib import contextmanager

import pytest
from sqlalchemy.exc import SQLAlchemyError

LIST_URL = "/api/expenses"


@contextmanager
def _broken_session():
    raise SQLAlchemyError("simulated database outage")
    yield  # pragma: no cover - makes this a generator


# ---------------------------------------------------------------------------
# GET /api/expenses – list
# ---------------------------------------------------------------------------

def test_list_is_empty_when_there_are_no_expenses(client):
    response = client.get(LIST_URL)

    assert response.status_code == 200
    assert response.get_json() == {"expenses": [], "total": 0}


def test_list_returns_every_expense_and_the_correct_total(client, make_expense):
    make_expense(description="Coffee", expense_date="2026-01-10")
    make_expense(description="Lunch", expense_date="2026-01-11")
    make_expense(description="Dinner", expense_date="2026-01-12")

    body = client.get(LIST_URL).get_json()

    assert body["total"] == 3
    assert len(body["expenses"]) == 3
    assert {e["description"] for e in body["expenses"]} == {"Coffee", "Lunch", "Dinner"}


def test_list_is_sorted_by_expense_date_newest_first(client, make_expense):
    make_expense(description="Oldest", expense_date="2026-01-01")
    make_expense(description="Newest", expense_date="2026-03-01")
    make_expense(description="Middle", expense_date="2026-02-01")

    descriptions = [e["description"] for e in client.get(LIST_URL).get_json()["expenses"]]

    assert descriptions == ["Newest", "Middle", "Oldest"]


def test_list_items_have_the_documented_shape(client, make_expense):
    saved = make_expense(
        description="Taxi",
        amount="1250.5",
        category="Transport",
        expense_date="2026-02-14",
        notes="Airport drop",
    )

    item = client.get(LIST_URL).get_json()["expenses"][0]

    assert set(item) == {"id", "description", "amount", "category", "expense_date", "notes"}
    assert item == saved
    assert item["amount"] == "1250.50"  # string with exactly two decimals


def test_list_shows_null_for_missing_notes(client, make_expense):
    make_expense(notes=None)

    item = client.get(LIST_URL).get_json()["expenses"][0]

    assert item["notes"] is None


def test_list_includes_expenses_in_different_categories(client, make_expense):
    make_expense(category="Food")
    make_expense(category="Transport")
    make_expense(category="Rent")

    categories = {e["category"] for e in client.get(LIST_URL).get_json()["expenses"]}

    assert categories == {"Food", "Transport", "Rent"}


def test_list_reflects_expenses_created_through_the_api(client, valid_payload):
    client.post(LIST_URL, json=valid_payload)
    client.post(LIST_URL, json=valid_payload)

    assert client.get(LIST_URL).get_json()["total"] == 2


def test_list_database_error_returns_500(client, monkeypatch):
    monkeypatch.setattr("app.routes.get_db_session", _broken_session)

    response = client.get(LIST_URL)

    assert response.status_code == 500
    assert response.get_json() == {"error": "Failed to retrieve expenses due to a database error."}


# ---------------------------------------------------------------------------
# GET /api/expenses/<id> – single expense
# ---------------------------------------------------------------------------

def test_get_expense_returns_the_matching_expense(client, make_expense):
    saved = make_expense(
        description="Groceries",
        amount="840.75",
        category="Food",
        expense_date="2026-02-02",
        notes="Weekly shop",
    )

    response = client.get(f"{LIST_URL}/{saved['id']}")

    assert response.status_code == 200
    assert response.get_json() == saved


def test_get_expense_picks_the_right_one_among_many(client, make_expense):
    make_expense(description="First")
    target = make_expense(description="Second")
    make_expense(description="Third")

    body = client.get(f"{LIST_URL}/{target['id']}").get_json()

    assert body["id"] == target["id"]
    assert body["description"] == "Second"


def test_get_expense_returns_null_notes_when_none_were_saved(client, make_expense):
    saved = make_expense(notes=None)

    body = client.get(f"{LIST_URL}/{saved['id']}").get_json()

    assert body["notes"] is None


def test_get_unknown_expense_returns_404_json(client, make_expense):
    make_expense()  # id 1 exists, id 999 does not

    response = client.get(f"{LIST_URL}/999")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Expense not found."}


def test_get_expense_id_zero_returns_404_json(client):
    response = client.get(f"{LIST_URL}/0")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Expense not found."}


@pytest.mark.parametrize("bad_id", ["abc", "-1", "1.5"], ids=["letters", "negative", "decimal"])
def test_get_expense_with_a_non_integer_id_returns_404(client, bad_id):
    # Flask's <int:expense_id> converter rejects these before the view runs
    response = client.get(f"{LIST_URL}/{bad_id}")

    assert response.status_code == 404


def test_get_expense_database_error_returns_500(client, make_expense, monkeypatch):
    saved = make_expense()
    monkeypatch.setattr("app.routes.get_db_session", _broken_session)

    response = client.get(f"{LIST_URL}/{saved['id']}")

    assert response.status_code == 500
    assert response.get_json() == {"error": "Failed to retrieve expense due to a database error."}