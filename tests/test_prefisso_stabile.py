"""Prefisso stabile per i server che non riavvolgono la cache.

Misura del 20/12/2026, glimmer-1.5 su Basalt: cache al 9% e prefill pari a un
terzo del turno. Il server riusa un prompt solo se il nuovo ne e' un'estensione
esatta; se diverge *dentro* il prompt di prima, un modello ibrido torna
all'unico checkpoint (la fine del prompt di sistema) e ricalcola tutto.

Due cause, due interruttori:
* il blocco di coda (piano, note, libreria) tolto e rimesso in fondo a ogni
  passo -> ``coda_persistente``;
* il livello di pensiero modulato passo per passo, che il template di glimmer
  scrive nel prompt di sistema -> ``livello_pensiero_fisso``.
"""

from __future__ import annotations

from itertools import pairwise

from core import agent as agent_mod
from core.backend import StreamEvent
from core.ciclo.messaggi import build_api_messages
from core.config import GenParams
from core.tools import TOOLS_SCHEMA, ToolContext


def _ui(passi: int) -> list[dict]:
    ui = [{"role": "user", "content": "compito"}]
    for i in range(passi):
        ui += [
            {"role": "assistant", "content": "", "tool_calls": [{
                "id": f"c{i}", "type": "function",
                "function": {"name": "list_files", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": f"c{i}", "name": "list_files", "ok": True,
             "content": '{"files": []}'},
        ]
    return ui


def test_la_coda_fissata_resta_dove_il_modello_l_ha_letta():
    ui = _ui(1)
    passo_1 = build_api_messages(ui, system_prompt="S", env_header="E",
                                 plan_block="<piano>1</piano>")
    fissate = [(ui[-1], "<piano>1</piano>")]
    ui += _ui(2)[3:]
    passo_2 = build_api_messages(ui, system_prompt="S", env_header="E",
                                 plan_block="<piano>2</piano>", code_fissate=fissate)
    # Il prompt di prima e' un prefisso esatto di quello nuovo.
    assert passo_2[:len(passo_1)] == passo_1
    assert passo_2[-1] == {"role": "user", "content": "<piano>2</piano>"}


def test_una_coda_uguale_all_ultima_non_si_ripete():
    ui = _ui(2)
    out: list[str] = []
    api = build_api_messages(ui, system_prompt="S", env_header="E",
                             plan_block="<piano>1</piano>",
                             code_fissate=[(ui[2], "<piano>1</piano>")], coda_out=out)
    assert [m["content"] for m in api].count("<piano>1</piano>") == 1
    assert out == [""], "niente da fissare: la coda non e' stata aggiunta"


def test_un_inserimento_in_mezzo_non_sposta_la_coda_fra_chiamata_e_risultato():
    """Il guasto della prima prova: compattazione e selezione *inseriscono* in
    cronologia, e la coda agganciata a un indice e' finita fra un assistant
    con tool_calls e il suo risultato (HTTP 400 dal template)."""
    ui = _ui(2)
    fissate = [(ui[2], "<piano>1</piano>")]
    ui.insert(1, {"role": "user", "content": "inserito", "hidden": True})
    api = build_api_messages(ui, system_prompt="S", env_header="E",
                             plan_block="<piano>1</piano>", code_fissate=fissate)
    ruoli = [(m["role"], m.get("content")) for m in api]
    i = ruoli.index(("user", "<piano>1</piano>"))
    assert api[i - 1]["role"] == "tool" and api[i + 1]["role"] == "assistant"
    for a, b in pairwise(api):
        if a.get("tool_calls"):
            assert b["role"] == "tool"


def test_senza_l_interruttore_la_coda_si_sposta_come_prima():
    ui = _ui(2)
    api = build_api_messages(ui, system_prompt="S", env_header="E",
                             plan_block="<piano>2</piano>")
    assert [m.get("content") for m in api if m["role"] == "user"] == [
        "compito", "<piano>2</piano>"]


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


def _estensioni(richieste: list[list[dict]]) -> list[bool]:
    return [b[:len(a)] == a for a, b in pairwise(richieste)]


def test_con_la_coda_persistente_ogni_prompt_estende_il_precedente(tmp_path):
    be = _turno(tmp_path, coda_persistente=True)
    assert len(be.richieste) >= 3
    assert all(_estensioni(be.richieste))


def test_senza_la_coda_persistente_il_prompt_diverge_dentro_il_precedente(tmp_path):
    be = _turno(tmp_path)
    assert not any(_estensioni(be.richieste))


def test_il_livello_fisso_non_cambia_fra_un_passo_e_l_altro(tmp_path):
    assert set(_turno(tmp_path, livello_pensiero_fisso=True).livelli) == {"high"}
