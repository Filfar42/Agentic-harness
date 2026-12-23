"""Regole della richiesta senza test, riferimento eseguito, pipe dopo pytest (23/12/2026)."""

from __future__ import annotations

import json
import sys
from typing import Any

import pytest

from core import agent, esito_shell, sandbox
from core import tools as tools_mod
from core.backend import StreamEvent
from core.ciclo import regole
from core.ciclo.profilo import misura_il_progetto
from core.config import GenParams
from core.tools import SCRIPT_TOOLS, TOOLS_SCHEMA, ToolContext
from core.verifiche import RegistroVerifiche

LUNGA = "Scrivi m.py. Il risultato deve essere identico a quello di SQLite. " + "Regola: somma(a, b) fa la somma. " * 15


class Backend:
    """Risponde alle domande di servizio (senza tool) da una coda, ai passi da un'altra."""

    def __init__(self, passi: Any = (), servizio: Any = ()) -> None:
        self.passi, self.servizio, self.domande = iter(passi), iter(servizio), []

    def stream(self, messages: Any, tools: Any, params: Any, **_: Any):
        if not tools:
            self.domande.append(messages[-1]["content"])
            yield StreamEvent("content", text=next(self.servizio, ""))
            return
        yield from next(self.passi, [StreamEvent("content", text="Terminato.")])


def _riga(**k: str) -> str:
    return json.dumps(k)


# --- pipe dopo pytest -------------------------------------------------------


@pytest.mark.parametrize("comando,atteso", [
    ("pytest -q | grep '^FAILED'", True), ("pytest -q 2>&1 | head -n 5", True),
    ("pytest -q | tail -5 | grep x", False), ("pytest -q | tail -5", False),
    ("pytest -q", False), ("cat x | grep pytest", False),
])
def test_filtro_che_mente(comando, atteso):
    assert esito_shell.filtro_che_mente(comando) is atteso


def test_grep_senza_righe_su_una_suite_verde_non_lascia_un_rosso():
    r = RegistroVerifiche(misura_il_progetto)
    r.record("run_command", json.dumps({
        "command": "pytest -q 2>&1 | grep '^FAILED'", "returncode": 1,
        "verifiche": [{"comando": "pytest -q", "returncode": 0, "cartella": "/work"}]}))
    assert r.stato() == "verde"


def test_grep_su_una_suite_rossa_resta_rosso_e_un_rilancio_verde_lo_spegne():
    r = RegistroVerifiche(misura_il_progetto)
    r.record("run_command", json.dumps({
        "command": "pytest -q | grep passed", "returncode": 1,
        "verifiche": [{"comando": "pytest -q", "returncode": 1, "cartella": "/work"}]}))
    assert r.stato() == "rossa"
    r.record("run_command", json.dumps({"command": "python -m pytest -q", "returncode": 0}))
    assert r.stato() == "verde"


@pytest.mark.parametrize("comando,codice,esito", [
    ("pytest -q | grep FAILED", 0, "ok"), ("pytest -q | grep FAILED", 1, "FALLITO"),
    ("pytest -q | grep x && ls manca", 0, "FALLITO"),
])
def test_il_modello_legge_l_esito_del_runner(tmp_path, comando, codice, esito):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    proc = sandbox.CommandResult(returncode=1, stdout="", stderr="", timed_out=False, verifiche=[
        {"comando": "pytest -q", "returncode": codice, "cartella": "/work"}])
    assert json.loads(tools_mod._esito_comando(ctx, comando, proc, 1.0))["esito"] == esito


# --- regole senza test ------------------------------------------------------


def test_un_test_citato_ma_inesistente_non_copre():
    b = Backend(servizio=["\n".join([
        _riga(regola="somma", test="test_somma", prova=""),
        _riga(regola="diverso <>", test="test_inventato", prova="1 <> 2"),
        '{"regola": "cifre \\d", "test": "", "prova": "a\\d+"}'])])
    trovate = regole.regole_scoperte(LUNGA, "def test_somma():\n    pass\n", backend=b, params=GenParams())
    assert trovate == [("diverso <>", "1 <> 2"), ("cifre \\d", "a\\d+")]


def test_risposta_vuota_si_richiede_e_poi_non_si_sa():
    assert regole.regole_scoperte(LUNGA, "", backend=Backend(), params=GenParams()) is None
    b = Backend(servizio=["", _riga(regola="r", test="", prova="p")])
    assert regole.regole_scoperte(LUNGA, "", backend=b, params=GenParams()) == [("r", "p")]


def test_richiesta_corta_non_costa_niente():
    b = Backend()
    assert regole.regole_scoperte("sistema il bug", "", backend=b, params=GenParams()) is None
    assert b.domande == []


