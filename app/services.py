"""Business logic: accounts, login, deposits and transfers.

Every function takes an open sqlite3 connection as its first argument, so
the same code is used by the web app and by the integration tests.
"""

from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from . import fees
from .errors import (
    AccountLockedError,
    AuthError,
    InsufficientFundsError,
    LimitExceededError,
    NotFoundError,
    ValidationError,
)
from .validators import normalize_phone, parse_amount, validate_name, validate_pin

MAX_FAILED_ATTEMPTS = 3

# pbkdf2 works on every Python build. The default (scrypt) is missing from
# Python builds linked against LibreSSL, such as the macOS system Python.
PIN_HASH_METHOD = "pbkdf2:sha256"


def _now(now=None):
    return now or datetime.now(timezone.utc)


# ---------------------------------------------------------------- accounts

def register_account(db, name, phone, pin, pin_confirm, now=None):
    """Create an account with a zero balance and return its id."""
    name = validate_name(name)
    phone = normalize_phone(phone)
    validate_pin(pin)
    if pin != pin_confirm:
        raise ValidationError("The two PINs do not match.")
    if find_account_by_phone(db, phone) is not None:
        raise ValidationError("An account with this phone number already exists.")

    cur = db.execute(
        "INSERT INTO accounts (phone, name, pin_hash, created_at) VALUES (?, ?, ?, ?)",
        (phone, name, generate_password_hash(pin, method=PIN_HASH_METHOD), _now(now).isoformat()),
    )
    db.commit()
    return cur.lastrowid


def get_account(db, account_id):
    row = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if row is None:
        raise NotFoundError("Account not found.")
    return row


def find_account_by_phone(db, phone):
    return db.execute("SELECT * FROM accounts WHERE phone = ?", (phone,)).fetchone()


def _check_pin(db, account, pin):
    """Verify a PIN, counting failures and locking after MAX_FAILED_ATTEMPTS."""
    if account["locked"]:
        raise AccountLockedError(
            "This account is locked after too many wrong PINs. Contact customer service."
        )
    if check_password_hash(account["pin_hash"], pin or ""):
        db.execute("UPDATE accounts SET failed_attempts = 0 WHERE id = ?", (account["id"],))
        db.commit()
        return

    attempts = account["failed_attempts"] + 1
    locked = 1 if attempts >= MAX_FAILED_ATTEMPTS else 0
    db.execute(
        "UPDATE accounts SET failed_attempts = ?, locked = ? WHERE id = ?",
        (attempts, locked, account["id"]),
    )
    db.commit()
    if locked:
        raise AccountLockedError(
            "Wrong PIN entered 3 times. The account is now locked."
        )
    remaining = MAX_FAILED_ATTEMPTS - attempts
    raise AuthError(f"Wrong PIN. {remaining} attempt(s) left before the account is locked.")


def authenticate(db, phone, pin):
    """Return the account if the phone number and PIN are correct."""
    try:
        phone = normalize_phone(phone)
    except ValidationError:
        raise AuthError("Incorrect phone number or PIN.") from None
    account = find_account_by_phone(db, phone)
    if account is None:
        raise AuthError("Incorrect phone number or PIN.")
    _check_pin(db, account, pin)
    return get_account(db, account["id"])


# ---------------------------------------------------------------- money

def deposit(db, account_id, amount, now=None):
    """Add money to an account (simulates a cash-in at an agent)."""
    amount = parse_amount(amount, fees.MIN_DEPOSIT, fees.MAX_DEPOSIT)
    get_account(db, account_id)
    db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, account_id))
    db.execute(
        "INSERT INTO transactions (kind, sender_id, receiver_id, amount, fee, created_at) "
        "VALUES ('DEPOSIT', NULL, ?, ?, 0, ?)",
        (account_id, amount, _now(now).isoformat()),
    )
    db.commit()
    return get_account(db, account_id)["balance"]


