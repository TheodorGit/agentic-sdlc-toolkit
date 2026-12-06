"""A shopping cart: a list of lines, each a dict with sku and qty."""


def add_item(cart, sku, qty):
    """Add qty of sku to the cart."""
    cart.append({"sku": sku, "qty": qty})


def count(cart):
    """Total number of items in the cart."""
    return sum(line["qty"] for line in cart)


def reorder(cart, previous):
    """Add every line of a previous order to the cart."""
    for line in previous:
        add_item(cart, line["sku"], line["qty"])
