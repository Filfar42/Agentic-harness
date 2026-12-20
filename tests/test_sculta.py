"""Il tool sculta: quando esiste, cosa passa alla CLI, cosa torna al modello.

La CLI vera si prova solo se c'e' (``SCULTA_TEST_CMD`` o ``sculta`` sul PATH);
il resto gira con un finto ``sculta`` in Python, che registra gli argomenti e
scrive i file che gli si chiedono.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import sculta as sculta_mod
from core.tools import (
    SCULTA_TOOL,
    SCULTA_TOOLS,
    TOOL_NAMES,
    TOOLS_SCHEMA,
    ToolContext,
    dispatch,
)

FINTO = textwrap.dedent(
    """
    import json, sys
    from pathlib import Path
    args = sys.argv[1:]
    Path("chiamata.json").write_text(json.dumps(args))
    if args[0] == "spec":
        print("box(sx, sy, sz) ... " + " ".join(args[1:]))
        sys.exit(0)
    script = Path(args[-1]).read_text()
    if "rotto" in script:
        print("ERR: line 1: unknown identifier 'rotto'", file=sys.stderr)
        sys.exit(1)
    if "bucato" in script:
        print("FAIL WT!=ok NM=2")
        sys.exit(3)
    for flag in ("--out", "--render", "--draw"):
        if flag in args:
            Path(args[args.index(flag) + 1]).write_bytes(b"x" * 10)
    print("OK [1.0ms] parts=1")
    print("- flange: WT=ok NM=0 vol=2.576")
    """
)


@pytest.fixture
def ctx(tmp_path: Path) -> ToolContext:
    finto = tmp_path.parent / f"{tmp_path.name}_finto_sculta.py"
    finto.write_text(FINTO, encoding="utf-8")
    return ToolContext(workspace=str(tmp_path), sculta_cmd=[sys.executable, str(finto)])


def chiama(ctx: ToolContext, **args) -> dict:
    return json.loads(dispatch(ctx, SCULTA_TOOL, args))


def argomenti(ctx: ToolContext) -> list[str]:
    return json.loads((ctx.base / "chiamata.json").read_text())


def test_sculta_fuori_dallo_schema_base_ma_nel_vocabolario():
    """Come web_search: lo schema lo aggiunge il server, il parser lo conosce."""
    assert SCULTA_TOOL not in {t["function"]["name"] for t in TOOLS_SCHEMA}
    assert SCULTA_TOOL in TOOL_NAMES
    assert SCULTA_TOOLS[0]["function"]["name"] == SCULTA_TOOL


def test_senza_cli_il_tool_rifiuta(tmp_path: Path):
    risultato = chiama(ToolContext(workspace=str(tmp_path)), script="a = box(1,1,1)")
    assert "non e' disponibile" in risultato["error"]


def test_eval_da_file_con_tutte_le_uscite(ctx: ToolContext):
    (ctx.base / "pezzi").mkdir()
    (ctx.base / "pezzi" / "flangia.sculta").write_text("flange = box(4, 2, 0.4)")
    risultato = chiama(
        ctx, file="pezzi/flangia.sculta",
        out=["out/flangia.glb", "out/flangia.png", "out/flangia.svg"],
        view="iso", unit="mm",
    )
    assert risultato["ok"] is True
    assert "WT=ok" in risultato["output"]
    assert {f["path"] for f in risultato["file"]} == {
        "out/flangia.glb", "out/flangia.png", "out/flangia.svg"
    }
    args = argomenti(ctx)
    assert args[:3] == ["eval", "--strict", "--critique"]
    assert "--scene" in args
    assert args[args.index("--unit") + 1] == "mm"
    assert args[args.index("--view") + 1] == "iso"
    assert Path(args[args.index("--out") + 1]).name == "flangia.glb"
    assert Path(args[-1]) == ctx.base / "pezzi" / "flangia.sculta"
    assert "out/flangia.png" in ctx.touched_files
    assert "preview" in risultato["hint"]


def test_script_al_volo_finisce_nel_banco_di_prova(ctx: ToolContext):
    risultato = chiama(ctx, script="a = box(1,1,1)", scene=False)
    assert risultato["ok"] is True
    args = argomenti(ctx)
    assert "--scene" not in args
    assert Path(args[-1]).parent.name == ".analisi"


def test_errore_di_sintassi_e_geometria_non_a_tenuta(ctx: ToolContext):
    rotto = chiama(ctx, script="a = rotto")
    assert rotto["ok"] is False and "rotto" in rotto["stderr"]
    assert "edit_file" in rotto["hint"]
    bucato = chiama(ctx, script="a = bucato")
    assert bucato["ok"] is False and "tenuta" in bucato["esito"]


@pytest.mark.parametrize(
    "args, frammento",
    [
        ({}, "esattamente uno"),
        ({"file": "a.sculta", "script": "x"}, "esattamente uno"),
        ({"file": "manca.sculta"}, "non esiste"),
        ({"script": "x", "out": ["a.fbx"]}, "non supportata"),
        ({"script": "x", "out": ["a.glb", "b.stl"]}, "un file per tipo"),
        ({"script": "x", "out": ["../fuori.glb"]}, "fuori dal workspace"),
    ],
)
def test_argomenti_rifiutati_senza_lanciare_la_cli(ctx: ToolContext, args, frammento):
    risultato = chiama(ctx, **args)
    assert frammento in risultato["error"]
    assert not (ctx.base / "chiamata.json").exists()


def test_spec_con_argomento(ctx: ToolContext):
    risultato = chiama(ctx, action="spec", topic="curves")
    assert "box(" in risultato["spec"]
    assert argomenti(ctx) == ["spec", "--topic", "curves"]


def test_comando_spento_scritto_o_trovato(monkeypatch, tmp_path: Path):
    # Anche una CLI già installata fuori dal PATH falserebbe il caso assente.
    monkeypatch.setattr(sculta_mod, "cartelle_note", lambda: [])
    assert sculta_mod.comando({"sculta_enabled": False}) is None
    monkeypatch.setattr(shutil, "which", lambda nome: None)
    assert sculta_mod.comando({}) is None
    binario = tmp_path / "sculta.exe"
    binario.write_text("")
    assert sculta_mod.comando({"sculta_cmd": f'"{binario}" --x'}) == [str(binario), "--x"]
    monkeypatch.setattr(shutil, "which", lambda nome: f"/bin/{nome}" if nome == "npx" else None)
    assert sculta_mod.comando({}) == ["/bin/npx", "-y", "sculta-3d"]
    monkeypatch.setattr(shutil, "which", lambda nome: f"/bin/{nome}")
    assert sculta_mod.comando({}) == ["/bin/sculta"]


def test_lo_schema_del_server_segue_la_cli(monkeypatch):
    from server import main as server_main

    nomi = lambda: {t["function"]["name"] for t in server_main.STATE.tools_schema()}  # noqa: E731
    monkeypatch.setattr(sculta_mod, "comando", lambda settings: None)
    assert SCULTA_TOOL not in nomi()
    monkeypatch.setattr(sculta_mod, "comando", lambda settings: ["sculta"])
    assert SCULTA_TOOL in nomi()


def _cli_vera() -> list[str] | None:
    scritto = os.environ.get("SCULTA_TEST_CMD")
    if scritto:
        return scritto.split()
    trovato = shutil.which("sculta")
    return [trovato] if trovato else None


@pytest.mark.skipif(_cli_vera() is None, reason="Sculta non installata")
def test_cli_vera_flangia(tmp_path: Path):
    ctx = ToolContext(workspace=str(tmp_path), sculta_cmd=_cli_vera())
    (tmp_path / "flangia.sculta").write_text(
        "flange = box(4, 2, 0.4)\n  | cut(cyl(0.5, 1))\nsection(flange, 0.0)\n"
    )
    risultato = chiama(ctx, file="flangia.sculta", out=["flangia.glb", "flangia.png"])
    assert risultato["ok"] is True, risultato
    assert "WT=ok" in risultato["output"]
    assert (tmp_path / "flangia.glb").stat().st_size > 0
    assert (tmp_path / "flangia.png").read_bytes()[:4] == b"\x89PNG"


def test_monitor_di_avanzamento():
    """Un eval verde nuovo e' progresso; rosso o ripetuto identico no."""
    from core.ciclo.avanzamento import Avanzamento, Chiamata

    a = Avanzamento()
    args = {"file": "a.sculta", "out": ["a.glb"]}
    rosso = Chiamata(nome=SCULTA_TOOL, args=args, ok=True, esito={"ok": False})
    verde = Chiamata(nome=SCULTA_TOOL, args=args, ok=True, esito={"ok": True})
    assert a.registra_passo(1, [rosso]) is False
    assert a.registra_passo(2, [verde]) is True
    assert a.registra_passo(3, [verde]) is False


