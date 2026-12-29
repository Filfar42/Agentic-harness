"""Testi corti e lavoro senza piano, solo dagli script (docs/esperimenti/PROMPT_E_PIANO.md)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RADICE), str(RADICE / "scripts"), str(RADICE / "scripts" / "compiti_difficili")]
import harness_leggero as leggero
import testi_corti

import tests.test_agent_loop as fake
from core import agent as agent_mod
from core import tools as tools_mod
from core.backend import OllamaBackend
from core.ciclo import profilo, reti
from core.config import DEFAULTS, GenParams
from core.prompts import SYSTEM_PROMPT_LEAN
from core.strumenti.schemi import TOOLS_SCHEMA
from core.tools import ToolContext

fake_ollama = fake.fake_ollama
OGGI = profilo.prompt_per_watchdog(SYSTEM_PROMPT_LEAN, False)
MODI = testi_corti.MODI


def _passo(testo: str, *chiamate: tuple[str, dict]) -> list[dict]:
    return [{"message": {"content": testo, "tool_calls": [
        {"function": {"name": n, "arguments": a}} for n, a in chiamate]}}]


def _gira(fake_ollama, tmp_path, monkeypatch, modo: str) -> list[dict]:
    """Un turno vero contro un modello finto: quello che gli arriva a ogni passo."""
    m = MODI[modo]
    apre = [("manage_plan", {"action": "set", "steps": ["esegui: uno", "diagnosi: due"],
                             "obiettivo": "scrivere il modulo a.py", "fatto_quando": "il file a.py esiste"})]
    chiude = [("manage_plan", {"action": "complete", "note": "fatto uno"})]
    monkeypatch.setattr(fake, "SCRIPT", [
        _passo("", *(apre if m["piano"] else []), ("write_file", {"filepath": "a.py", "content": "x = 1\n"})),
        _passo("Ho scritto a.py.", *(chiude if m["piano"] else []), ("list_files", {"subfolder": "."})),
        _passo("", ("read_file", {"filepath": "a.py"})),
        _passo("Finito."),
    ])
    prompt = testi_corti.prompt(OGGI, **m)
    schema = testi_corti.schemi(TOOLS_SCHEMA, **m)
    testi_corti.applica(prompt, **m, metti=monkeypatch.setattr)
    url, handler = fake_ollama
    list(agent_mod.run_turn(
        backend=OllamaBackend(url), params=GenParams(model="fake:latest"), tools_schema=schema,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host",
                             tool_consentiti=frozenset(t["function"]["name"] for t in schema)),
        ui_messages=[{"role": "user", "content": "scrivi a.py"}], system_prompt=prompt, env_header="ENV",
        max_steps=6, profilo="capace", plan_gate=False, auto_preview=False, revisore=False))
    assert (tmp_path / "a.py").exists()
    return handler.calls


def test_nessuna_variante_entra_nell_harness():
    assert not {"testi", "corti", "piano", "testi_corti"} & set(DEFAULTS)
    for f in [RADICE / "web" / "impostazioni.js", *(RADICE / "server").glob("*.py"), *(RADICE / "core").rglob("*.py")]:
        assert "testi_corti" not in f.read_text(encoding="utf-8"), f


def test_i_quattro_modi_cambiano_solo_i_testi():
    base = leggero.BRACCI["leggero"]
    b = testi_corti.bracci(base)
    assert all({k: v for k, v in x.items() if k != "testi"} == base for x in b.values())
    for (fattore, coppie), chiave in zip(testi_corti.FATTORI.items(), ("corti", "piano"), strict=True):
        for p, q in coppie:
            assert {k for k in MODI[p] if MODI[p][k] != MODI[q][k]} == {chiave}, fattore


def test_i_testi_di_oggi_restano_identici(fake_ollama, tmp_path, monkeypatch):
    assert testi_corti.prompt(OGGI, **MODI["testi_di_oggi"]) == OGGI
    assert testi_corti.schemi(TOOLS_SCHEMA, **MODI["testi_di_oggi"]) is TOOLS_SCHEMA
    prima = agent_mod.build_api_messages, agent_mod.render_block, tools_mod.TOOL_IMPLS, reti.TRUNCATED_NUDGE
    chiamate = _gira(fake_ollama, tmp_path, monkeypatch, "testi_di_oggi")
    assert prima == (agent_mod.build_api_messages, agent_mod.render_block, tools_mod.TOOL_IMPLS, reti.TRUNCATED_NUDGE)
    ultima = json.dumps(chiamate[-1], ensure_ascii=False)
    assert "<comunicazione_turno>" in ultima and "nello **stesso passo**" in ultima


@pytest.mark.parametrize("modo", ["senza_piano", "corto_senza_piano"])
def test_senza_piano_non_ne_parla_nessuno(fake_ollama, tmp_path, monkeypatch, modo):
    for c in _gira(fake_ollama, tmp_path, monkeypatch, modo):
        tutto = json.dumps(c, ensure_ascii=False)
        assert not [p for p in ("manage_plan", "manage_notes", "piano", "contabilita") if p in tutto]
    for nome in testi_corti.SENZA_PIANO_SOLLECITI:
        assert "piano" not in getattr(reti, nome) and "manage_plan" not in getattr(reti, nome)
    # I segnaposto dei solleciti restano quelli che le reti riempiono.
    reti.TRUNCATED_NUDGE.format(tokens=1)
    reti.VERIFY_NUDGE.format(command="x", code=1)
    reti.RIORIENTA_NUDGE.format(passi=1, ultime="x")


def test_col_testo_corto_il_piano_ha_una_regola_sola(fake_ollama, tmp_path, monkeypatch):
    ultima = _gira(fake_ollama, tmp_path, monkeypatch, "corto")[-1]["messages"]
    assert ultima[0]["content"].startswith(testi_corti.PROMPT_CORTO.strip()[:200])
    coda = ultima[-1]["content"]
    assert "<piano_di_lavoro>" in coda and "fatto uno" in coda and "Punto in corso: 2." in coda
    tutto = json.dumps(ultima, ensure_ascii=False)
    for via in ("stesso passo**", "non ripianificare", "<comunicazione_turno>", "Punto di diagnosi",
                "chiudilo nello stesso passo"):
        assert via not in tutto
    assert "Punto 2 aperto." in tutto


def test_con_un_prompt_diverso_da_quello_di_serie_ci_si_ferma():
    with pytest.raises(SystemExit):
        testi_corti.prompt(OGGI + "\n\nIstruzioni del progetto", corti=True, piano=True)
    with pytest.raises(SystemExit):
        testi_corti.prompt("altro", corti=False, piano=False)
    with pytest.raises(SystemExit):
        testi_corti.schemi([], corti=False, piano=False)


@pytest.mark.parametrize("base", list(leggero.BRACCI))
def test_si_parte_da_qualunque_modo_della_conferma(base):
    b = leggero.BRACCI[base]
    prompt = leggero.con_ricontrollo(OGGI) if b.get("ricontrollo") else OGGI
    for m in MODI.values():
        assert testi_corti.prompt(prompt, **m)
