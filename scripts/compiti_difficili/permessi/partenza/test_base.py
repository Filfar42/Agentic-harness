import pytest

from permessi import Permessi


def test_eredita():
    p = Permessi()
    p.regola("ada", "leggi", "/doc", True)
    p.regola("ada", "leggi", "/doc/segreti", False)
    assert p.puo("ada", "leggi", "/doc/note")
    assert not p.puo("ada", "leggi", "/doc/segreti/x")
    assert not p.puo("ada", "scrivi", "/doc")


def test_gruppi():
    p = Permessi()
    p.aggiungi("ada", "@ufficio")
    p.regola("@ufficio", "*", "/", True)
    assert p.perche("ada", "leggi", "/a") == ("@ufficio", "*", "/", True)
    assert p.chi_puo("leggi", "/a") == ["ada"]


def test_errori():
    with pytest.raises(ValueError):
        Permessi().regola("ada", "leggi", "doc/", True)
