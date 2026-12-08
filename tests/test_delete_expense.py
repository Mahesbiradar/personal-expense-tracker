"""Tests for DELETE /api/expenses/<id>."""

from contextlib import contextmanager

from sqlalchemy.exc import SQLAlchemyError


LIST_URL = "/api/expenses"


def item_url(expense_id) -> str:
    return f"{LIST_URL}/{expense_id}"


@contextmanager
def _broken_session():
    """Simulate a database failure while opening the route's session."""
    raise SQLAlchemyError("simulated database outage")
    yield  # pragma: no cover - makes this a generator


# ---------------------------------------------------------------------------
# Successful deletion
# ---------------------------------------------------------------------------


def test_delete_returns_200_and_the_deleted_expense_id(client, make_expense):
    saved = make_expense(description="To be deleted")

    response = client.delete(item_url(saved["id"]))

    assert response.status_code == 200
    assert response.get_json() == {
        "message": "Expense deleted successfully.",
        "id": saved["id"],
    }


def test_deleted_expense_is_no_longer_retrievable(client, make_expense):
    saved = make_expense(description="To be deleted")

    response = client.delete(item_url(saved["id"]))

    assert response.status_code == 200

    fetched = client.get(item_url(saved["id"]))
    assert fetched.status_code == 404
    assert fetched.get_json() == {"error": "Expense not found."}


def test_deleted_expense_is_removed_from_the_expense_list(client, make_expense):
    saved = make_expense(description="To be deleted")

    response = client.delete(item_url(saved["id"]))

    assert response.status_code == 200
    assert client.get(LIST_URL).get_json() == {"expenses": [], "total": 0}


def test_deleting_one_expense_leaves_other_expenses_untouched(client, make_expense):
    keep = make_expense(description="Keep this expense", amount="75.00")
    delete = make_expense(description="Delete this expense", amount="125.00")

    response = client.delete(item_url(delete["id"]))

    assert response.status_code == 200
    assert client.get(item_url(keep["id"])).status_code == 200
    assert client.get(item_url(keep["id"])).get_json() == keep
    assert client.get(item_url(delete["id"])).status_code == 404

    listing = client.get(LIST_URL).get_json()
    assert listing["total"] == 1
    assert [item["id"] for item in listing["expenses"]] == [keep["id"]]


# ---------------------------------------------------------------------------
# Missing or unusable IDs
# ---------------------------------------------------------------------------


def test_delete_unknown_expense_returns_404_json(client):
    response = client.delete(item_url(9999))

    assert response.status_code == 404
    assert response.get_json() == {"error": "Expense not found."}


def test_deleting_the_same_expense_twice_returns_404_on_second_attempt(client, make_expense):
    saved = make_expense()

    first_response = client.delete(item_url(saved["id"]))
    second_response = client.delete(item_url(saved["id"]))

    assert first_response.status_code == 200
    assert second_response.status_code == 404
    assert second_response.get_json() == {"error": "Expense not found."}


def test_delete_with_non_integer_id_returns_404(client):
    # Flask's <int:expense_id> converter rejects this before the view runs.
    response = client.delete(item_url("abc"))

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Database failure
# ---------------------------------------------------------------------------


def test_delete_database_error_returns_500(client, make_expense, monkeypatch):
    saved = make_expense()
    monkeypatch.setattr("app.routes.get_db_session", _broken_session)

    response = client.delete(item_url(saved["id"]))

    assert response.status_code == 500
    assert response.get_json() == {
        "error": "Failed to delete expense due to a database error."
    }
