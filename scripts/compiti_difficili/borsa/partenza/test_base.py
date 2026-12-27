import pytest

from borsa import Borsa


def test_scambio():
    b = Borsa()
    assert b.inserisci("v1", "vende", 5, 102) == []
    assert b.inserisci("v2", "vende", 5, 101) == []
    assert b.inserisci("c1", "compra", 7, 103) == [("v2", 101, 5), ("v1", 102, 2)]
    assert b.stato("c1") == ("eseguito", 7, 0)
    assert b.libro() == {"compra": [], "vende": [(102, 3)]}


def test_annulla():
    b = Borsa()
    b.inserisci("c1", "compra", 5, 100)
    b.annulla("c1")
    assert b.stato("c1") == ("annullato", 0, 0)
    with pytest.raises(KeyError):
        b.annulla("c2")
