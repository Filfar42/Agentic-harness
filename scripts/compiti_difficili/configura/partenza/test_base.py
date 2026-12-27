import pytest

from configura import leggi


def test_esempi():
    assert leggi("[a]\nx = 1\ny: due\n") == {"a": {"x": "1", "y": "due"}}
    assert leggi("[a]\nx = 1\ny = %(x)s0\n") == {"a": {"x": "1", "y": "10"}}


def test_non_valido():
    with pytest.raises(ValueError):
        leggi("x = 1\n")
