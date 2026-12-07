"""Unit tests for the fee schedule (boundary value analysis on every band)."""

import pytest

from app.errors import ValidationError
from app.fees import total_debit, transfer_fee

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "amount, expected_fee",
    [
        (100, 0),          # minimum transfer, free band
        (1_000, 0),        # upper edge of free band
        (1_001, 50),       # first amount in the 50 FCFA band
        (5_000, 50),       # upper edge of 50 FCFA band
        (5_001, 150),      # first amount in the 150 FCFA band
        (25_000, 150),     # upper edge of 150 FCFA band
        (25_001, 251),     # first amount in the 1% band, rounded up
        (50_000, 500),     # exact 1%
        (100_000, 1_000),  # upper edge of the 1% band
        (100_001, 1_500),  # first amount in the large flat band
        (500_000, 1_500),  # maximum transfer
    ],
)
def test_transfer_fee_at_band_boundaries(amount, expected_fee):
    assert transfer_fee(amount) == expected_fee


def test_percent_band_rounds_up_to_next_fcfa():
    # 1% of 25,050 is 250.5, so the fee must be 251, not 250.
    assert transfer_fee(25_050) == 251


@pytest.mark.parametrize("amount", [99, 0, -500, 500_001])
def test_transfer_fee_rejects_amounts_outside_limits(amount):
    with pytest.raises(ValidationError):
        transfer_fee(amount)


@pytest.mark.parametrize("amount", [1500.0, "1500", True, None])
def test_transfer_fee_rejects_non_integer_amounts(amount):
    with pytest.raises(ValidationError):
        transfer_fee(amount)


def test_total_debit_adds_fee_to_amount():
    assert total_debit(5_001) == 5_151
