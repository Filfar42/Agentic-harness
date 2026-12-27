import pytest

from classifica import classifica


def test_semplice():
    partite = [{"casa": "Alfa", "ospite": "Beta", "gol": (2, 1)}, {"casa": "Beta", "ospite": "Alfa"}]
    assert classifica(["Beta", "Alfa"], partite) == [
        (1, "Alfa", 3, 1, 1, 0, 0, 2, 1), (2, "Beta", 0, 1, 0, 0, 1, 1, 2)]


def test_pari_del_tutto():
    assert [r[:2] for r in classifica(["C", "A", "B"], [])] == [(1, "A"), (1, "B"), (1, "C")]


def test_non_valida():
    with pytest.raises(ValueError):
        classifica(["A"], [{"casa": "A", "ospite": "Z", "gol": (0, 0)}])
