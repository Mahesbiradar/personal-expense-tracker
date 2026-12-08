"""Tests for GET /api/expenses/summary."""

from contextlib import contextmanager

from sqlalchemy.exc import SQLAlchemyError


SUMMARY_URL = "/api/expenses/summary"


@contextmanager
def _broken_session():
    """Simulate a database failure while opening the route's session."""
    raise SQLAlchemyError("simulated database outage")
    yield  # pragma: no cover - makes this a generator


# ---------------------------------------------------------------------------
# Empty database
# ---------------------------------------------------------------------------


def test_summary_returns_zero_totals_and_empty_lists_when_database_is_empty(client):
    response = client.get(SUMMARY_URL)

    assert response.status_code == 200
    assert response.get_json() == {
        "total_expenses": 0,
        "total_amount": "0.00",
        "category_summary": [],
        "recent_expenses": [],
    }


# ---------------------------------------------------------------------------
# Aggregate and category calculations
# ---------------------------------------------------------------------------


def test_summary_calculates_total_count_and_total_amount(client, make_expense):
    make_expense(description="Groceries", amount="1500.00", category="Food")
    make_expense(description="Lunch", amount="1200.00", category="Food")
    make_expense(description="Taxi", amount="300.00", category="Transport")

    response = client.get(SUMMARY_URL)
    body = response.get_json()

    assert response.status_code == 200
    assert body["total_expenses"] == 3
    assert body["total_amount"] == "3000.00"


def test_summary_groups_amounts_by_category_and_sorts_highest_first(client, make_expense):
    make_expense(description="Groceries", amount="1500.00", category="Food")
    make_expense(description="Lunch", amount="1200.00", category="Food")
    make_expense(description="Taxi", amount="300.00", category="Transport")
    make_expense(description="Movie", amount="500.00", category="Entertainment")

    response = client.get(SUMMARY_URL)
    body = response.get_json()

    assert response.status_code == 200
    assert body["category_summary"] == [
        {"category": "Food", "total": "2700.00"},
        {"category": "Entertainment", "total": "500.00"},
        {"category": "Transport", "total": "300.00"},
    ]


def test_summary_returns_the_documented_top_level_fields(client, make_expense):
    make_expense()

    body = client.get(SUMMARY_URL).get_json()

    assert set(body) == {
        "total_expenses",
        "total_amount",
        "category_summary",
        "recent_expenses",
    }


# ---------------------------------------------------------------------------
# Recent expenses
# ---------------------------------------------------------------------------


def test_summary_returns_at_most_five_recent_expenses_newest_first(client, make_expense):
    saved = []
    for day in range(1, 8):
        saved.append(
            make_expense(
                description=f"Expense {day}",
                amount=f"{day * 10}.00",
                expense_date=f"2026-01-{day:02d}",
            )
        )

    response = client.get(SUMMARY_URL)
    body = response.get_json()

    assert response.status_code == 200
    assert len(body["recent_expenses"]) == 5
    assert [item["id"] for item in body["recent_expenses"]] == [
        saved[6]["id"],
        saved[5]["id"],
        saved[4]["id"],
        saved[3]["id"],
        saved[2]["id"],
    ]
    assert [item["description"] for item in body["recent_expenses"]] == [
        "Expense 7",
        "Expense 6",
        "Expense 5",
        "Expense 4",
        "Expense 3",
    ]


def test_summary_recent_expenses_have_the_same_shape_as_expense_api(client, make_expense):
    saved = make_expense(
        description="Coffee",
        amount="45.50",
        category="Food",
        expense_date="2026-02-10",
        notes="Morning coffee",
    )

    response = client.get(SUMMARY_URL)
    body = response.get_json()

    assert response.status_code == 200
    assert body["recent_expenses"] == [saved]


def test_summary_recent_expenses_use_id_descending_when_dates_match(client, make_expense):
    first = make_expense(description="First", expense_date="2026-02-10")
    second = make_expense(description="Second", expense_date="2026-02-10")
    third = make_expense(description="Third", expense_date="2026-02-10")

    body = client.get(SUMMARY_URL).get_json()

    assert [item["id"] for item in body["recent_expenses"]] == [
        third["id"],
        second["id"],
        first["id"],
    ]


# ---------------------------------------------------------------------------
# Database failure
# ---------------------------------------------------------------------------


def test_summary_database_error_returns_500(client, make_expense, monkeypatch):
    make_expense()
    monkeypatch.setattr("app.routes.get_db_session", _broken_session)

    response = client.get(SUMMARY_URL)

    assert response.status_code == 500
    assert response.get_json() == {
        "error": "Failed to retrieve expense summary due to a database error."
    }
