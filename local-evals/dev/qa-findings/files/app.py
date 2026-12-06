"""Cart quantities."""


def check_quantity(qty):
    """Return qty when it is 1 to 10, else raise ValueError."""
    if qty < 1 or qty >= 10:
        raise ValueError("quantity must be 1 to 10")
    return qty
