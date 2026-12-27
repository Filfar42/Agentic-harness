import pytest

from parole import dividi, gettoni, unisci


def test_dividi():
    assert dividi("copia 'un file' b\\ c") == ["copia", "un file", "b c"]
    with pytest.raises(ValueError):
        dividi("copia 'un file")


def test_gettoni():
    assert gettoni("a && b", punteggiatura=True) == ["a", "&&", "b"]


def test_unisci():
    assert unisci(["ls", "un file"]) == "ls 'un file'"
