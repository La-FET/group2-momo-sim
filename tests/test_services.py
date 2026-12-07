"""Integration tests: business logic working with a real SQLite database."""

from datetime import timedelta

import pytest

from app import services
from app.errors import (
    AccountLockedError,
    AuthError,
    InsufficientFundsError,
    LimitExceededError,
    NotFoundError,
    ValidationError,
)
from conftest import ALICE, BOB, FIXED_NOW, make_account

pytestmark = pytest.mark.integration


def balance(db, account_id):
    return services.get_account(db, account_id)["balance"]


# ---------- registration ----------

def test_register_creates_account_with_zero_balance(db):
    account_id = services.register_account(db, "Carl Kange", "+237 650 111 222", "9142", "9142")
    account = services.get_account(db, account_id)
    assert account["phone"] == "650111222"
    assert account["balance"] == 0


def test_register_stores_pin_hashed_not_plain(db):
    account_id = services.register_account(db, "Carl Kange", "650111222", "9142", "9142")
    assert services.get_account(db, account_id)["pin_hash"] != "9142"


def test_register_rejects_duplicate_phone(db, alice):
    with pytest.raises(ValidationError, match="already exists"):
        services.register_account(db, "Someone Else", ALICE["phone"], "1357", "1357")


def test_register_rejects_mismatched_pins(db):
    with pytest.raises(ValidationError, match="do not match"):
        services.register_account(db, "Carl Kange", "650111222", "9142", "9143")


# ---------- login and account locking (state transitions) ----------

def test_authenticate_with_correct_pin(db, alice):
    account = services.authenticate(db, ALICE["phone"], ALICE["pin"])
    assert account["id"] == alice


def test_authenticate_unknown_phone_gives_generic_error(db):
    with pytest.raises(AuthError, match="Incorrect phone number or PIN"):
        services.authenticate(db, "655555555", "1357")


def test_two_wrong_pins_then_correct_pin_still_logs_in(db, alice):
    for _ in range(2):
        with pytest.raises(AuthError):
            services.authenticate(db, ALICE["phone"], "0001")
    account = services.authenticate(db, ALICE["phone"], ALICE["pin"])
    assert account["failed_attempts"] == 0


def test_third_wrong_pin_locks_account(db, alice):
    for _ in range(2):
        with pytest.raises(AuthError):
            services.authenticate(db, ALICE["phone"], "0001")
    with pytest.raises(AccountLockedError):
        services.authenticate(db, ALICE["phone"], "0001")
    assert services.get_account(db, alice)["locked"] == 1


def test_locked_account_rejects_correct_pin(db, alice):
    for _ in range(3):
        with pytest.raises((AuthError, AccountLockedError)):
            services.authenticate(db, ALICE["phone"], "0001")
    with pytest.raises(AccountLockedError):
        services.authenticate(db, ALICE["phone"], ALICE["pin"])


# ---------- deposits ----------

def test_deposit_increases_balance_and_records_transaction(db, bob):
    new_balance = services.deposit(db, bob, "20 000", now=FIXED_NOW)
    assert new_balance == 20_000
    assert services.history(db, bob)[0]["type"] == "Deposit"


@pytest.mark.parametrize("amount", [99, 500_001])
def test_deposit_outside_limits_is_rejected_and_balance_unchanged(db, bob, amount):
    with pytest.raises(ValidationError):
        services.deposit(db, bob, amount)
    assert balance(db, bob) == 0


# ---------- transfers ----------

def test_transfer_moves_amount_and_charges_fee(db, alice, bob):
    receipt = services.execute_transfer(db, alice, BOB["phone"], 10_000, ALICE["pin"],
                                        now=FIXED_NOW)
    assert receipt["fee"] == 150
    assert balance(db, alice) == 100_000 - 10_150
    assert balance(db, bob) == 10_000
    assert receipt["new_balance"] == 89_850


def test_transfer_with_balance_exactly_equal_to_total_succeeds(db, bob):
    sender = make_account(db, {"name": "Exact Payer", "phone": "655000003", "pin": "2468"},
                          balance=5_050)
    services.execute_transfer(db, sender, BOB["phone"], 5_000, "2468", now=FIXED_NOW)
    assert balance(db, sender) == 0


