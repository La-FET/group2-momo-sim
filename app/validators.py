"""Input validation and normalisation for forms."""

import re

from .errors import ValidationError

# Cameroon mobile numbers: 9 digits starting with 6.
_PHONE_RE = re.compile(r"^6\d{8}$")
_NAME_RE = re.compile(r"^[A-Za-zÀ-ÿ]+(?:[ '\-][A-Za-zÀ-ÿ]+)*$")

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 50
PIN_LENGTH = 4


def normalize_phone(raw):
    """Return the 9-digit form of a Cameroon mobile number.

    Accepts spaces and an optional +237 or 237 country code.
    """
    if not isinstance(raw, str):
        raise ValidationError("Enter a phone number.")
    digits = re.sub(r"[\s\-]", "", raw)
    if digits.startswith("+237"):
        digits = digits[4:]
    elif digits.startswith("237") and len(digits) == 12:
        digits = digits[3:]
    if not _PHONE_RE.match(digits):
        raise ValidationError(
            "Enter a valid Cameroon mobile number: 9 digits starting with 6."
        )
    return digits


def validate_pin(pin):
    """Check that a PIN is exactly 4 digits and not all the same digit."""
    if not isinstance(pin, str) or len(pin) != PIN_LENGTH or not pin.isdigit():
        raise ValidationError("PIN must be exactly 4 digits.")
    if len(set(pin)) == 1:
        raise ValidationError("PIN cannot be the same digit repeated (e.g. 1111).")
    return pin


def validate_name(raw):
    """Return a cleaned full name, or raise ValidationError."""
    name = " ".join((raw or "").split())
    if not NAME_MIN_LENGTH <= len(name) <= NAME_MAX_LENGTH:
        raise ValidationError(
            f"Name must be between {NAME_MIN_LENGTH} and {NAME_MAX_LENGTH} characters."
        )
    if not _NAME_RE.match(name):
        raise ValidationError("Name can contain only letters, spaces, hyphens and apostrophes.")
    return name


def parse_amount(raw, minimum, maximum):
    """Convert user input to a whole FCFA amount within [minimum, maximum]."""
    if isinstance(raw, bool):
        raise ValidationError("Enter the amount as a whole number of FCFA.")
    if isinstance(raw, int):
        amount = raw
    else:
        text = re.sub(r"[\s,]", "", str(raw or ""))
        if not text.isdigit():
            raise ValidationError("Enter the amount as a whole number of FCFA.")
        amount = int(text)
    if amount < minimum or amount > maximum:
        raise ValidationError(f"Amount must be between {minimum:,} and {maximum:,} FCFA.")
    return amount
