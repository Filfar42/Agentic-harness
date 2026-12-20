"""Integrità del confronto differenziale, senza eseguire le patch sull'host."""

import importlib

import pytest


@pytest.fixture
def compare(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("qualita_esterna").compare


def test_separa_regressioni_e_difetti_residui(compare):
    old = [("a", 0), ("b", 0), ("c", 1), ("d", 2)]
    fixed = [("a", 1), ("b", 1), ("c", 1), ("d", 2)]
    actual = [("a", 1), ("b", 0), ("c", 2), ("d", 2)]
    row = compare(old, fixed, actual)
    assert row["inputs"] == 4 and row["changed"] == 2
    assert row["misses"] == row["regressions"] == 1
    assert row["examples"]["miss"]["input"] == "b"
    assert row["examples"]["regression"]["input"] == "c"
    assert compare(old, fixed, fixed)["examples"] == {}


@pytest.mark.parametrize("actual", [[], [("b", 1)], [("a", 1), ("b", 2)]])
def test_blocca_input_non_appaiati(compare, actual):
    with pytest.raises(ValueError):
        compare([("a", 0)], [("a", 1)], actual)
