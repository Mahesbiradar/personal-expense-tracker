# tests/test_update_expense.py
"""Tests for PUT /api/expenses/<id>.

PUT is a full replacement: every field except notes is required, and an
omitted or empty notes value clears the stored notes.
"""

import json
import time
from contextlib import contextmanager

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models import Expense

LIST_URL = "/api/expenses"
MISSING = object()  # sentinel: remove the field from the payload entirely


def item_url(expense_id) -> str:
    return f"{LIST_URL}/{expense_id}"


@pytest.fixture
def existing(make_expense):
    """An expense already in the database, to be updated by the tests."""
    return make_expense(
        description="Old description",
        amount="100.00",
        category="Old category",
        expense_date="2026-01-01",
        notes="Old notes",
    )


@pytest.fixture
def update_payload():
    """A complete, valid replacement body that differs from `existing`."""
    return {
        "description": "New description",
        "amount": "250.50",
        "category": "New category",
        "expense_date": "2026-02-15",
        "notes": "New notes",
    }


def stored(client, expense_id):
    return client.get(item_url(expense_id)).get_json()


# ---------------------------------------------------------------------------
# Successful updates
# ---------------------------------------------------------------------------

def test_update_returns_200_and_the_updated_expense(client, existing, update_payload):
    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 200
    assert response.get_json() == {"id": existing["id"], **update_payload}


def test_update_is_persisted(client, existing, update_payload):
    client.put(item_url(existing["id"]), json=update_payload)

    assert stored(client, existing["id"]) == {"id": existing["id"], **update_payload}


def test_update_does_not_create_or_remove_expenses(client, existing, update_payload):
    client.put(item_url(existing["id"]), json=update_payload)

    assert client.get(LIST_URL).get_json()["total"] == 1


def test_update_leaves_other_expenses_untouched(client, make_expense, update_payload):
    other_before = make_expense(description="Bystander", amount="75.00")
    target = make_expense(description="Target")

    client.put(item_url(target["id"]), json=update_payload)

    assert stored(client, other_before["id"]) == other_before


def test_update_accepts_identical_data(client, existing):
    payload = {k: v for k, v in existing.items() if k != "id"}

    response = client.put(item_url(existing["id"]), json=payload)

    assert response.status_code == 200
    assert response.get_json() == existing


def test_id_in_the_body_is_ignored(client, existing, update_payload):
    update_payload["id"] = 999

    body = client.put(item_url(existing["id"]), json=update_payload).get_json()

    assert body["id"] == existing["id"]
    assert client.get(item_url(999)).status_code == 404


def test_surrounding_whitespace_is_trimmed(client, existing, update_payload):
    update_payload.update(
        description="  Trimmed  ",
        category="  Cat ",
        expense_date=" 2026-03-03 ",
        notes="  note  ",
    )

    body = client.put(item_url(existing["id"]), json=update_payload).get_json()

    assert body["description"] == "Trimmed"
    assert body["category"] == "Cat"
    assert body["expense_date"] == "2026-03-03"
    assert body["notes"] == "note"


@pytest.mark.parametrize(
    "sent, expected",
    [
        pytest.param("250.50", "250.50", id="string"),
        pytest.param(99.5, "99.50", id="float"),
        pytest.param(40, "40.00", id="integer"),
        pytest.param("0.01", "0.01", id="smallest"),
        pytest.param("99999999.99", "99999999.99", id="largest"),
    ],
)
def test_valid_amounts_are_stored_with_two_decimals(client, existing, update_payload, sent, expected):
    update_payload["amount"] = sent

    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 200
    assert response.get_json()["amount"] == expected


@pytest.mark.parametrize(
    "field, value",
    [
        pytest.param("description", "d" * 150, id="description-150-chars"),
        pytest.param("category", "c" * 50, id="category-50-chars"),
        pytest.param("notes", "n" * 500, id="notes-500-chars"),
        pytest.param("expense_date", "2024-02-29", id="valid-leap-day"),
    ],
)
def test_values_at_the_limit_are_accepted(client, existing, update_payload, field, value):
    update_payload[field] = value

    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 200
    assert response.get_json()[field] == value


