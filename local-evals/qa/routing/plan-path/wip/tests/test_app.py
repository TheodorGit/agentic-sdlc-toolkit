from app import add_item, count


def test_count():
    cart = []
    add_item(cart, "apple", 2)
    add_item(cart, "pear", 3)
    assert count(cart) == 5


def test_add_item_accepts_quantity():
    cart = []
    add_item(cart, "apple", 3)
    assert cart == [{"sku": "apple", "qty": 3}]
