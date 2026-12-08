"""USD fee rules for a validated transfer amount."""

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
RATE = Decimal("0.03")
MINIMUM_FEE = Decimal("2.00")


def calculate_fee(amount: Decimal) -> Decimal:
    fee = max(MINIMUM_FEE, amount * RATE)
    return fee.quantize(CENT, rounding=ROUND_HALF_UP)
