import pytest

from reti import indirizzo, intervallo, rete, riassumi, sottoreti


def test_indirizzo():
    assert indirizzo("10.0.0.1") == (4, 167772161, "10.0.0.1")
    assert indirizzo("2001:DB8:0:0::1")[2] == "2001:db8::1"
    with pytest.raises(ValueError):
        indirizzo("10.0.0.256")


def test_rete():
    assert rete("10.0.0.0/30") == ("10.0.0.0/30", 4, "255.255.255.252", "0.0.0.3", "10.0.0.3")


def test_gruppi():
    assert riassumi(["10.0.0.0/25", "10.0.0.128/25"]) == ["10.0.0.0/24"]
    assert intervallo("10.0.0.1", "10.0.0.3") == ["10.0.0.1/32", "10.0.0.2/31"]
    assert sottoreti("10.0.0.0/30", 31) == ["10.0.0.0/31", "10.0.0.2/31"]
