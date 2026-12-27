import pytest

from magazzino import Magazzino


def test_ordine_e_spedizione():
    m = Magazzino()
    m.carica("vite", "L1", 5)
    m.carica("vite", "L2", 5, scadenza=3)
    assert m.ordina("o1", {"vite": 7}) == "pronto"
    assert m.spedisci("o1") == [("vite", "L2", 5), ("vite", "L1", 2)]
    assert m.giacenza("vite") == {"L1": (3, 0)}


def test_attesa():
    m = Magazzino()
    assert m.ordina("o1", {"vite": 1}) == "in attesa"
    m.carica("vite", "L1", 1)
    assert m.stato("o1") == "pronto"
    with pytest.raises(KeyError):
        m.stato("o2")
