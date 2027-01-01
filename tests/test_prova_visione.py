"""I compiti della prova sulla visione: partono sbagliati, si possono risolvere, si giudicano."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE / "scripts" / "prova_visione"), str(RADICE / "scripts")]
import disegni
import pagine
import prova
import prova_tool

from core.strumenti.immagini import riconosci, trova_browser


@pytest.mark.skipif(trova_browser() is None, reason="nessun browser")
@pytest.mark.parametrize("nome", list(pagine.PAGINE))
def test_ogni_pagina_parte_rotta_e_quella_giusta_passa(nome) -> None:
    attesi, finestra = prova.attesi(nome), (pagine.LARGA, pagine.ALTA)
    assert len(attesi) >= 2
    esiti = prova_tool.giudica_pagina(attesi, pagine.rotta(nome), finestra)
    assert any(not e["ok"] for e in esiti), esiti
    esiti = prova_tool.giudica_pagina(attesi, pagine.giusta(nome), finestra)
    assert all(e["ok"] for e in esiti), [e for e in esiti if not e["ok"]]


def test_le_immagini_ci_sono_e_i_compiti_sono_24() -> None:
    assert len(prova.COMPITI) == len(set(prova.COMPITI)) == 24
    for nome in prova.LETTURE:
        assert riconosci((prova.QUI / "immagini" / f"{nome}.png").read_bytes())[0] == "image/png"


@pytest.mark.parametrize(("nome", "giusta", "sbagliata"), [
    ("confronto", "agosto; 70", "luglio; 70"), ("posti", "fila F; 3", "fila E; 3"), ("gantt", "Finiture; 5 settimane", "Collaudo; 5"),
    ("manometri", "linea C; 6 bar", "c'è la D; 6"), ("etichetta", "L7A-2286; 03/2028", "L7A-2286; 09/2026"),
    ("pianta", "Ripostiglio; Studio", "Bagno; Studio")])
def test_le_risposte_si_giudicano_sulla_riga_finale(tmp_path, nome, giusta, sbagliata) -> None:
    for risposta, ok in ((giusta, True), (sbagliata, False), ("non verificato", False)):
        (tmp_path / "turno.json").write_text(json.dumps({"risposta": f"Vedo {giusta}.\n**RISPOSTA: {risposta}**"}), encoding="utf-8")
        assert prova.giudica(nome, tmp_path)["ok"] is ok


@pytest.mark.parametrize("nome", list(disegni.TRASCRIZIONI))
def test_le_trascrizioni_si_confrontano_senza_badare_alla_forma(tmp_path, nome) -> None:
    assert prova.giudica(nome, tmp_path)["ok"] is False
    (tmp_path / "consegna").mkdir()
    file, giusto = tmp_path / "consegna" / f"{nome}.json", disegni.TRASCRIZIONI[nome][1]
    file.write_text(json.dumps(giusto).upper() if nome in ("organigramma", "orario", "connettore") else json.dumps(giusto), encoding="utf-8-sig")
    assert prova.giudica(nome, tmp_path)["ok"] is True
    monca = giusto[:-1] if isinstance(giusto, list) else dict(list(giusto.items())[:-1])
    file.write_text(json.dumps(monca), encoding="utf-8")
    assert prova.giudica(nome, tmp_path)["ok"] is False


def test_i_conti_separano_migliorati_e_peggiorati(tmp_path) -> None:
    for nome, con, senza in (("barre", True, False), ("posti", True, True), ("ordini", False, True)):
        for braccio, ok in (("con", con), ("senza", senza)):
            d = tmp_path / f"{nome}.{braccio}"
            d.mkdir()
            (d / "giudizio.json").write_text(json.dumps({"ok": ok}))
            (d / "turno.json").write_text(json.dumps({"secondi": 5, "motivo": "completed", "chiamate": []}))
    assert prova.esiti(tmp_path) == {"immagini da leggere": (2, 1, 0), "pagine da correggere": (1, 0, 1), "totale": (3, 1, 1)}
