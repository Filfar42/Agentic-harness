"""Il lavoratore: sotto-turno che scrive dentro un perimetro (15/12/2026)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from core import agent
from core import lavoratore as lavoratore_mod
from core.backend import StreamEvent
from core.ciclo import ripresa
from core.config import DEFAULTS, GenParams
from core.tools import LAVORATORE_TOOLS, TOOLS_SCHEMA, ToolContext, dispatch


class ScriptBackend:
    """Un solo copione per padre e figlio: i passi si consumano in ordine."""

    def __init__(self, steps: list[list[StreamEvent]]) -> None:
        self.steps = iter(steps)

    def stream(self, messages: Any, tools: Any, params: Any, **_: Any):
        yield from next(self.steps, [StreamEvent("content", text="Terminato.")])


def _call(name: str, args: dict[str, Any], ident: str) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": name,
                                               "arguments": json.dumps(args)})


def _gira(tmp_path: Path, steps, ctx: ToolContext | None = None):
    messaggi = [{"role": "user", "content": "aggiungi primo() con i test, usa un lavoratore"}]
    ctx = ctx or ToolContext(workspace=str(tmp_path), sandbox="host")
    eventi = list(agent.run_turn(
        backend=ScriptBackend(steps), params=GenParams(model="fake"),
        tools_schema=[*TOOLS_SCHEMA, *LAVORATORE_TOOLS], tool_ctx=ctx,
        ui_messages=messaggi, system_prompt="SYS", env_header=None, max_steps=12,
        require_plan=False, compact_history=False, auto_preview=False,
        estratto_pensiero=False, libreria_attiva=False, profilo="capace",
    ))
    return eventi, messaggi, ctx


def test_il_lavoratore_scrive_nel_perimetro_e_riferisce(tmp_path):
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    ctx.known_files.add("m.py")
    passi = [
        # padre: affida
        [_call("lavoratore", {"compito": "Scrivi primo(xs) in m.py e il suo test in test_m.py",
                              "file": ["m.py", "test_m.py"],
                              "fatto_quando": "pytest test_m.py passa"}, "L1")],
        # figlio
        [_call("read_file", {"filepath": "m.py"}, "f1")],
        [_call("write_file", {"filepath": "m.py", "content": "def primo(xs):\n    return xs[0]\n"}, "f2"),
         _call("write_file", {"filepath": "test_m.py", "content":
               "from m import primo\n\ndef test_primo():\n    assert primo([2]) == 2\n"}, "f3"),
         _call("write_file", {"filepath": "fuori.py", "content": "y = 2\n"}, "f4")],
        [_call("run_command", {"command": f"{sys.executable} -m pytest -q test_m.py"}, "f5")],
        [StreamEvent("content", text="Scritto primo() in m.py e test_m.py; pytest verde.")],
        # padre: chiude
        [StreamEvent("content", text="Fatto tramite lavoratore.")],
    ]
    eventi, messaggi, ctx = _gira(tmp_path, passi, ctx)
    assert eventi[-1].reason == "completed"
    assert not (tmp_path / "fuori.py").exists()
    risultato = next(m for m in messaggi if m.get("role") == "tool" and m.get("name") == "lavoratore")
    esito = json.loads(risultato["content"]) if isinstance(risultato["content"], str) else risultato["content"]
    assert esito["file_cambiati"] == ["m.py", "test_m.py"]
    assert esito["verifica"] == "verde" and "pytest verde" in esito["referto"]
    # il padre deve rileggere prima di riscrivere
    assert "m.py" not in ctx.known_files and "m.py" in ctx.touched_files
    assert "primo" in ctx.new_symbols
    # e lo dice il rifiuto della scrittura alla cieca
    cieca = json.loads(dispatch(ctx, "write_file", {"filepath": "m.py", "content": "z = 3\n"}))
    assert "error" in cieca


def test_perimetro_non_valido():
    assert isinstance(lavoratore_mod.normalizza_perimetro([]), str)
    assert isinstance(lavoratore_mod.normalizza_perimetro(["../fuori.py"]), str)
    assert isinstance(lavoratore_mod.normalizza_perimetro(["**"]), str)
    assert isinstance(lavoratore_mod.normalizza_perimetro(["/etc/passwd"]), str)
    assert lavoratore_mod.normalizza_perimetro(["./a.py", "a.py", "src\\b.py"]) == ("a.py", "src/b.py")


def test_compito_vago_o_senza_servizio(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    assert "error" in json.loads(dispatch(ctx, "lavoratore", {"compito": "fai i test di coda.py ora", "file": ["a.py"]}))
    ctx.on_lavoratore = lambda *a: {"ok": True}
    assert "error" in json.loads(dispatch(ctx, "lavoratore", {"compito": "test", "file": ["a.py"]}))
    assert json.loads(dispatch(ctx, "lavoratore", {"compito": "scrivi i test di coda.py ora",
                                                   "file": ["a.py"]})) == {"ok": True}


def test_verifica_non_verde_lo_dice(tmp_path):
    passi = [
        [_call("lavoratore", {"compito": "Scrivi la funzione primo in m.py", "file": ["m.py"]}, "L1")],
        [_call("write_file", {"filepath": "m.py", "content": "def primo(xs):\n    return xs[0]\n"}, "f1")],
        [StreamEvent("content", text="Scritto.")],
        [StreamEvent("content", text="Ok.")],
    ]
    _e, messaggi, _ = _gira(tmp_path, passi)
    risultato = next(m for m in messaggi if m.get("role") == "tool" and m.get("name") == "lavoratore")
    esito = json.loads(risultato["content"])
    assert esito["verifica"] != "verde" and "nota" in esito


def test_registro_e_impostazioni():
    assert "lavoratore" in ripresa.EFFETTI
    assert DEFAULTS["lavoratori"] is True


def test_il_server_offre_il_lavoratore_solo_nel_capace(monkeypatch):
    from server.stato import AppState

    monkeypatch.setattr(AppState, "thinking_enabled", lambda self: True)

    def nomi(**s: Any) -> set[str]:
        st = AppState.__new__(AppState)
        st.settings = {**DEFAULTS, "sculta_enabled": False, "progetti": [], **s}
        return {t["function"]["name"] for t in st.tools_schema()}

    assert "lavoratore" in nomi(profilo_agente="capace")
    assert "lavoratore" not in nomi(profilo_agente="guidato")
    assert "lavoratore" not in nomi(profilo_agente="capace", lavoratori=False)
    assert {"processo", "simboli"} <= nomi()
    assert not {"processo", "simboli"} & nomi(strumenti_ricchi=False)


def test_file_cambiati_dal_disco_non_dalle_letture(tmp_path):
    """15/12/2026: il referto elencava come cambiati anche i file solo letti,
    e non diceva che un comando aveva scritto fuori dal perimetro."""
    (tmp_path / "letto.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "fuori.py").write_text("y = 1\n", encoding="utf-8")
    passi = [
        [_call("lavoratore", {"compito": "Scrivi dentro.py leggendo letto.py per riferimento",
                              "file": ["dentro.py"]}, "L1")],
        [_call("read_file", {"filepath": "letto.py"}, "f1")],
        [_call("read_file", {"filepath": "letto.py"}, "f2")],
        [_call("write_file", {"filepath": "dentro.py", "content": "z = 1\n"}, "f3"),
         _call("run_command", {"command": f"{sys.executable} -c \"open('fuori.py','w').write('y = 2')\""}, "f4")],
        [StreamEvent("content", text="Fatto.")],
        [StreamEvent("content", text="Ok.")],
    ]
    _e, messaggi, ctx = _gira(tmp_path, passi)
    risultato = next(m for m in messaggi if m.get("role") == "tool" and m.get("name") == "lavoratore")
    esito = json.loads(risultato["content"])
    assert esito["file_cambiati"] == ["dentro.py", "fuori.py"]
    assert esito["fuori_perimetro"] == ["fuori.py"]
    assert "letto.py" not in ctx.touched_files