def test_update_sets_notes_on_an_expense_that_had_none(client, make_expense, update_payload):
    no_notes = make_expense(notes=None)

    body = client.put(item_url(no_notes["id"]), json=update_payload).get_json()

    assert body["notes"] == "New notes"


@pytest.mark.parametrize(
    "notes",
    [
        pytest.param(MISSING, id="omitted"),
        pytest.param(None, id="null"),
        pytest.param("", id="empty-string"),
        pytest.param("   ", id="whitespace-only"),
    ],
)
def test_empty_notes_clear_the_stored_notes(client, existing, update_payload, notes):
    if notes is MISSING:
        update_payload.pop("notes")
    else:
        update_payload["notes"] = notes

    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 200
    assert response.get_json()["notes"] is None
    assert stored(client, existing["id"])["notes"] is None


def test_update_refreshes_updated_at_but_keeps_created_at(client, existing, update_payload):
    def timestamps():
        with SessionLocal() as session:
            row = session.get(Expense, existing["id"])
            return row.created_at, row.updated_at

    created_before, updated_before = timestamps()
    time.sleep(0.05)  # make sure the clock moves between the two transactions

    client.put(item_url(existing["id"]), json=update_payload)

    created_after, updated_after = timestamps()
    assert created_after == created_before
    assert updated_after > updated_before


# ---------------------------------------------------------------------------
# Validation failures (400) – the stored expense must stay unchanged
# ---------------------------------------------------------------------------

DESC_MSG = "Description is required and must be a non-empty string."
AMOUNT_REQUIRED_MSG = "Amount is required and must be a valid number."
AMOUNT_NUMERIC_MSG = "Amount must be a valid numeric value."
AMOUNT_POSITIVE_MSG = "Amount must be greater than zero."
AMOUNT_DECIMALS_MSG = "Amount must not have more than 2 decimal places."
AMOUNT_MAX_MSG = "Amount must not exceed 99,999,999.99."
CATEGORY_MSG = "Category is required and must be a non-empty string."
DATE_REQUIRED_MSG = "Expense date is required in YYYY-MM-DD format."
DATE_INVALID_MSG = "Invalid expense_date. Use a valid calendar date in YYYY-MM-DD format."

INVALID_FIELD_CASES = [
    pytest.param("description", MISSING, DESC_MSG, id="description-missing"),
    pytest.param("description", "", DESC_MSG, id="description-empty"),
    pytest.param("description", "   ", DESC_MSG, id="description-whitespace-only"),
    pytest.param("description", 123, DESC_MSG, id="description-not-a-string"),
    pytest.param("description", None, DESC_MSG, id="description-null"),
    pytest.param("description", "a" * 151, "Description must not exceed 150 characters.", id="description-too-long"),
    pytest.param("amount", MISSING, AMOUNT_REQUIRED_MSG, id="amount-missing"),
    pytest.param("amount", None, AMOUNT_REQUIRED_MSG, id="amount-null"),
    pytest.param("amount", True, AMOUNT_REQUIRED_MSG, id="amount-boolean"),
    pytest.param("amount", "abc", AMOUNT_NUMERIC_MSG, id="amount-not-numeric"),
    pytest.param("amount", "", AMOUNT_NUMERIC_MSG, id="amount-empty-string"),
    pytest.param("amount", 0, AMOUNT_POSITIVE_MSG, id="amount-zero"),
    pytest.param("amount", -5, AMOUNT_POSITIVE_MSG, id="amount-negative"),
    pytest.param("amount", "NaN", AMOUNT_POSITIVE_MSG, id="amount-nan"),
    pytest.param("amount", "Infinity", AMOUNT_POSITIVE_MSG, id="amount-infinity"),
    pytest.param("amount", "200.567", AMOUNT_DECIMALS_MSG, id="amount-three-decimals"),
    pytest.param("amount", "100000000", AMOUNT_MAX_MSG, id="amount-over-maximum"),
    pytest.param("category", MISSING, CATEGORY_MSG, id="category-missing"),
    pytest.param("category", "", CATEGORY_MSG, id="category-empty"),
    pytest.param("category", "   ", CATEGORY_MSG, id="category-whitespace-only"),
    pytest.param("category", 42, CATEGORY_MSG, id="category-not-a-string"),
    pytest.param("category", "c" * 51, "Category must not exceed 50 characters.", id="category-too-long"),
    pytest.param("expense_date", MISSING, DATE_REQUIRED_MSG, id="date-missing"),
    pytest.param("expense_date", None, DATE_REQUIRED_MSG, id="date-null"),
    pytest.param("expense_date", 20260115, DATE_REQUIRED_MSG, id="date-not-a-string"),
    pytest.param("expense_date", "2026-1-5", DATE_REQUIRED_MSG, id="date-wrong-length"),
    pytest.param("expense_date", "2026-02-30", DATE_INVALID_MSG, id="date-impossible-day"),
    pytest.param("expense_date", "15-01-2026", DATE_INVALID_MSG, id="date-wrong-order"),
    pytest.param("expense_date", "2026/01/15", DATE_INVALID_MSG, id="date-wrong-separator"),
    pytest.param("notes", 123, "Notes must be a string.", id="notes-not-a-string"),
    pytest.param("notes", "n" * 501, "Notes must not exceed 500 characters.", id="notes-too-long"),
]


