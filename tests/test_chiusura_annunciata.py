"""Le correzioni finali si dicono prima del messaggio di lavoro finito (17/12/2026).

Nel bench scadenze del 17/12 il modello chiudeva il piano, scriveva "tutto
chiuso e verificato" e poi la copertura e il revisore riaprivano il turno:
l'utente leggeva la fine e vedeva il lavoro ripartire. Due rimedi:

- i controlli di chiusura girano quando il piano e' tutto chiuso e la verifica
  e' verde, cioe' prima del riepilogo;
- se un turno si riapre lo stesso dopo una risposta con del testo, quella
  risposta e' segnata come provvisoria, col motivo.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from core import agent
from core import revisore as revisore_mod
from core.backend import StreamEvent
from core.ciclo import reti as reti_mod
from core.config import GenParams
from core.prompts import RIAPERTA_SUFFISSO
from core.tools import SCRIPT_TOOLS, TOOLS_SCHEMA, ToolContext
from server.eventi_sse import event_to_sse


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
        "max_steps": 14, "require_plan": False, "compact_history": False,
        "auto_preview": False, "estratto_pensiero": False, "libreria_attiva": False,
    }
    kwargs.update(opzioni)
    return list(agent.run_turn(**kwargs)), messaggi


def _finto_esegui(rilievi: str, chiamate: list[str]):
    def esegui(testo: str, **_: Any) -> dict[str, Any]:
        chiamate.append(testo)
        return {"rilievi": rilievi, "passi": 3}
    return esegui


PYTEST = f"{sys.executable} -m pytest -q test_m.py"


def _scrivi_codice_e_test(extra: str = "") -> list[StreamEvent]:
    return [
        _call("write_file", {"filepath": "m.py", "content":
              "def primo(xs):\n    return xs[0]\n" + extra}, "w1"),
        _call("write_file", {"filepath": "test_m.py", "content":
              "from m import primo\n\ndef test_primo():\n    assert primo([1]) == 1\n"}, "w2"),
    ]


def _con_piano(extra: str = "") -> list[list[StreamEvent]]:
    """Piano di un punto, codice, verde, punto chiuso: il riepilogo e' vicino."""
    return [
        [_call("manage_plan", {"action": "set", "steps": ["scrivere m.py con i test"]}, "p1")],
        _scrivi_codice_e_test(extra),
        [_call("run_command", {"command": PYTEST}, "r1"),
         _call("manage_plan", {"action": "complete", "note": "verde"}, "p2")],
    ]


def _assistenti_senza_tool(messaggi):
    return [i for i, m in enumerate(messaggi)
            if m["role"] == "assistant" and not m.get("tool_calls")]


def test_revisore_gira_prima_del_riepilogo_se_il_piano_e_chiuso(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui(
        "- m.py:2 -- lista vuota -- IndexError -- pytest .analisi/t.py", chiamate))
    passi = [*_con_piano(),
             [StreamEvent("content", text="Fatto: m.py, e corretto il caso della lista vuota.")]]
    eventi, messaggi = _gira(tmp_path, passi, profilo="capace", revisore=True)
    assert len(chiamate) == 1
    nota = [i for i, m in enumerate(messaggi) if m.get("rete") == "controlli_chiusura"]
    assert len(nota) == 1 and "IndexError" in messaggi[nota[0]]["content"]
    # la nota arriva prima di ogni risposta senza tool: niente "ho finito" da smentire
    assert all(i > nota[0] for i in _assistenti_senza_tool(messaggi))
    assert not any(isinstance(e, agent.AssistantTurn) and e.riaperta for e in eventi)
    avvisi = [e for e in eventi if isinstance(e, agent.AvvisoHarness)]
    assert len(avvisi) == 1 and "revisore" in avvisi[0].message
    assert '"type": "note"' in event_to_sse(avvisi[0])
    assert eventi[-1].reason == "completed"


