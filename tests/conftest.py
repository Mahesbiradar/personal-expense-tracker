# tests/conftest.py
"""
Shared pytest fixtures.

Isolation strategy
------------------
* Tests run against a SEPARATE PostgreSQL database named in TEST_DATABASE_URL.
* The app's SessionLocal is re-bound to that database before any test runs,
  so every route (which uses get_db_session -> SessionLocal) hits the test DB.
* A safety guard aborts the whole run if the test URL looks like the real one.
* The expenses table is emptied before every test, so tests never affect
  each other and IDs always start from 1.
"""

import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv not installed: rely on real environment variables
    pass

from app import create_app
from app.config import DATABASE_URL
from app.database import SessionLocal
from app.models import Base, Expense

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


def _target(url: str):
    """Identify a database by host, port and name (ignores credentials)."""
    parsed = make_url(url)
    return (parsed.host, parsed.port, parsed.database)


def _assert_safe_test_database() -> None:
    """Abort the entire test run rather than risk touching real data."""
    if not TEST_DATABASE_URL:
        pytest.exit(
            "TEST_DATABASE_URL is not set. Add it to your .env file, pointing at a "
            "separate database such as expense_tracker_test.",
            returncode=2,
        )

    test_db_name = make_url(TEST_DATABASE_URL).database or ""

    if _target(TEST_DATABASE_URL) == _target(DATABASE_URL):
        pytest.exit(
            "TEST_DATABASE_URL points at the same database as DATABASE_URL. "
            "Refusing to run tests against your real data.",
            returncode=2,
        )

    if "test" not in test_db_name.lower():
        pytest.exit(
            f"Test database name '{test_db_name}' does not contain 'test'. "
            "Refusing to run as a safety precaution.",
            returncode=2,
        )


@pytest.fixture(scope="session")
def test_engine():
    """Create the test engine, point the app at it, and build the schema once."""
    _assert_safe_test_database()

    engine = create_engine(TEST_DATABASE_URL)
    SessionLocal.configure(bind=engine)  # app sessions now use the test database
    Base.metadata.create_all(bind=engine)

    yield engine

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(test_engine):
    """Start every test with an empty expenses table and IDs reset to 1."""
    with test_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE expenses RESTART IDENTITY"))
    yield


@pytest.fixture(scope="session")
def app(test_engine):
    flask_app = create_app()
    flask_app.config.update(TESTING=True)
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def valid_payload():
    """A fresh, valid request body for POST/PUT (new dict each test)."""
    return {
        "description": "Lunch",
        "amount": "250.50",
        "category": "Food",
        "expense_date": "2026-01-15",
        "notes": "Office canteen",
    }


@pytest.fixture
def make_expense(test_engine):
    """
    Insert an expense straight into the test database (bypassing the API),
    so retrieval/update/delete/summary tests don't depend on the create endpoint.
    Returns a dict shaped like the API's JSON for that expense.
    """

    def _make(
        description="Lunch",
        amount="100.00",
        category="Food",
        expense_date="2026-01-15",
        notes=None,
    ):
        if isinstance(expense_date, str):
            expense_date = date.fromisoformat(expense_date)

        with SessionLocal() as session:
            expense = Expense(
                description=description,
                amount=Decimal(str(amount)),
                category=category,
                expense_date=expense_date,
                notes=notes,
            )
            session.add(expense)
            session.commit()
            session.refresh(expense)
            return {
                "id": expense.id,
                "description": expense.description,
                "amount": f"{expense.amount:.2f}",
                "category": expense.category,
                "expense_date": expense.expense_date.isoformat(),
                "notes": expense.notes,
            }

    return _make