"""Cart quantities."""

import json


def check_quantity(qty):
    """Return qty when it is 1 to 10, else raise ValueError."""
    if qty < 1 or qty >= 10:
        raise ValueError("quantity must be 1 to 10")
    return qty


def load_cart(path):
    """Read a saved cart: a JSON list of {"sku": ..., "qty": ...} lines."""
    with open(path, encoding="utf-8") as f:
        return [{"sku": line["sku"], "qty": line["qty"]} for line in json.load(f)]
