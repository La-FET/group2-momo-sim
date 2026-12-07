"""Unit tests for form validation (equivalence partitions and boundaries)."""

import pytest

from app.errors import ValidationError
from app.validators import normalize_phone, parse_amount, validate_name, validate_pin

pytestmark = pytest.mark.unit


# ---------- phone numbers ----------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("677123456", "677123456"),
        ("+237 677 12 34 56", "677123456"),
        ("237677123456", "677123456"),
        ("677-123-456", "677123456"),
    ],
)
def test_normalize_phone_accepts_valid_formats(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "577123456",      # does not start with 6
        "67712345",       # 8 digits, one too few
        "6771234567",     # 10 digits, one too many
        "67712345a",      # contains a letter
        "",               # empty
        "+33677123456",   # foreign country code
        None,             # missing
    ],
)
def test_normalize_phone_rejects_invalid_numbers(raw):
    with pytest.raises(ValidationError):
        normalize_phone(raw)


# ---------- PIN ----------

def test_validate_pin_accepts_four_different_digits():
    assert validate_pin("4821") == "4821"


@pytest.mark.parametrize(
    "pin",
    [
        "482",     # 3 digits, one too few
        "48210",   # 5 digits, one too many
        "48a1",    # not all digits
        "0000",    # same digit repeated
        "",        # empty
        None,      # missing
    ],
)
def test_validate_pin_rejects_invalid_pins(pin):
    with pytest.raises(ValidationError):
        validate_pin(pin)


# ---------- name ----------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Ange Daina", "Ange Daina"),
        ("  Enow   Ayuk-Obi  ", "Enow Ayuk-Obi"),   # extra spaces removed
        ("Jo", "Jo"),                              # minimum length 2
        ("A" * 50, "A" * 50),                      # maximum length 50
    ],
)
def test_validate_name_accepts_valid_names(raw, expected):
    assert validate_name(raw) == expected


@pytest.mark.parametrize("raw", ["J", "A" * 51, "John3", "", None])
def test_validate_name_rejects_invalid_names(raw):
    with pytest.raises(ValidationError):
        validate_name(raw)


# ---------- amounts ----------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("100", 100),        # lower boundary
        ("5 000", 5000),     # spaces allowed
        ("12,500", 12500),   # thousands separator allowed
        ("500000", 500000),  # upper boundary
        (2500, 2500),        # already an int
    ],
)
def test_parse_amount_accepts_valid_amounts(raw, expected):
    assert parse_amount(raw, 100, 500_000) == expected


@pytest.mark.parametrize("raw", ["99", "500001", "12.5", "-100", "abc", "", None, True])
def test_parse_amount_rejects_invalid_amounts(raw):
    with pytest.raises(ValidationError):
        parse_amount(raw, 100, 500_000)
