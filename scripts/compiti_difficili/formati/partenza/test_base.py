import pytest

from formati import formatta


def test_esempi():
    assert formatta(42, "05d") == "00042"
    assert formatta(1234567.891, ",.2f") == "1,234,567.89"
    assert formatta("ciao", "*^10") == "***ciao***"


def test_non_valido():
    with pytest.raises(ValueError):
        formatta("ciao", "d")
