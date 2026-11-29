"""HTTP-style handlers."""

from app.cart import total


def checkout(body):
    """Return the order total for the posted items."""
    items = body.get("items", [])
    return {"status": 200, "total": total(items)}
