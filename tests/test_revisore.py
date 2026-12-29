"""Il revisore dei casi limite e il perimetro dei tool (15/12/2026)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from core import agent
from core import revisore as revisore_mod
from core.agent import StepStarted
from core.backend import StreamEvent
from core.ciclo import profilo as profilo_mod
from core.config import DEFAULTS, GenParams
from core.tools import SCRIPT_TOOLS, TOOLS_SCHEMA, ToolContext, dispatch, fuori_perimetro, is_scratch_path


class ScriptBackend:
    def __init__(self, steps: list[list[StreamEvent]]) -> None:
        self.steps = iter(steps)

    def stream(self, messages: Any, tools: Any, params: Any, **_: Any):
        yield from next(self.steps, [StreamEvent("content", text="Terminato.")])


def _call(name: str, args: dict[str, Any], ident: str) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": name,
                                               "arguments": json.dumps(args)})


def _gira(tmp_path: Path, steps, **opzioni: Any):
    messaggi = [{"role": "user", "content": "scrivi m.py con i test"}]
    kwargs: dict[str, Any] = {
        "backend": ScriptBackend(steps), "params": GenParams(model="fake"),
        "tools_schema": [*TOOLS_SCHEMA, *SCRIPT_TOOLS],
        "tool_ctx": ToolContext(workspace=str(tmp_path), sandbox="host"),
        "ui_messages": messaggi, "system_prompt": "SYS", "env_header": None,
        "max_steps": 12, "require_plan": False, "compact_history": False,
        "auto_preview": False, "estratto_pensiero": False, "libreria_attiva": False,
    }
    kwargs.update(opzioni)
    return list(agent.run_turn(**kwargs)), messaggi


def _codice_e_test() -> list[list[StreamEvent]]:
    return [
        [_call("write_file", {"filepath": "m.py", "content": "def primo(xs):\n    return xs[0]\n"}, "w1"),
         _call("write_file", {"filepath": "test_m.py", "content":
               "from m import primo\n\ndef test_primo():\n    assert primo([1]) == 1\n"}, "w2")],
        [_call("run_command", {"command": f"{sys.executable} -m pytest -q test_m.py"}, "r1")],
        [StreamEvent("content", text="Fatto: m.py con test verdi.")],
    ]


def _finto_esegui(rilievi: str, chiamate: list[str]):
    def esegui(testo: str, **_: Any) -> dict[str, Any]:
        chiamate.append(testo)
        return {"rilievi": rilievi, "passi": 3}
    return esegui


def test_il_revisore_riapre_il_turno_coi_rilievi(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui(
        "- m.py:2 -- lista vuota -- IndexError invece di None -- pytest .analisi/t.py", chiamate))
    passi = [*_codice_e_test(), [StreamEvent("content", text="Corretto il caso vuoto.")]]
    eventi, messaggi = _gira(tmp_path, passi, profilo="capace", revisore=True)
    assert len(chiamate) == 1 and "m.py" in chiamate[0] and "primo" in chiamate[0]
    note = [m["content"] for m in messaggi if m.get("hidden") and "<revisione>" in str(m.get("content"))]
    assert len(note) == 1 and "IndexError" in note[0]
    assert eventi[-1].reason == "completed"
    nomi = [e.name for e in eventi if isinstance(e, agent.ToolFinished)]
    assert nomi.count("revisore") == 1
    # la risposta finale e' quella dopo la revisione
    assert messaggi[-1]["role"] == "assistant" and "caso vuoto" in messaggi[-1]["content"]


def test_il_revisore_riceve_anche_le_regole_in_fondo_alla_richiesta():
    radice = Path(__file__).resolve().parents[1] / "scripts" / "compiti_difficili"
    richieste = [p.read_text(encoding="utf-8").strip() for p in sorted(radice.glob("*/richiesta.md"))]
    assert max(map(len, richieste)) > 2_000
    for richiesta in richieste:
        assert richiesta in revisore_mod.compito(richiesta, "", ["m.py"], [], [])


def test_una_richiesta_enorme_tiene_inizio_e_fine_e_dichiara_il_taglio():
    tetto = revisore_mod.MAX_RICHIESTA_CHARS
    testo = revisore_mod.compito("INIZIO" + "x" * tetto + "FINE", "", ["m.py"], [], [])
    assert "INIZIO" in testo and "FINE" in testo
    assert "10 caratteri della richiesta tolti" in testo and len(testo) < tetto + 500


def test_nessun_rilievo_chiude_subito(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("", chiamate))
    eventi, messaggi = _gira(tmp_path, _codice_e_test(), profilo="capace", revisore=True)
    assert len(chiamate) == 1
    assert eventi[-1].reason == "completed"
    assert not any("<revisione>" in str(m.get("content")) for m in messaggi)


def test_guidato_o_interruttore_spento_niente_revisore(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("- rilievo", chiamate))
    _gira(tmp_path, _codice_e_test(), profilo="guidato", revisore=True)
    _gira(tmp_path, _codice_e_test(), profilo="capace", revisore=False)
    assert chiamate == []
    assert DEFAULTS["revisore"] is True
    assert profilo_mod.PROFILO_CAPACE.revisore and not profilo_mod.PROFILO_GUIDATO.revisore


def test_senza_verifica_verde_niente_revisore(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("- rilievo", chiamate))
    passi = [
        [_call("write_file", {"filepath": "m.py", "content": "x = 1\n"}, "w1")],
        [StreamEvent("content", text="Fatto.")],
    ]
    _gira(tmp_path, passi, profilo="capace", revisore=True)
    assert chiamate == []


def test_il_figlio_legge_tutto_scrive_in_analisi_e_esegue_solo_verifiche(tmp_path):
    visti: dict[str, Any] = {}

    def finto_run_turn(**kw: Any):
        visti.update(kw)
        kw["ui_messages"].append({"role": "assistant", "content": "- m.py:2 -- vuoto -- boom -- cmd"})
        yield StepStarted(step=1, total=10)

    class Finto:
        def scope(self, _):
            return self

    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    esito = revisore_mod.esegui("compito", backend=Finto(), params=GenParams(model="fake"),
                                tools_schema=[*TOOLS_SCHEMA, *SCRIPT_TOOLS], tool_ctx=ctx,
                                env_header=None, run_turn=finto_run_turn)
    assert esito == {"rilievi": "- m.py:2 -- vuoto -- boom -- cmd", "passi": 1,
                     "concluso": True}
    figlio = visti["tool_ctx"]
    assert figlio.readonly_request and figlio.on_delega is None
    assert figlio.filtro_comandi is profilo_mod.comando_di_sola_verifica
    nomi = {t["function"]["name"] for t in visti["tools_schema"]}
    assert nomi <= set(revisore_mod.TOOL_REVISORE) and "script" not in nomi
    assert visti["revisore"] is False and visti["max_steps"] == revisore_mod.MAX_PASSI_REVISORE
    # il padre non e' stato toccato
    assert not ctx.readonly_request and ctx.filtro_comandi is None


def test_nessun_rilievo_e_risposta_vuota_sono_vuoti(tmp_path):
    def finto(testo: str):
        def run_turn(**kw: Any):
            kw["ui_messages"].append({"role": "assistant", "content": testo})
            yield from ()
        return run_turn

    class Finto:
        def scope(self, _):
            return self

    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    for testo in ("NESSUN RILIEVO", "Nessun rilievo.", ""):
        esito = revisore_mod.esegui("c", backend=Finto(), params=GenParams(model="fake"),
                                    tools_schema=[], tool_ctx=ctx, env_header=None,
                                    run_turn=finto(testo))
        assert esito["rilievi"] == ""


def test_file_di_codice():
    assert revisore_mod.file_di_codice(["a.py", "b.md", ".analisi/t.py", "c.ts"]) == ["a.py", "c.ts"]


# --- perimetro e filtro dei comandi ----------------------------------------


def test_fuori_perimetro():
    per = ("src/pagamenti/", "tests/test_pag*.py")
    assert not fuori_perimetro(None, "ovunque.py")
    assert not fuori_perimetro(per, "src/pagamenti/core.py")
    assert not fuori_perimetro(per, "./tests/test_pagamenti.py")
    assert fuori_perimetro(per, "src/altro.py")
    assert fuori_perimetro(per, "tests/test_utenti.py")
    assert not fuori_perimetro(per, ".analisi/prova.py")


def test_scrittura_fuori_perimetro_rifiutata(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", perimetro=("src/",))
    esito = json.loads(dispatch(ctx, "write_file", {"filepath": "altro.py", "content": "x"}))
    assert "error" in esito and "perimetro" in esito["error"]
    assert not (tmp_path / "altro.py").exists()
    esito = json.loads(dispatch(ctx, "write_file", {"filepath": "src/a.py", "content": "x = 1\n"}))
    assert esito.get("status") == "ok", esito


def test_script_rispetta_il_perimetro(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", perimetro=("src/",))
    esito = json.loads(dispatch(ctx, "script", {"code": "write('fuori.txt', 'x')"}))
    assert esito["esito"] != "ok" and "perimetro" in esito["stderr"]
    assert not (tmp_path / "fuori.txt").exists()


def test_filtro_comandi(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host",
                      filtro_comandi=profilo_mod.misura_il_progetto)
    esito = json.loads(dispatch(ctx, "run_command", {"command": "pip install requests"}))
    assert "error" in esito
    esito = json.loads(dispatch(ctx, "script", {"code": "print(1)"}))
    assert "error" in esito


# --- prima prova vera (15/12/2026): il revisore ha cambiato un file ----------


def test_comando_di_sola_verifica():
    from core.ciclo.profilo import comando_di_sola_verifica as ok

    assert ok("python -m pytest .analisi/test_x.py -v")
    assert ok("cd prova && python -m pytest -q 2>&1 | tail -20")
    assert ok("PYTHONPATH=src python -m pytest -q >/dev/null 2>&1; echo $?")
    assert ok("ruff check src")
    assert not ok("python -m pytest -q; sed -i 's/a/b/' src/m.py")
    assert not ok("python -m pytest -q && python -c \"open('m.py','w')\"")
    assert not ok("python -m pytest -q > risultato.txt")
    assert not ok("cat > src/m.py <<EOF\nx\nEOF\npython -m pytest")
    assert not ok("python -m pytest -q | tee log.txt")
    assert not ok("cp .analisi/m.py src/m.py && pytest")
    assert not ok("cd src")


def test_il_revisore_che_cambia_il_progetto_lo_dice(tmp_path):
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")

    def run_turn(**kw: Any):
        (tmp_path / "m.py").write_text("x = 2\n", encoding="utf-8")
        (tmp_path / ".analisi").mkdir(exist_ok=True)
        (tmp_path / ".analisi" / "t.py").write_text("ok\n", encoding="utf-8")
        kw["ui_messages"].append({"role": "assistant", "content": "NESSUN RILIEVO"})
        yield from ()

    class Finto:
        def scope(self, _):
            return self

    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    esito = revisore_mod.esegui("c", backend=Finto(), params=GenParams(model="fake"),
                                tools_schema=[], tool_ctx=ctx, env_header=None, run_turn=run_turn)
    assert esito["file_toccati"] == ["m.py"]
    assert "ATTENZIONE" in esito["rilievi"] and "m.py" in esito["rilievi"]


# --- tracce (16/12/2026) ----------------------------------------------------------


def test_il_sottoturno_lascia_la_traccia(tmp_path, monkeypatch):
    from core import session as session_mod
    from core import tracce

    monkeypatch.setattr(session_mod, "DATA_DIR", tmp_path / "chat")

    def run_turn(**kw: Any):
        kw["ui_messages"].append({"role": "assistant", "content": "- m.py:1 -- caso -- boom -- cmd"})
        yield StepStarted(step=1, total=10)

    class Finto:
        def scope(self, _):
            return self

    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", chat_id="20261216_120000_abc")
    revisore_mod.esegui("compito di prova", backend=Finto(), params=GenParams(model="fake"),
                        tools_schema=[], tool_ctx=ctx, env_header=None, run_turn=run_turn)
    righe = tracce.percorso_sottoturni(ctx.chat_id).read_text(encoding="utf-8").splitlines()
    riga = json.loads(righe[-1])
    assert riga["tipo"] == "revisore" and riga["passi"] == 1
    assert riga["compito"] == "compito di prova"
    assert riga["messaggi"][-1]["content"].startswith("- m.py:1")
    assert riga["esito"]["rilievi"]


def test_i_solleciti_portano_il_nome_della_rete(tmp_path, monkeypatch):
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("- rilievo vero", []))
    passi = [*_codice_e_test(), [StreamEvent("content", text="Corretto.")]]
    _e, messaggi = _gira(tmp_path, passi, profilo="capace", revisore=True)
    assert [m["rete"] for m in messaggi if m.get("hidden") and m.get("rete")] == ["revisione"]


def test_il_revisore_vero_non_modifica_il_progetto(tmp_path):
    """29/12/2026: ``run_turn`` ricalcolava ``readonly_request`` dal testo del
    compito e annullava il divieto. In E1 il revisore ha rotto cassa.py, che
    passava tutti i casi. Qui il ciclo e' quello vero, non un finto."""
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")

    class Backend(ScriptBackend):
        def scope(self, _):
            return self

    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", known_files={"m.py"})
    passi = [
        [_call("read_file", {"filepath": "m.py"}, "l1")],
        [_call("edit_file", {"filepath": "m.py", "old_string": "x = 1", "new_string": "x = 2"}, "e1")],
        [_call("write_file", {"filepath": ".analisi/../m.py", "content": "x = 3\n"}, "w1")],
        [_call("write_file", {"filepath": ".analisi/test_r.py", "content": "def test_r():\n    pass\n"}, "w2")],
        [StreamEvent("content", text="NESSUN RILIEVO")],
    ]
    testo = revisore_mod.compito("Completa m.py: correggi x.", "", ["m.py"], [], [])
    esito = revisore_mod.esegui(testo, backend=Backend(passi), params=GenParams(model="fake"),
                                tools_schema=TOOLS_SCHEMA, tool_ctx=ctx, env_header=None,
                                run_turn=agent.run_turn)
    assert (tmp_path / "m.py").read_text(encoding="utf-8") == "x = 1\n"
    assert (tmp_path / ".analisi" / "test_r.py").exists()
    assert "file_toccati" not in esito and esito["passi"] == 5
    assert not ctx.readonly_request and not ctx.sola_lettura


def test_i_due_punti_non_escono_dal_banco_di_prova_ne_dal_perimetro():
    assert is_scratch_path(".analisi/t.py") and is_scratch_path("./.analisi/sub/../t.py")
    assert not is_scratch_path(".analisi/../cassa.py")
    assert not is_scratch_path(".analisi\\..\\cassa.py")
    assert fuori_perimetro(("src/*",), ".analisi/../cassa.py")
    assert fuori_perimetro(("src/*",), "src/../cassa.py")
    assert not fuori_perimetro(("src/*",), "src/a.py")
