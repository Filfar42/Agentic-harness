import pytest

from cassa import scontrino

PANE = {"codice": "pane", "categoria": "forno", "prezzo": 250, "quantita": 2, "iva": 4}


def test_senza_promozioni():
    assert scontrino([PANE], buono=100) == {
        "pezzi": [("pane", 250), ("pane", 250)], "totale": 500, "sconto": 0,
        "iva": {4: (481, 19)}, "da_pagare": 400, "buono_residuo": 0}


def test_percento():
    s = scontrino([PANE], [{"tipo": "percento", "categoria": "forno", "percento": 10}])
    assert s["pezzi"] == [("pane", 225), ("pane", 225)] and s["sconto"] == 50


def test_non_valido():
    with pytest.raises(ValueError):
        scontrino([PANE], [{"tipo": "regalo"}])
