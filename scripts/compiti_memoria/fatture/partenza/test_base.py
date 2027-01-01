from decimal import Decimal

from fatture import iva


def test_iva():
    assert iva(Decimal("100.00"), 22) == Decimal("22.00")
    assert iva(Decimal("0.25"), 10) == Decimal("0.03")
