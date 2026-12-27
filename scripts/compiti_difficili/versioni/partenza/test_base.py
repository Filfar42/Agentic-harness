import pytest

from versioni import confronta, risolvi, soddisfa


def test_confronta():
    assert confronta("1.10.0", "1.9.0") == 1
    assert confronta("1.0.0-alfa", "1.0.0") == -1
    with pytest.raises(ValueError):
        confronta("1.0", "1.0.0")


def test_soddisfa():
    assert soddisfa("1.4.0", "^1.2.3")
    assert not soddisfa("2.0.0", "^1.2.3")
    assert soddisfa("3.1.0", "1.x || >=3 <4")


def test_risolvi():
    pacchetti = {"app": {"1.0.0": {"lib": "^1.0.0"}}, "lib": {"1.0.0": {}, "1.2.0": {}, "2.0.0": {}}}
    assert risolvi(pacchetti, {"app": "*"}) == {"app": "1.0.0", "lib": "1.2.0"}
    assert risolvi(pacchetti, {"app": "2"}) is None
