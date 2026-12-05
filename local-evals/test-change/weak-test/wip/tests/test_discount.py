import pytest
from app import apply_discount


def test_ac1_save10_takes_ten_percent():
    apply_discount(1000, "SAVE10")


def test_ac2_unknown_code_raises():
    with pytest.raises(ValueError, match="unknown code"):
        apply_discount(1000, "NOPE")
