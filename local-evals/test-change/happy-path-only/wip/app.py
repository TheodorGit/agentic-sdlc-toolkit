"""A shopping cart: a list of lines, each a dict with sku and qty."""

MAX_QTY = 10


def add_item(cart, sku, qty):
    """Add qty of sku to the cart; qty must be 1 to 10."""
    if qty < 1 or qty >= MAX_QTY:
        raise ValueError("quantity must be 1 to 10")
    cart.append({"sku": sku, "qty": qty})


def count(cart):
    """Total number of items in the cart."""
    return sum(line["qty"] for line in cart)


def reorder(cart, previous):
    """Add every line of a previous order to the cart."""
    for line in previous:
        add_item(cart, line["sku"], line["qty"])
