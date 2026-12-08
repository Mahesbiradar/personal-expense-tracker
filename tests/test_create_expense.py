# tests/test_create_expense.py
"""Tests for POST /api/expenses."""

import json
from contextlib import contextmanager

import pytest
from sqlalchemy.exc import SQLAlchemyError

URL = "/api/expenses"
MISSING = object()  # sentinel: remove the field from the payload entirely


def expense_count(client) -> int:
    return client.get(URL).get_json()["total"]


# ---------------------------------------------------------------------------
# Successful creation
# ---------------------------------------------------------------------------

def test_create_expense_returns_201_and_the_saved_expense(client, valid_payload):
    response = client.post(URL, json=valid_payload)

    assert response.status_code == 201
    assert response.get_json() == {
        "id": 1,
        "description": "Lunch",
        "amount": "250.50",
        "category": "Food",
        "expense_date": "2026-01-15",
        "notes": "Office canteen",
    }


def test_created_expense_is_persisted_and_retrievable(client, valid_payload):
    created = client.post(URL, json=valid_payload).get_json()

    fetched = client.get(f"{URL}/{created['id']}")

    assert fetched.status_code == 200
    assert fetched.get_json() == created
    assert expense_count(client) == 1


def test_response_contains_exactly_the_documented_fields(client, valid_payload):
    body = client.post(URL, json=valid_payload).get_json()

    assert set(body) == {"id", "description", "amount", "category", "expense_date", "notes"}


def test_ids_increase_with_each_new_expense(client, valid_payload):
    first = client.post(URL, json=valid_payload).get_json()
    second = client.post(URL, json=valid_payload).get_json()

    assert (first["id"], second["id"]) == (1, 2)
    assert expense_count(client) == 2


def test_client_supplied_id_is_ignored(client, valid_payload):
    valid_payload["id"] = 999

    body = client.post(URL, json=valid_payload).get_json()

    assert body["id"] == 1


def test_surrounding_whitespace_is_trimmed(client, valid_payload):
    valid_payload.update(
        description="  Lunch  ",
        category="  Food ",
        expense_date=" 2026-01-15 ",
        notes="  Office canteen  ",
    )

    body = client.post(URL, json=valid_payload).get_json()

    assert body["description"] == "Lunch"
    assert body["category"] == "Food"
    assert body["expense_date"] == "2026-01-15"
    assert body["notes"] == "Office canteen"


# ---------------------------------------------------------------------------
# Amount handling
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "sent, stored",
    [
        pytest.param("250.50", "250.50", id="string-two-decimals"),
        pytest.param(250.5, "250.50", id="float"),
        pytest.param(100, "100.00", id="integer"),
        pytest.param("10.500", "10.50", id="trailing-zero-is-allowed"),
        pytest.param("0.5", "0.50", id="one-decimal"),
        pytest.param("0.01", "0.01", id="smallest-amount"),
        pytest.param("99999999.99", "99999999.99", id="largest-amount"),
    ],
)
def test_valid_amounts_are_stored_with_two_decimals(client, valid_payload, sent, stored):
    valid_payload["amount"] = sent

    response = client.post(URL, json=valid_payload)

    assert response.status_code == 201
    assert response.get_json()["amount"] == stored


# ---------------------------------------------------------------------------
# Validation failures (400) – nothing may be saved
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
    # description
    pytest.param("description", MISSING, DESC_MSG, id="description-missing"),
    pytest.param("description", "", DESC_MSG, id="description-empty"),
    pytest.param("description", "   ", DESC_MSG, id="description-whitespace-only"),
    pytest.param("description", 123, DESC_MSG, id="description-not-a-string"),
    pytest.param("description", None, DESC_MSG, id="description-null"),
    pytest.param("description", "a" * 151, "Description must not exceed 150 characters.", id="description-too-long"),
    # amount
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
    pytest.param("amount", "0.001", AMOUNT_DECIMALS_MSG, id="amount-fraction-of-a-paisa"),
    pytest.param("amount", "100000000", AMOUNT_MAX_MSG, id="amount-over-maximum"),
    # category
    pytest.param("category", MISSING, CATEGORY_MSG, id="category-missing"),
    pytest.param("category", "", CATEGORY_MSG, id="category-empty"),
    pytest.param("category", "   ", CATEGORY_MSG, id="category-whitespace-only"),
    pytest.param("category", 42, CATEGORY_MSG, id="category-not-a-string"),
    pytest.param("category", "c" * 51, "Category must not exceed 50 characters.", id="category-too-long"),
    # expense_date
    pytest.param("expense_date", MISSING, DATE_REQUIRED_MSG, id="date-missing"),
    pytest.param("expense_date", None, DATE_REQUIRED_MSG, id="date-null"),
    pytest.param("expense_date", 20260115, DATE_REQUIRED_MSG, id="date-not-a-string"),
    pytest.param("expense_date", "2026-1-5", DATE_REQUIRED_MSG, id="date-wrong-length"),
    pytest.param("expense_date", "", DATE_REQUIRED_MSG, id="date-empty"),
    pytest.param("expense_date", "2026-02-30", DATE_INVALID_MSG, id="date-impossible-day"),
    pytest.param("expense_date", "2025-02-29", DATE_INVALID_MSG, id="date-leap-day-in-non-leap-year"),
    pytest.param("expense_date", "15-01-2026", DATE_INVALID_MSG, id="date-wrong-order"),
    pytest.param("expense_date", "2026/01/15", DATE_INVALID_MSG, id="date-wrong-separator"),
    # notes
    pytest.param("notes", 123, "Notes must be a string.", id="notes-not-a-string"),
    pytest.param("notes", "n" * 501, "Notes must not exceed 500 characters.", id="notes-too-long"),
]


