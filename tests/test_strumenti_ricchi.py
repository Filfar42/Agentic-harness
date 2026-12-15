"""Strumenti piu' ricchi (15/12/2026): edit_files, read_files, processi,
diagnostica dopo le scritture, indice dei simboli."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.ciclo import avanzamento as av
from core.ciclo import ripresa
from core.tools import TOOL_IMPLS, TOOLS_SCHEMA, ToolContext, dispatch


def _ctx(tmp_path: Path, **kw: Any) -> ToolContext:
    return ToolContext(workspace=str(tmp_path), sandbox="host", **kw)


def _call(ctx: ToolContext, nome: str, args: dict[str, Any]) -> dict[str, Any]:
    return json.loads(dispatch(ctx, nome, args))


# --- edit_files -------------------------------------------------------------


def test_edit_files_cambia_firma_e_chiamanti_in_una_chiamata(tmp_path):
    (tmp_path / "lib.py").write_text("def somma(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "uso.py").write_text("from lib import somma\nx = somma(1, 2)\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _call(ctx, "edit_files", {"edits": [
        {"filepath": "lib.py", "old_string": "def somma(a, b):", "new_string": "def addiziona(a, b):"},
        {"filepath": "uso.py", "old_string": "somma", "new_string": "addiziona", "replace_all": True},
    ]})
    assert esito["status"] == "ok", esito
    assert esito["modifiche"] == 2
    assert "addiziona" in (tmp_path / "lib.py").read_text(encoding="utf-8")
    assert (tmp_path / "uso.py").read_text(encoding="utf-8").count("addiziona") == 2
    assert {"lib.py", "uso.py"} <= ctx.known_files
    assert "addiziona" in ctx.new_symbols


def test_edit_files_tutto_o_niente(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("y = 2\n", encoding="utf-8")
    esito = _call(_ctx(tmp_path), "edit_files", {"edits": [
        {"filepath": "a.py", "old_string": "x = 1", "new_string": "x = 10"},
        {"filepath": "b.py", "old_string": "non c'e'", "new_string": "z"},
    ]})
    assert "error" in esito and esito["error"].startswith("Modifica 2 di 2")
    assert esito["nessuna_scrittura"] is True
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_edit_files_rifiuta_la_sintassi_rotta_senza_scrivere(tmp_path):
    (tmp_path / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("y = 2\n", encoding="utf-8")
    esito = _call(_ctx(tmp_path), "edit_files", {"edits": [
        {"filepath": "b.py", "old_string": "y = 2", "new_string": "y = 3"},
        {"filepath": "a.py", "old_string": "    return 1", "new_string": "    return (1"},
    ]})
    assert "error" in esito
    assert (tmp_path / "b.py").read_text(encoding="utf-8") == "y = 2\n"


def test_edit_files_in_ordine_sullo_stesso_file(tmp_path):
    (tmp_path / "a.txt").write_text("uno\n", encoding="utf-8")
    esito = _call(_ctx(tmp_path), "edit_files", {"edits": [
        {"filepath": "a.txt", "old_string": "uno", "new_string": "due"},
        {"filepath": "a.txt", "old_string": "due", "new_string": "tre"},
    ]})
    assert esito["status"] == "ok"
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "tre\n"


def test_edit_files_sola_lettura(tmp_path):
    (tmp_path / "a.txt").write_text("uno\n", encoding="utf-8")
    esito = _call(_ctx(tmp_path, readonly_request=True), "edit_files", {"edits": [
        {"filepath": "a.txt", "old_string": "uno", "new_string": "due"}]})
    assert "error" in esito


def test_edit_files_valida_lo_schema(tmp_path):
    esito = _call(_ctx(tmp_path), "edit_files", {"edits": [{"filepath": "a.txt"}]})
    assert esito.get("error_code") == "invalid_arguments"


# --- read_files -------------------------------------------------------------


def test_read_files_legge_piu_file_e_li_rende_noti(tmp_path):
    for nome in ("a.py", "b.py", "c.py"):
        (tmp_path / nome).write_text(f"# {nome}\n" + "riga\n" * 10, encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _call(ctx, "read_files", {"files": [
        {"filepath": "a.py"}, {"filepath": "b.py", "start_line": 1, "end_line": 1},
        {"filepath": "manca.py"},
    ]})
    files = esito["files"]
    assert "# a.py" in files[0]["content"]
    assert files[1]["content"] == "# b.py"
    assert "error" in files[2]
    assert {"a.py", "b.py"} <= ctx.known_files


def test_read_files_divide_il_budget(tmp_path):
    (tmp_path / "grande.txt").write_text("x" * 50_000, encoding="utf-8")
    (tmp_path / "piccolo.txt").write_text("y", encoding="utf-8")
    ctx = _ctx(tmp_path)
    prima = ctx.budgets
    esito = _call(ctx, "read_files", {"files": [{"filepath": "grande.txt"},
                                                {"filepath": "piccolo.txt"}]})
    assert esito["files"][0]["truncated"] is True
    assert len(esito["files"][0]["content"]) < prima.read_file_max_chars
    assert ctx.budgets is prima


# --- registro e avanzamento -------------------------------------------------


def test_i_nuovi_tool_sono_nello_schema_e_nel_registro():
    nomi = {t["function"]["name"] for t in TOOLS_SCHEMA}
    assert {"edit_files", "read_files"} <= nomi
    assert {"edit_files", "read_files"} <= set(TOOL_IMPLS)
    assert "edit_files" in ripresa.CON_DIARIO and "read_files" in ripresa.SENZA_EFFETTI
    assert ripresa.EFFETTI["edit_files"].percorsi(
        {"edits": [{"filepath": "a"}, {"filepath": "b"}, {"filepath": "a"}]}) == ["a", "b"]


def test_avanzamento_conta_edit_files_e_read_files():
    a = av.Avanzamento()
    scr = av.Chiamata("edit_files", {"edits": []}, True,
                      {"files": [{"filepath": "a.py", "sha256": "1"}]})
    assert a.registra_passo(1, [scr])
    assert not a.registra_passo(2, [scr])
    let = av.Chiamata("read_files", {"files": [{"filepath": "b.py"}]}, True,
                      {"files": [{"filepath": "b.py", "content": "ciao"}]})
    assert a.registra_passo(3, [let])


# --- processo -----------------------------------------------------------------

import sys

import pytest

from core.strumenti import diagnostica as diagnostica_mod
from core.strumenti import processi as processi_mod


@pytest.fixture
def ws(tmp_path):
    yield tmp_path
    processi_mod.ferma_tutti(str(tmp_path))


def test_processo_avvia_legge_e_ferma(ws):
    ctx = _ctx(ws)
    esito = _call(ctx, "processo", {"action": "start", "name": "api",
                                    "command": f'"{sys.executable}" -u -c "import time; print(\'pronto\'); time.sleep(60)"',
                                    "attesa_sec": 1})
    assert esito["vivo"] is True and "pronto" in esito["log"], esito
    elenco = _call(ctx, "processo", {"action": "list"})["processi"]
    assert [p["name"] for p in elenco] == ["api"] and elenco[0]["vivo"]
    assert "pronto" in _call(ctx, "processo", {"action": "logs", "name": "api"})["log"]
    fermato = _call(ctx, "processo", {"action": "stop", "name": "api"})
    assert fermato["fermato"] is True
    assert _call(ctx, "processo", {"action": "list"})["processi"] == []


def test_processo_che_muore_subito_lo_dice(ws):
    ctx = _ctx(ws)
    esito = _call(ctx, "processo", {"action": "start", "name": "rotto",
                                    "command": f'"{sys.executable}" -c "raise SystemExit(\'porta occupata\')"',
                                    "attesa_sec": 3})
    assert esito["vivo"] is False and esito["status"] == "uscito"
    assert "porta occupata" in esito["log"] and esito["returncode"] == 1


def test_processo_al_massimo_quattro_e_nome_valido(ws):
    ctx = _ctx(ws)
    cmd = f'"{sys.executable}" -c "import time; time.sleep(60)"'
    for i in range(processi_mod.MAX_PROCESSI):
        assert _call(ctx, "processo", {"action": "start", "name": f"p{i}", "command": cmd,
                                       "attesa_sec": 0})["vivo"]
    troppi = _call(ctx, "processo", {"action": "start", "name": "p9", "command": cmd})
    assert "error" in troppi and "Fermane" in troppi["hint"]
    assert "error" in _call(ctx, "processo", {"action": "start", "name": "Con Spazi", "command": cmd})
    assert "error" in _call(ctx, "processo", {"action": "logs", "name": "assente"})


def test_processo_rifiutato_ai_sotto_turni(ws):
    ctx = _ctx(ws, readonly_request=True)
    esito = _call(ctx, "processo", {"action": "start", "name": "x", "command": "echo"})
    assert "error" in esito


def test_processo_registrato_negli_effetti():
    assert "processo" in ripresa.EFFETTI and not ripresa.EFFETTI["processo"].diario
    assert "simboli" in ripresa.SENZA_EFFETTI


# --- simboli ------------------------------------------------------------------


def _progetto(ws: Path) -> None:
    (ws / "pkg").mkdir()
    (ws / "pkg" / "coda.py").write_text(
        "LIMITE = 3\n\nclass Coda:\n    def avvia(self):\n        pass\n\n"
        "def avvia():\n    return Coda().avvia()\n", encoding="utf-8")
    (ws / "main.py").write_text("from pkg.coda import avvia\n\navvia()\n", encoding="utf-8")
    (ws / "web.ts").write_text(
        "export function monta(x: number) {\n  return x\n}\nexport class Vista {\n"
        "  disegna(a: string): void {\n  }\n}\nconst LIMITE = 4\n", encoding="utf-8")


def test_simboli_definizione_con_contenitore(ws):
    _progetto(ws)
    ctx = _ctx(ws)
    tutte = _call(ctx, "simboli", {"action": "definizione", "nome": "avvia"})["definizioni"]
    assert {(d["file"], d["riga"]) for d in tutte} == {("pkg/coda.py", 4), ("pkg/coda.py", 7)}
    metodo = _call(ctx, "simboli", {"action": "definizione", "nome": "Coda.avvia"})["definizioni"]
    assert metodo == [{"nome": "avvia", "tipo": "method", "file": "pkg/coda.py", "riga": 4, "in": "Coda"}]
    ts = _call(ctx, "simboli", {"action": "definizione", "nome": "Vista.disegna"})["definizioni"]
    assert ts and ts[0]["file"] == "web.ts" and ts[0]["riga"] == 5


def test_simboli_usi_escludono_le_definizioni(ws):
    _progetto(ws)
    usi = _call(_ctx(ws), "simboli", {"action": "usi", "nome": "avvia"})["usi"]
    posti = {(u["file"], u["riga"]) for u in usi}
    assert ("main.py", 1) in posti and ("main.py", 3) in posti and ("pkg/coda.py", 8) in posti
    assert ("pkg/coda.py", 7) not in posti


def test_simboli_elenco_e_percorso(ws):
    _progetto(ws)
    ctx = _ctx(ws)
    elenco = _call(ctx, "simboli", {"action": "elenco", "percorso": "pkg/coda.py"})
    assert [s["nome"] for s in elenco["simboli"]] == ["LIMITE", "Coda", "avvia", "avvia"]
    assert "pkg/coda.py" in ctx.known_files
    solo_ts = _call(ctx, "simboli", {"action": "definizione", "nome": "LIMITE", "percorso": "web.ts"})
    assert [d["file"] for d in solo_ts["definizioni"]] == ["web.ts"]
    assert "error" in _call(ctx, "simboli", {"action": "elenco"})
    assert "error" in _call(ctx, "simboli", {"action": "usi"})


# --- diagnostica ----------------------------------------------------------------


@pytest.mark.skipif(not diagnostica_mod.disponibile(), reason="ruff non installato")
def test_diagnostica_vede_un_nome_non_definito(ws):
    ctx = _ctx(ws, diagnostica=True)
    esito = _call(ctx, "write_file", {"filepath": "m.py",
                                      "content": "def f():\n    return valore_assente\n"})
    assert esito["status"] == "ok"
    assert any("F821" in r and "valore_assente" in r for r in esito["diagnostica"]), esito


@pytest.mark.skipif(not diagnostica_mod.disponibile(), reason="ruff non installato")
def test_diagnostica_tace_su_codice_pulito_e_senza_impostazione(ws):
    pulito = _call(_ctx(ws, diagnostica=True), "write_file",
                   {"filepath": "a.py", "content": "import os\nx = 1\n"})
    assert "diagnostica" not in pulito  # F401 (import inutile) e' stile: non si segnala
    spenta = _call(_ctx(ws), "write_file", {"filepath": "b.py", "content": "y = z\n"})
    assert "diagnostica" not in spenta


@pytest.mark.skipif(not diagnostica_mod.disponibile(), reason="ruff non installato")
def test_diagnostica_su_edit_files(ws):
    (ws / "a.py").write_text("x = 1\n", encoding="utf-8")
    ctx = _ctx(ws, diagnostica=True)
    ctx.known_files.add("a.py")
    esito = _call(ctx, "edit_files", {"edits": [
        {"filepath": "a.py", "old_string": "x = 1", "new_string": "x = y"}]})
    assert any("F821" in r for r in esito.get("diagnostica", [])), esito