def test_documenti_nominati_restano_nel_progetto(tmp_path):
    base = tmp_path / "w"
    base.mkdir()
    (base / "REGOLE.md").write_text("la regola", encoding="utf-8")
    (tmp_path / "fuori.md").write_text("segreto", encoding="utf-8")
    testo = regole.documenti_nominati("vedi `REGOLE.md` e ../fuori.md", base)
    assert "la regola" in testo and "segreto" not in testo


# --- il riferimento ---------------------------------------------------------


def _trova(risposta: str, richiesta: str = LUNGA, ok: Any = lambda c: True):
    return regole.trova_riferimento(richiesta, backend=Backend(servizio=[risposta]),
                                    params=GenParams(), disponibile=ok)


def test_riferimento_solo_se_nominato_e_disponibile():
    assert _trova(_riga(tipo="modulo", nome="sqlite3")) == regole.Riferimento("modulo", "sqlite3")
    assert _trova(_riga(tipo="modulo", nome="pandas")) is None            # non e' nella richiesta
    assert _trova(_riga(tipo="modulo", nome="sqlite3; rm -rf /")) is None
    assert _trova(_riga(tipo="modulo", nome="sqlite3"), ok=lambda c: False) is None
    # Il programma non c'e', il modulo si'.
    assert _trova(_riga(tipo="programma", nome="sqlite3"),
                  ok=lambda c: "import" in c) == regole.Riferimento("modulo", "sqlite3")


@pytest.mark.parametrize("sorgente,atteso", [
    ("import random, sqlite3\nfrom m import esegui\nrandom.choice(x)", True),
    ("import sqlite3\nfrom m import esegui\nCASI = [1, 2]", False),
    ("import random\nfrom m import esegui", False),
])
def test_confronto_fatto(sorgente, atteso):
    assert regole.confronto_fatto(regole.Riferimento("modulo", "sqlite3"), ["m"], [sorgente]) is atteso


def test_se_il_modello_e_python_bastano_gli_ingressi_generati():
    rif = regole.Riferimento("programma", "python3")
    assert regole.confronto_fatto(rif, ["m"], ["import random, m\nassert m.f(x) == format(x)"])
    assert not regole.confronto_fatto(rif, ["m"], ["import m\nassert m.f(1) == '1'"])


# --- nel turno --------------------------------------------------------------


def _call(name: str, args: dict[str, Any], ident: str) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": name, "arguments": json.dumps(args)})


def _passi() -> list[list[StreamEvent]]:
    return [
        [_call("write_file", {"filepath": "m.py", "content": "def somma(a, b):\n    return a + b\n"}, "1"),
         _call("write_file", {"filepath": "test_m.py", "content":
               "from m import somma\n\n\ndef test_somma():\n    assert somma(1, 2) == 3\n"}, "2")],
        [_call("run_command", {"command": f"{sys.executable} -m pytest -q test_m.py"}, "3")],
        [StreamEvent("content", text="Fatto.")], [StreamEvent("content", text="Provata anche l'altra regola.")],
    ]


def _gira(tmp_path, backend, **altro: Any):
    messaggi = [{"role": "user", "content": LUNGA}]
    eventi = list(agent.run_turn(**{
        "backend": backend, "params": GenParams(model="fake"), "tools_schema": [*TOOLS_SCHEMA, *SCRIPT_TOOLS],
        "tool_ctx": ToolContext(workspace=str(tmp_path), sandbox="host"), "ui_messages": messaggi,
        "system_prompt": "SYS", "env_header": None, "max_steps": 10, "require_plan": False,
        "compact_history": False, "auto_preview": False, "estratto_pensiero": False,
        "libreria_attiva": False, "profilo": "capace", "controllo_regole": True, **altro}))
    return eventi, messaggi


def test_le_regole_scoperte_riaprono_una_volta_sola(tmp_path):
    b = Backend(_passi(), [_riga(regola="somma di negativi", test="", prova="somma(-1, -2)")] * 5)
    eventi, messaggi = _gira(tmp_path, b)
    note = [m["content"] for m in messaggi if "<regole_senza_test>" in str(m.get("content"))]
    assert len(note) == 1 and "somma di negativi" in note[0]
    assert "test_somma" in b.domande[0] and len(b.domande) == 1
    assert eventi[-1].reason == "completed" and "altra regola" in messaggi[-1]["content"]


@pytest.mark.parametrize("altro", [{"controllo_regole": False}, {"profilo": "guidato"}])
def test_spento_non_chiede_niente(tmp_path, altro):
    b = Backend(_passi())
    _, messaggi = _gira(tmp_path, b, **altro)
    assert not any("<regole_senza_test>" in str(m.get("content")) for m in messaggi)
