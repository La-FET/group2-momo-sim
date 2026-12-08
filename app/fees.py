"""Transfer fees and transaction limits.

All amounts are whole numbers in FCFA. The fee schedule is fictional and
used only for this simulation.

Fee schedule for a transfer of `amount` FCFA:

    100     - 1,000    : free
    1,001   - 5,000    : 50 FCFA
    5,001   - 25,000   : 150 FCFA
    25,001  - 100,000  : 1% of the amount, rounded up to the next FCFA
    100,001 - 500,000  : 1,500 FCFA
"""

from .errors import ValidationError

MIN_TRANSFER = 100
MAX_TRANSFER = 500_000
DAILY_SEND_LIMIT = 1_000_000

MIN_DEPOSIT = 100
MAX_DEPOSIT = 500_000

# (upper limit of the band, inclusive; flat fee)
FLAT_FEE_BANDS = [
    (1_000, 0),
    (5_000, 50),
    (25_000, 150),
]
PERCENT_BAND_UPPER = 100_000
PERCENT_RATE = 1  # percent
LARGE_TRANSFER_FEE = 1_500


def transfer_fee(amount):
    """Return the fee in FCFA for sending `amount` FCFA."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValidationError("Amount must be a whole number of FCFA.")
    if amount < MIN_TRANSFER or amount > MAX_TRANSFER:
        raise ValidationError(
            f"You can send between {MIN_TRANSFER:,} and {MAX_TRANSFER:,} FCFA."
        )

    for upper, fee in FLAT_FEE_BANDS:
        if amount <= upper:
            return fee
    if amount <= PERCENT_BAND_UPPER:
        # Integer ceiling of amount * rate / 100, avoiding float rounding.
        return -(-amount * PERCENT_RATE // 100)
    return LARGE_TRANSFER_FEE


def total_debit(amount):
    """Return the total taken from the sender: amount plus fee."""
    return amount + transfer_fee(amount)