def test_windows_trova_npx_fuori_dal_path(monkeypatch, tmp_path: Path):
    """Node installato ma non sul PATH dell'harness: lo si cerca dove sta.

    Si cerca ``npx.cmd`` e non ``npx``: nella cartella di Node c'e' anche lo
    script bash senza estensione, che CreateProcess non sa lanciare.
    """
    nodejs = tmp_path / "nodejs"
    nodejs.mkdir()
    (nodejs / "npx").write_text("#!/bin/sh")
    (nodejs / "npx.cmd").write_text("@echo off")
    monkeypatch.setattr(shutil, "which", lambda nome: None)
    monkeypatch.setattr(sculta_mod, "su_windows", lambda: True)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    for variabile in ("ProgramFiles(x86)", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.delenv(variabile, raising=False)
    assert sculta_mod.comando({}) == [str(nodejs / "npx.cmd"), "-y", "sculta-3d"]
    assert sculta_mod.diagnosi({})["trovata"] is True

    # ...e un sculta installato con npm -g vince su npx
    npm = tmp_path / "Roaming" / "npm"
    npm.mkdir(parents=True)
    (npm / "sculta.cmd").write_text("@echo off")
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert sculta_mod.comando({}) == [str(npm / "sculta.cmd")]


def test_diagnosi_per_le_impostazioni(monkeypatch):
    monkeypatch.setattr(sculta_mod, "trova", lambda nome: None)
    assert sculta_mod.diagnosi({}) == {"trovata": False, "motivo": "non_trovata"}
    assert sculta_mod.diagnosi({"sculta_enabled": False})["motivo"] == "spenta"


def test_il_figlio_vede_la_cartella_di_node(monkeypatch, tmp_path: Path):
    """npx.cmd lancia ``node`` per nome: la sua cartella va nel PATH del figlio."""
    nodejs = tmp_path / "nodejs"
    nodejs.mkdir()
    monkeypatch.setattr(sculta_mod, "cartelle_note", lambda: [nodejs])
    monkeypatch.setenv("PATH", "/usr/bin")
    env = sculta_mod.ambiente([str(nodejs / "npx.cmd"), "-y", "sculta-3d"])
    voci = env["PATH"].split(os.pathsep)
    assert voci[0] == str(nodejs) and voci.count(str(nodejs)) == 1
    assert voci[-1] == "/usr/bin"
