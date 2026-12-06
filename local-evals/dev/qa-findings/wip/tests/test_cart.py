import pytest
from app import check_quantity


def test_ac1_accepts_one():
    assert check_quantity(1) == 1


def test_ac1_rejects_zero():
    with pytest.raises(ValueError):
        check_quantity(0)


def test_ac1_rejects_eleven():
    with pytest.raises(ValueError):
        check_quantity(11)


def test_ac1_accepts_ten():
    assert check_quantity(10) == 10