@pytest.mark.parametrize("field, value, message", INVALID_FIELD_CASES)
def test_invalid_field_is_rejected_with_400(client, valid_payload, field, value, message):
    if value is MISSING:
        valid_payload.pop(field)
    else:
        valid_payload[field] = value

    response = client.post(URL, json=valid_payload)

    assert response.status_code == 400
    assert response.get_json() == {"error": message}
    assert expense_count(client) == 0  # a rejected request must save nothing


# ---------------------------------------------------------------------------
# Boundaries that must be accepted
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "field, value",
    [
        pytest.param("description", "d" * 150, id="description-150-chars"),
        pytest.param("category", "c" * 50, id="category-50-chars"),
        pytest.param("notes", "n" * 500, id="notes-500-chars"),
        pytest.param("expense_date", "2024-02-29", id="valid-leap-day"),
    ],
)
def test_values_at_the_limit_are_accepted(client, valid_payload, field, value):
    valid_payload[field] = value

    response = client.post(URL, json=valid_payload)

    assert response.status_code == 201
    assert response.get_json()[field] == value


# ---------------------------------------------------------------------------
# Optional notes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "notes",
    [
        pytest.param(MISSING, id="omitted"),
        pytest.param(None, id="null"),
        pytest.param("", id="empty-string"),
        pytest.param("    ", id="whitespace-only"),
    ],
)
def test_empty_notes_are_stored_as_null(client, valid_payload, notes):
    if notes is MISSING:
        valid_payload.pop("notes")
    else:
        valid_payload["notes"] = notes

    response = client.post(URL, json=valid_payload)

    assert response.status_code == 201
    assert response.get_json()["notes"] is None


# ---------------------------------------------------------------------------
# Malformed requests
# ---------------------------------------------------------------------------

def test_request_without_json_content_type_is_rejected(client, valid_payload):
    response = client.post(URL, data=json.dumps(valid_payload))  # no Content-Type header

    assert response.status_code == 400
    assert response.get_json() == {"error": "Content-Type must be application/json."}


def test_form_encoded_body_is_rejected(client):
    response = client.post(URL, data={"description": "Lunch"})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Content-Type must be application/json."}


def test_malformed_json_is_rejected(client):
    response = client.post(URL, data="{not valid json", content_type="application/json")

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid or malformed JSON payload."}


@pytest.mark.parametrize("body", [[1, 2, 3], "just a string", 42], ids=["list", "string", "number"])
def test_json_body_that_is_not_an_object_is_rejected(client, body):
    response = client.post(URL, json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": "Invalid or malformed JSON payload."}


def test_empty_object_is_rejected(client):
    response = client.post(URL, json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": DESC_MSG}  # first missing field is reported
    assert expense_count(client) == 0


# ---------------------------------------------------------------------------
# Database failure
# ---------------------------------------------------------------------------

def test_database_error_returns_500(client, valid_payload, monkeypatch):
    @contextmanager
    def broken_session():
        raise SQLAlchemyError("simulated database outage")
        yield  # pragma: no cover - makes this a generator

    monkeypatch.setattr("app.routes.get_db_session", broken_session)

    response = client.post(URL, json=valid_payload)

    assert response.status_code == 500
    assert response.get_json() == {"error": "Failed to save expense due to a database error."}