def sent_today(db, account_id, now=None):
    """Total amount (excluding fees) the account has sent on the current UTC day."""
    day = _now(now).date().isoformat()
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM transactions "
        "WHERE kind = 'TRANSFER' AND sender_id = ? AND substr(created_at, 1, 10) = ?",
        (account_id, day),
    ).fetchone()
    return row["total"]


def quote_transfer(db, sender_id, recipient_phone, amount, now=None):
    """Check every transfer rule and return the details to confirm.

    Nothing is changed in the database.
    """
    sender = get_account(db, sender_id)
    recipient_phone = normalize_phone(recipient_phone)
    amount = parse_amount(amount, fees.MIN_TRANSFER, fees.MAX_TRANSFER)

    if recipient_phone == sender["phone"]:
        raise ValidationError("You cannot send money to your own number.")
    recipient = find_account_by_phone(db, recipient_phone)
    if recipient is None:
        raise NotFoundError("No account is registered with this number.")

    already_sent = sent_today(db, sender_id, now)
    if already_sent + amount > fees.DAILY_SEND_LIMIT:
        remaining = fees.DAILY_SEND_LIMIT - already_sent
        raise LimitExceededError(
            f"This exceeds your daily limit. You can still send {remaining:,} FCFA today."
        )

    fee = fees.transfer_fee(amount)
    total = amount + fee
    if sender["balance"] < total:
        raise InsufficientFundsError(
            f"Insufficient balance. You need {total:,} FCFA (amount {amount:,} + fee {fee:,})."
        )

    return {
        "recipient_id": recipient["id"],
        "recipient_name": recipient["name"],
        "recipient_phone": recipient["phone"],
        "amount": amount,
        "fee": fee,
        "total": total,
    }


def execute_transfer(db, sender_id, recipient_phone, amount, pin, now=None):
    """Confirm a transfer with the sender's PIN and move the money."""
    sender = get_account(db, sender_id)
    _check_pin(db, sender, pin)
    quote = quote_transfer(db, sender_id, recipient_phone, amount, now)

    try:
        db.execute(
            "UPDATE accounts SET balance = balance - ? WHERE id = ?",
            (quote["total"], sender_id),
        )
        db.execute(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            (quote["amount"], quote["recipient_id"]),
        )
        cur = db.execute(
            "INSERT INTO transactions (kind, sender_id, receiver_id, amount, fee, created_at) "
            "VALUES ('TRANSFER', ?, ?, ?, ?, ?)",
            (sender_id, quote["recipient_id"], quote["amount"], quote["fee"],
             _now(now).isoformat()),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        **quote,
        "reference": f"TX{cur.lastrowid:06d}",
        "new_balance": get_account(db, sender_id)["balance"],
    }


def history(db, account_id):
    """Return the account's transactions, newest first, from its point of view."""
    rows = db.execute(
        "SELECT t.*, s.name AS sender_name, s.phone AS sender_phone, "
        "r.name AS receiver_name, r.phone AS receiver_phone "
        "FROM transactions t "
        "LEFT JOIN accounts s ON s.id = t.sender_id "
        "JOIN accounts r ON r.id = t.receiver_id "
        "WHERE t.sender_id = ? OR t.receiver_id = ? "
        "ORDER BY t.id DESC",
        (account_id, account_id),
    ).fetchall()

    items = []
    for row in rows:
        if row["kind"] == "DEPOSIT":
            label, other, change = "Deposit", "", row["amount"]
        elif row["sender_id"] == account_id:
            label = "Sent"
            other = f"{row['receiver_name']} ({row['receiver_phone']})"
            change = -(row["amount"] + row["fee"])
        else:
            label = "Received"
            other = f"{row['sender_name']} ({row['sender_phone']})"
            change = row["amount"]
        items.append({
            "reference": f"TX{row['id']:06d}",
            "type": label,
            "counterparty": other,
            "amount": row["amount"],
            "fee": row["fee"] if label == "Sent" else 0,
            "change": change,
            "date": row["created_at"][:16].replace("T", " "),
        })
    return items
