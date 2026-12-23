import pytest

from lavori import Esecutore, LavoroNonEseguito


def test_esempi():
    with Esecutore(2) as e:
        e.aggiungi("a", lambda r: 2)
        e.aggiungi("b", lambda r: r["a"] * 3, dopo=["a"])
        assert e.risultato("b", attesa=5) == 6
        assert e.stato("a") == "riuscito"


def test_fallimento():
    with Esecutore(1) as e:
        e.aggiungi("a", lambda r: 1 / 0)
        e.aggiungi("b", lambda r: 1, dopo=["a"])
        with pytest.raises(ZeroDivisionError):
            e.risultato("a", attesa=5)
        with pytest.raises(LavoroNonEseguito):
            e.risultato("b", attesa=5)