@pytest.mark.parametrize("field, value, message", INVALID_FIELD_CASES)
def test_invalid_field_is_rejected_and_nothing_changes(
    client, existing, update_payload, field, value, message
):
    if value is MISSING:
        update_payload.pop(field)
    else:
        update_payload[field] = value

    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 400
    assert response.get_json() == {"error": message}
    assert stored(client, existing["id"]) == existing


# ---------------------------------------------------------------------------
# Malformed requests
# ---------------------------------------------------------------------------

def test_request_without_json_content_type_is_rejected(client, existing, update_payload):
    response = client.put(item_url(existing["id"]), data=json.dumps(update_payload))

    assert response.status_code == 400
    assert response.get_json() == {"error": "Content-Type must be application/json."}
    assert stored(client, existing["id"]) == existing


def test_malformed_json_is_rejected(client, existing):
    response = client.put(item_url(existing["id"]), data="{not valid json", content_type="application/json")

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid or malformed JSON payload."}


@pytest.mark.parametrize("body", [[1, 2, 3], "just a string", 42], ids=["list", "string", "number"])
def test_json_body_that_is_not_an_object_is_rejected(client, existing, body):
    response = client.put(item_url(existing["id"]), json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid or malformed JSON payload."}


def test_empty_object_is_rejected(client, existing):
    response = client.put(item_url(existing["id"]), json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": DESC_MSG}
    assert stored(client, existing["id"]) == existing


# ---------------------------------------------------------------------------
# Unknown or unusable IDs
# ---------------------------------------------------------------------------

def test_update_unknown_expense_returns_404_and_creates_nothing(client, update_payload):
    response = client.put(item_url(999), json=update_payload)

    assert response.status_code == 404
    assert response.get_json() == {"error": "Expense not found."}
    assert client.get(LIST_URL).get_json()["total"] == 0


def test_validation_runs_before_the_existence_check(client):
    # An invalid body for a missing expense reports the validation problem (400), not 404
    response = client.put(item_url(999), json={"description": ""})

    assert response.status_code == 400
    assert response.get_json() == {"error": DESC_MSG}


@pytest.mark.parametrize("bad_id", ["abc", "-1", "1.5"], ids=["letters", "negative", "decimal"])
def test_update_with_a_non_integer_id_returns_404(client, update_payload, bad_id):
    response = client.put(item_url(bad_id), json=update_payload)

    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Database failure
# ---------------------------------------------------------------------------

def test_database_error_returns_500(client, existing, update_payload, monkeypatch):
    @contextmanager
    def broken_session():
        raise SQLAlchemyError("simulated database outage")
        yield  # pragma: no cover - makes this a generator

    monkeypatch.setattr("app.routes.get_db_session", broken_session)

    response = client.put(item_url(existing["id"]), json=update_payload)

    assert response.status_code == 500
    assert response.get_json() == {"error": "Failed to update expense due to a database error."}