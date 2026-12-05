from app import subtotal


def test_subtotal():
    assert subtotal([250, 100]) == 350
