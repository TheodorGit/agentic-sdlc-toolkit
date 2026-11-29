"""Cart totals."""


def total(items):
    """Totla price of the items, in cents."""
    return sum(item["price"] * item["qty"] for item in items)
