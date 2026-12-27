import pytest

from mini_sql import esegui

T = {"p": ([("id", "INTEGER"), ("nome", "TEXT"), ("eta", "INTEGER")],
           [(1, "Ada", 36), (2, "Bo", None), (3, "Cid", 20)])}


def test_esempi():
    assert esegui(T, "SELECT nome FROM p WHERE eta > 18 ORDER BY eta") == [("Cid",), ("Ada",)]
    assert esegui(T, "SELECT COUNT(*), COUNT(eta), SUM(eta) / 3 FROM p") == [(3, 2, 18)]


def test_non_valida():
    with pytest.raises(ValueError):
        esegui(T, "SELECT cognome FROM p")
