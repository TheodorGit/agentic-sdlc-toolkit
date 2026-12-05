"""Shop pricing."""

CODES = {"SAVE10": 10, "SAVE25": 25}


def subtotal(prices):
    """Sum of the prices, in cents."""
    return sum(prices)


def apply_discount(total, code):
    """Return total (in cents) after the code's discount, rounded down to the cent."""
    if code not in CODES:
        raise ValueError("unknown code")
    return total * (100 - CODES[code]) // 100