def test_copertura_detta_prima_del_riepilogo(tmp_path):
    passi = [*_con_piano("\n\ndef secondo(xs):\n    return xs[1]\n"),
             [_call("write_file", {"filepath": "test_s.py", "content":
                    "from m import secondo\n\ndef test_secondo():\n"
                    "    assert secondo([1, 2]) == 2\n"}, "w3")],
             # Il test nuovo va anche eseguito: il verde di prima non lo misura.
             [_call("run_command", {"command": f"{sys.executable} -m pytest -q"}, "r9")],
             [StreamEvent("content", text="Fatto, con il test di secondo.")]]
    eventi, messaggi = _gira(tmp_path, passi, revisore=False)
    nota = [i for i, m in enumerate(messaggi) if m.get("rete") == "controlli_chiusura"]
    assert len(nota) == 1 and "secondo" in messaggi[nota[0]]["content"]
    assert all(i > nota[0] for i in _assistenti_senza_tool(messaggi))
    # la rete a valle non scatta una seconda volta sulla stessa cosa
    assert not any(m.get("rete") == "copertura" for m in messaggi)
    assert not any(isinstance(e, agent.AssistantTurn) and e.riaperta for e in eventi)


def test_niente_da_correggere_niente_nota(tmp_path, monkeypatch):
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("", chiamate))
    passi = [*_con_piano(), [StreamEvent("content", text="Fatto.")]]
    eventi, messaggi = _gira(tmp_path, passi, profilo="capace", revisore=True)
    assert len(chiamate) == 1
    assert not any(m.get("rete") == "controlli_chiusura" for m in messaggi)
    assert not any(isinstance(e, agent.AvvisoHarness) for e in eventi)
    assert eventi[-1].reason == "completed"


def test_senza_piano_la_risposta_riaperta_e_segnata(tmp_path, monkeypatch):
    """Senza piano il momento non si vede: resta la rete a valle, ma detta."""
    chiamate: list[str] = []
    monkeypatch.setattr(revisore_mod, "esegui", _finto_esegui("- m.py:2 -- vuota", chiamate))
    passi = [
        _scrivi_codice_e_test(),
        [_call("run_command", {"command": PYTEST}, "r1")],
        [StreamEvent("content", text="Fatto: m.py con test verdi.")],
        [StreamEvent("content", text="Corretto anche il caso vuoto.")],
    ]
    eventi, messaggi = _gira(tmp_path, passi, profilo="capace", revisore=True)
    riaperte = [e for e in eventi if isinstance(e, agent.AssistantTurn) and e.riaperta]
    assert len(riaperte) == 1 and "Fatto" in riaperte[0].content
    assert riaperte[0].riaperta == reti_mod.motivo_riapertura("revisione")
    salvate = [m for m in messaggi if m.get("riaperta")]
    assert len(salvate) == 1 and "Fatto" in salvate[0]["content"]
    sollecito = next(m for m in messaggi if m.get("rete") == "revisione")
    assert RIAPERTA_SUFFISSO in sollecito["content"]
    # la risposta vera e' l'ultima, e non e' segnata
    assert messaggi[-1]["role"] == "assistant" and not messaggi[-1].get("riaperta")


def test_rete_senza_testo_non_segna_niente(tmp_path):
    """Un passo muto non e' una risposta finale fraintendibile."""
    assert agent._riaperta("", "copertura") == ""
    assert agent._riaperta("  \n", "copertura") == ""
    assert agent._riaperta("Fatto.", "copertura") == reti_mod.motivo_riapertura("copertura")
    assert reti_mod.motivo_riapertura("ignota")


def test_search_files_glob_con_cartella(tmp_path):
    """Bench 17/12: ``glob='scadenze/*.py'`` non trovava file che esistevano."""
    from core.tools import dispatch
    (tmp_path / "scadenze").mkdir()
    (tmp_path / "scadenze" / "lettura.py").write_text("class Dati:\n    pass\n", encoding="utf-8")
    (tmp_path / "altro.py").write_text("class Dati:\n    pass\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")

    def trovati(glob: str) -> list[str]:
        esito = json.loads(dispatch(ctx, "search_files", {
            "pattern": "class Dati", "glob": glob, "output_mode": "files"}))
        return sorted(esito.get("files") or [])

    assert trovati("scadenze/*.py") == ["scadenze/lettura.py"]
    assert trovati("./scadenze/*.py") == ["scadenze/lettura.py"]
    assert trovati("**/lettura.py") == ["scadenze/lettura.py"]
    assert trovati("*.py") == ["altro.py", "scadenze/lettura.py"]
