"""Domain errors raised by the mobile money services.

Every error has a message that is safe to show to the user.
"""


class MomoError(Exception):
    """Base class for all expected business-rule errors."""


class ValidationError(MomoError):
    """Input does not meet a validation rule (format, range, etc.)."""


class AuthError(MomoError):
    """Phone number or PIN is wrong."""


class AccountLockedError(MomoError):
    """The account is locked after too many wrong PIN attempts."""


class NotFoundError(MomoError):
    """The requested account does not exist."""


class InsufficientFundsError(MomoError):
    """The balance does not cover the amount plus the fee."""


class LimitExceededError(MomoError):
    """The daily sending limit would be exceeded."""