def test_transfer_one_fcfa_short_is_rejected(db, bob):
    sender = make_account(db, {"name": "Short Payer", "phone": "655000004", "pin": "2468"},
                          balance=5_049)
    with pytest.raises(InsufficientFundsError):
        services.execute_transfer(db, sender, BOB["phone"], 5_000, "2468", now=FIXED_NOW)
    assert balance(db, sender) == 5_049
    assert balance(db, bob) == 0


def test_transfer_to_own_number_is_rejected(db, alice):
    with pytest.raises(ValidationError, match="own number"):
        services.quote_transfer(db, alice, ALICE["phone"], 1_000)


def test_transfer_to_unregistered_number_is_rejected(db, alice):
    with pytest.raises(NotFoundError):
        services.quote_transfer(db, alice, "655999999", 1_000)


def test_transfer_with_wrong_pin_moves_no_money(db, alice, bob):
    with pytest.raises(AuthError):
        services.execute_transfer(db, alice, BOB["phone"], 1_000, "0001", now=FIXED_NOW)
    assert balance(db, alice) == 100_000
    assert balance(db, bob) == 0


def test_quote_does_not_change_balances(db, alice, bob):
    quote = services.quote_transfer(db, alice, BOB["phone"], 30_000, now=FIXED_NOW)
    assert quote["total"] == 30_300
    assert balance(db, alice) == 100_000


# ---------- daily limit ----------

@pytest.fixture
def rich(db):
    return make_account(db, {"name": "Rich Sender", "phone": "655000005", "pin": "1357"},
                        balance=2_000_000)


def test_sending_exactly_the_daily_limit_is_allowed(db, rich, bob):
    services.execute_transfer(db, rich, BOB["phone"], 500_000, "1357", now=FIXED_NOW)
    services.execute_transfer(db, rich, BOB["phone"], 500_000, "1357", now=FIXED_NOW)
    assert services.sent_today(db, rich, now=FIXED_NOW) == 1_000_000


def test_sending_over_the_daily_limit_is_rejected(db, rich, bob):
    services.execute_transfer(db, rich, BOB["phone"], 500_000, "1357", now=FIXED_NOW)
    services.execute_transfer(db, rich, BOB["phone"], 499_999, "1357", now=FIXED_NOW)
    with pytest.raises(LimitExceededError, match="still send 1 FCFA"):
        services.quote_transfer(db, rich, BOB["phone"], 100, now=FIXED_NOW)


def test_daily_limit_resets_the_next_day(db, rich, bob):
    services.execute_transfer(db, rich, BOB["phone"], 500_000, "1357", now=FIXED_NOW)
    services.execute_transfer(db, rich, BOB["phone"], 500_000, "1357", now=FIXED_NOW)
    tomorrow = FIXED_NOW + timedelta(days=1)
    services.execute_transfer(db, rich, BOB["phone"], 1_000, "1357", now=tomorrow)
    assert services.sent_today(db, rich, now=tomorrow) == 1_000


# ---------- history and consistency ----------

def test_history_shows_each_side_of_a_transfer(db, alice, bob):
    services.execute_transfer(db, alice, BOB["phone"], 2_000, ALICE["pin"], now=FIXED_NOW)
    sent = services.history(db, alice)[0]
    received = services.history(db, bob)[0]
    assert (sent["type"], sent["change"]) == ("Sent", -2_050)
    assert (received["type"], received["change"]) == ("Received", 2_000)


def test_money_is_conserved_across_transfers(db, alice, bob):
    """Deposits = balances + fees collected. No money is created or lost."""
    services.execute_transfer(db, alice, BOB["phone"], 30_000, ALICE["pin"], now=FIXED_NOW)
    services.execute_transfer(db, bob, ALICE["phone"], 4_000, BOB["pin"], now=FIXED_NOW)
    total_balances = balance(db, alice) + balance(db, bob)
    fees_collected = db.execute("SELECT SUM(fee) FROM transactions").fetchone()[0]
    assert total_balances + fees_collected == 100_000
