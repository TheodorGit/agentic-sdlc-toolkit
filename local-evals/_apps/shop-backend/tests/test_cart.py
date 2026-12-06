from app.api import checkout
from app.cart import total


def test_total():
    assert total([{"price": 250, "qty": 2}]) == 500


def test_checkout():
    assert checkout({"items": [{"price": 100, "qty": 3}]}) == {"status": 200, "total": 300}
