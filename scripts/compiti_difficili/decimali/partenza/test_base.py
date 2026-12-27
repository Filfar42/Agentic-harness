import pytest

from decimali import calcola


def test_esempi():
    assert calcola("somma", "0.10", "0.2") == "0.30"
    assert calcola("dividi", "1", "3", precisione=5) == "0.33333"
    assert calcola("quantizza", "2.675", "0.01", arrotondamento="ROUND_HALF_UP") == "2.68"


def test_non_valido():
    with pytest.raises(ValueError):
        calcola("dividi", "1", "0")
