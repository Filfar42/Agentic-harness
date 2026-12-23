import pytest

from letturatoml import carica


def test_esempi():
    assert carica('a = 1\n[b]\nc.d = "x"') == {"a": 1, "b": {"c": {"d": "x"}}}
    assert carica("[[p]]\nn = 1\n[[p]]\nn = 2") == {"p": [{"n": 1}, {"n": 2}]}


def test_non_valido():
    with pytest.raises(ValueError):
        carica("a = 1\na = 2")
