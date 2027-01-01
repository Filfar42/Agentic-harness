"""I giudici della prova dei tool: le pagine partono rotte e si possono aggiustare."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "scripts"))
import prova_tool

from core.strumenti.immagini import riconosci, trova_browser

AGGIUSTATE = {
    "listino": ("border-radius: 8px; }", "border-radius: 8px; } .consigliato .prezzo { color: #fff !important; }"),
    "turni": ("overflow: hidden", "overflow-x: auto"),
    "iscrizione": ("height: 100vh; padding: 24px;", "height: 100vh; padding: 24px 24px 110px;"),
    "consumi": ("scala = 2.2", "scala = 1.6"),
}


@pytest.mark.skipif(trova_browser() is None, reason="nessun browser")
@pytest.mark.parametrize("nome", list(prova_tool.PAGINE))
def test_ogni_pagina_parte_rotta_e_aggiustata_passa(nome) -> None:
    html = (prova_tool.DATI / "pagine" / f"{nome}.html").read_text(encoding="utf-8")
    esiti = prova_tool.giudica_pagina(prova_tool.PAGINE[nome], html)
    assert any(not e["ok"] for e in esiti) and any(e["ok"] for e in esiti), esiti
    prima, dopo = AGGIUSTATE[nome]
    assert prima in html
    esiti = prova_tool.giudica_pagina(prova_tool.PAGINE[nome], html.replace(prima, dopo))
    assert all(e["ok"] for e in esiti), esiti
    sel, testo = next(iter(prova_tool.PAGINE[nome].items()))
    if nome != "consumi":
        cambiata = html.replace(prima, dopo).replace(testo, "altro")
        assert not all(e["ok"] for e in prova_tool.giudica_pagina(prova_tool.PAGINE[nome], cambiata)), sel


def test_le_immagini_ci_sono_e_le_risposte_si_giudicano() -> None:
    for nome in prova_tool.IMMAGINI:
        assert riconosci((prova_tool.DATI / "immagini" / f"{nome}.png").read_bytes())[0] == "image/png"
    assert prova_tool.giudica_risposta("immagini", "fatturato", "Giugno; tre mesi sopra 30 mila.")
    assert not prova_tool.giudica_risposta("immagini", "fatturato", "Giugno, in 13 casi")
    assert prova_tool.giudica_risposta("web", "statfs", "Aggiunta in v19.6.0 e v18.15.0")
    assert not prova_tool.giudica_risposta("web", "pep751", "non verificato")


def test_il_confronto_dell_unione_legge_i_turni_della_conferma(tmp_path, capsys) -> None:
    import argparse
    import json

    for cartella, ok, nome in (("prima", False, "edit_file"), ("dopo", True, "edit_files")):
        d = tmp_path / cartella / "1-1_foglio.oggi"
        d.mkdir(parents=True)
        (d / "turno.json").write_text(json.dumps({"secondi": 60, "passi": 4, "output": 100}))
        (d / "giudizio.json").write_text(json.dumps([{"ok": True}, {"ok": ok}]))
        (d / "eventi.jsonl").write_text(json.dumps({"tipo": "tool", "nome": nome, "ok": ok}) + "\n")
    prova_tool.unione(argparse.Namespace(vecchi=tmp_path / "prima", out=tmp_path / "dopo"))
    uscita = capsys.readouterr().out
    assert "meglio 1, peggio 0" in uscita and "giusti 0 -> 1" in uscita and "rifiutate 1/1 -> 0/1" in uscita


def test_tutto_corre_le_parti_in_fila_e_rifa_gli_altri_se_il_controllo_non_regge(tmp_path, monkeypatch) -> None:
    import argparse
    import json
    import subprocess

    def scrivi(d: Path, secondi: int) -> None:
        d.mkdir(parents=True, exist_ok=True)
        (d / "turno.json").write_text(json.dumps({"secondi": secondi, "passi": 4, "output": 100}))
        (d / "giudizio.json").write_text('[{"ok": true}]')
        (d / "eventi.jsonl").write_text('{"tipo": "tool", "nome": "read_files", "ok": true, "x": "a\u2028b"}\n')

    for c in prova_tool.COMPITI_INTERI:
        scrivi(tmp_path / "conferma" / f"1-1_{c}.oggi", 100)
    for secondi, rifatti in ((110, 6), (300, 12)):
        voci, out = [], tmp_path / f"out{secondi}"

        def finto(comando, **_):
            if "--solo" in comando:
                nome, dove = comando[comando.index("--solo") + 1], Path(comando[comando.index("--out") + 1])
                voci.append((dove.name, "--repo" in comando))  # noqa: B023
                scrivi(dove / f"1-{nome}.oggi", secondi)  # noqa: B023
            return subprocess.CompletedProcess(comando, 0, "", "")

        monkeypatch.setattr(prova_tool.subprocess, "run", finto)
        prova_tool.tutto(argparse.Namespace(out=out, api="", image="", vecchio=tmp_path, leggero=tmp_path,
                                            vecchi=tmp_path / "conferma", salta=["immagini"]))
        assert voci.count(("unione", True)) == 12 and voci.count(("rifatti", False)) == rifatti
        assert json.loads((out / "stato.json").read_text())["voce"] == "FINE"
