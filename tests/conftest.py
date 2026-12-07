"""Shared fixtures. Every test gets a fresh, empty database."""

from datetime import datetime, timezone

import pytest

from app import create_app, services
from app.db import connect, create_schema

# A fixed moment, so tests that depend on "today" always behave the same.
FIXED_NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)

ALICE = {"name": "Alice Ngono", "phone": "677000001", "pin": "4821"}
BOB = {"name": "Bob Tabi", "phone": "699000002", "pin": "7350"}


@pytest.fixture
def db():
    """In-memory database for integration tests."""
    conn = connect(":memory:")
    create_schema(conn)
    yield conn
    conn.close()


def make_account(db, person, balance=0):
    account_id = services.register_account(
        db, person["name"], person["phone"], person["pin"], person["pin"], now=FIXED_NOW
    )
    if balance:
        # Deposits are capped per operation, so add the balance in chunks.
        remaining = balance
        while remaining > 0:
            chunk = min(remaining, 500_000)
            services.deposit(db, account_id, chunk, now=FIXED_NOW)
            remaining -= chunk
    return account_id


@pytest.fixture
def alice(db):
    return make_account(db, ALICE, balance=100_000)


@pytest.fixture
def bob(db):
    return make_account(db, BOB)


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "test.sqlite3"),
    })


@pytest.fixture
def client(app):
    return app.test_client()
