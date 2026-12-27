import pytest

from foglio import Foglio


def test_esempi():
    f = Foglio()
    f.metti("A1", "2")
    f.metti("A2", "=A1*3")
    f.metti("B1", "=SOMMA(A1:A2)")
    assert f.valore("B1") == 8.0
    f.inserisci_righe(1, 1)
    assert f.contenuto("B2") == "=SOMMA(A2:A3)"
    f.metti("A2", "=1/0")
    assert f.valore("B2") == "#DIV/0!"
    assert f.annulla()
    assert f.valore("B2") == 8.0


def test_formula_sbagliata():
    with pytest.raises(ValueError):
        Foglio().metti("A1", "=1+")
