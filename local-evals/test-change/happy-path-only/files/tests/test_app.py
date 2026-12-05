from app import add_item, count


def test_count():
    cart = []
    add_item(cart, "apple", 2)
    add_item(cart, "pear", 3)
    assert count(cart) == 5
