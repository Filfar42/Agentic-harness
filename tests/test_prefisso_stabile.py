"""Livello di pensiero fisso per i server che non riavvolgono la cache.

Misura del 20/12/2026, glimmer-1.5 su Basalt: cache al 9% e prefill pari a un
terzo del turno. Il template di glimmer scrive il livello di pensiero nel
prompt di sistema: modularlo passo per passo costa il ricalcolo di tutto il
prompt -> nel profilo capace il livello resta fisso.
"""

from __future__ import annotations

from core import agent as agent_mod
from core.backend import StreamEvent
from core.config import GenParams
from core.tools import TOOLS_SCHEMA, ToolContext


class _Registra:
    """Registra messaggi e livello di ogni richiesta; tre passi di tool, poi chiude."""

    def __init__(self) -> None:
        self.richieste: list[list[dict]] = []
        self.livelli: list = []

    def stream(self, messages, tools, params):
        self.richieste.append([dict(m) for m in messages])
        self.livelli.append(params.think)
        n = len(self.richieste)
        if n <= 3:
            yield StreamEvent("tool_call", tool_call={
                "id": f"c{n}", "name": "list_files", "arguments": "{}"})
        else:
            yield StreamEvent("content", text="finito")
        yield StreamEvent("usage", usage={"done_reason": "stop"})


def _turno(tmp_path, **kw) -> _Registra:
    be = _Registra()
    schema = [t for t in TOOLS_SCHEMA if t["function"]["name"] == "list_files"]
    list(agent_mod.run_turn(
        backend=be, params=GenParams(model="f", num_ctx=32_768, max_tokens=2_000, think="high"),
        tools_schema=schema, tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
        ui_messages=[{"role": "user", "content": "guarda i file"}],
        system_prompt="S", env_header="E", max_steps=5, skills_block="<skill>x</skill>",
        require_summary=False, require_plan=False, compact_history=False, **kw,
    ))
    return be


def test_nel_capace_il_livello_non_cambia_fra_un_passo_e_l_altro(tmp_path):
    assert set(_turno(tmp_path, profilo="capace").livelli) == {"high"}


def test_nel_guidato_il_livello_scende_passo_per_passo(tmp_path):
    assert len(set(_turno(tmp_path).livelli)) > 1
