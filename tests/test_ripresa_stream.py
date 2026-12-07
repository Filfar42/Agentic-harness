"""La ripresa dello stream caduto a meta' generazione (review del 07/12/2026).

Il transport riprova da se' solo prima del primo token. Il ciclo invece puo'
rifare il passo intero, ma prima lo faceva solo per i backend che non
dichiarano ``manages_retries`` -- cioe' per nessuno dei backend veri: una
connessione caduta dopo il primo token chiudeva il turno. Il verdetto ora
viaggia sull'evento (``StreamEvent.retryable``), deciso da chi ha
l'eccezione in mano.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from core import agent as agent_mod
from core import backend as backend_mod
from core.backend import BudgetTemporaleEsaurito, StreamEvent, _stream_with_retries
from core.config import GenParams
from core.tools import ToolContext

# ---------------------------------------------------------------------------
# Il transport: chi decide
# ---------------------------------------------------------------------------


def _attempt_che_cade(dopo: int, exc: BaseException):
    """Un tentativo che emette ``dopo`` token e poi solleva ``exc``."""

    def attempt(_deadline: float):
        for i in range(dopo):
            yield StreamEvent("content", text=str(i))
        raise exc

    return attempt


def test_la_caduta_dopo_il_primo_token_e_riprovabile_dal_ciclo():
    eventi = list(_stream_with_retries(
        _attempt_che_cade(2, httpx.RemoteProtocolError("peer closed connection")), 30.0, None,
    ))
    assert [e.kind for e in eventi] == ["content", "content", "error"]
    assert eventi[-1].retryable is True


def test_la_caduta_prima_dell_output_non_si_riprova_due_volte(monkeypatch):
    """Il transport ha gia' fatto i suoi tentativi con backoff: rifarli dal
    ciclo trasformerebbe un servizio spento in un turno che gira a vuoto."""
    monkeypatch.setattr(backend_mod, "_retry_delay", lambda *_a, **_k: 0.0)
    chiamate: list[int] = []

    def attempt(_deadline: float):
        chiamate.append(1)
        raise httpx.ConnectError("refused")
        yield  # pragma: no cover - lo rende un generatore

    eventi = list(_stream_with_retries(attempt, 30.0, None))
    assert len(chiamate) == backend_mod.MAX_ATTEMPTS
    assert eventi[-1].kind == "error" and eventi[-1].retryable is False


def test_il_tetto_di_durata_non_si_riprova(monkeypatch):
    """Rifare il passo vorrebbe dire pagare un'altra generazione lunga quanto
    il tetto."""
    monkeypatch.setattr(backend_mod, "DURATA_MAX_GENERAZIONE_S", 0.15)

    def lento(_deadline: float):
        for i in range(10):
            time.sleep(0.05)
            yield StreamEvent("content", text=str(i))

    eventi = list(_stream_with_retries(lento, 0.1, None))
    assert eventi[-1].kind == "error" and eventi[-1].retryable is False
    assert issubclass(BudgetTemporaleEsaurito, httpx.ReadTimeout)


def test_lo_stop_dell_utente_non_si_riprova():
    eventi = list(_stream_with_retries(
        _attempt_che_cade(1, httpx.ReadError("x")), 30.0, lambda: True,
    ))
    assert eventi[-1].kind == "error" and eventi[-1].retryable is False


# ---------------------------------------------------------------------------
# Il ciclo: chi rifa' il passo
# ---------------------------------------------------------------------------


class BackendCheCade:
    """Come i backend veri: ``manages_retries = True``."""

    manages_retries = True

    def __init__(self, passi: list[list[StreamEvent]]) -> None:
        self.passi = iter(passi)
        self.richieste = 0

    def stream(self, messages: Any, tools: Any, params: Any):
        self.richieste += 1
        yield from next(self.passi, [StreamEvent("content", text="Terminato.")])


def _turno(tmp_path: Path, backend: Any, monkeypatch) -> tuple[list[Any], list[dict]]:
    monkeypatch.setattr(agent_mod, "PAUSA_RIPRESA_S", 0.0)
    messaggi = [{"role": "user", "content": "Spiegami il modulo."}]
    eventi = list(agent_mod.run_turn(
        backend=backend, params=GenParams(model="fake"), tools_schema=[],
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
        ui_messages=messaggi, system_prompt="SYS", env_header=None, max_steps=4,
        enable_nudge=False, require_plan=False, require_summary=False,
        compact_history=False, auto_preview=False, estratto_pensiero=False,
        libreria_attiva=False,
    ))
    return eventi, messaggi


def test_il_ciclo_rifa_il_passo_caduto_anche_se_il_backend_riprova_da_se(tmp_path, monkeypatch):
    backend = BackendCheCade([
        [StreamEvent("content", text="Il modulo fa "),
         StreamEvent("error", text="RemoteProtocolError: peer closed", retryable=True)],
        [StreamEvent("content", text="Il modulo legge i file e li indicizza.")],
    ])
    eventi, messaggi = _turno(tmp_path, backend, monkeypatch)
    fine = eventi[-1]
    assert isinstance(fine, agent_mod.TurnFinished) and fine.reason == "completed"
    assert backend.richieste == 2
    # Il testo del passo caduto non entra in cronologia: il passo si rifa'.
    testi = [m["content"] for m in messaggi if m.get("role") == "assistant"]
    assert testi == ["Il modulo legge i file e li indicizza."]


def test_un_errore_non_riprovabile_chiude_il_turno(tmp_path, monkeypatch):
    backend = BackendCheCade([
        [StreamEvent("error", text="TransportProtocolError: frame rotto", retryable=False)],
    ])
    eventi, _ = _turno(tmp_path, backend, monkeypatch)
    assert eventi[-1].reason == "error"
    assert backend.richieste == 1


@pytest.mark.parametrize("retryable", [None])
def test_senza_verdetto_vale_la_regola_di_prima(tmp_path, monkeypatch, retryable):
    """Un backend che non dice niente: il testo decide, e solo per chi non
    riprova da se'. Un ``manages_retries`` resta com'era: niente ripresa."""
    backend = BackendCheCade([
        [StreamEvent("error", text="HTTP 502: Bad Gateway", retryable=retryable)],
    ])
    eventi, _ = _turno(tmp_path, backend, monkeypatch)
    assert eventi[-1].reason == "error"


def test_le_riprese_restano_due(tmp_path, monkeypatch):
    caduta = [StreamEvent("error", text="ReadError: x", retryable=True)]
    backend = BackendCheCade([caduta, caduta, caduta, caduta])
    eventi, _ = _turno(tmp_path, backend, monkeypatch)
    assert eventi[-1].reason == "error"
    assert backend.richieste == agent_mod.MAX_RIPRESE_STREAM + 1
    # Contate nella telemetria del turno, come ogni altro sollecito.
    assert eventi[-1].usage["nudges"].get("ripresa_stream") == agent_mod.MAX_RIPRESE_STREAM


def test_lo_stop_durante_la_pausa_arriva_subito(tmp_path, monkeypatch):
    """La pausa fra due riprese era un ``time.sleep`` intero, sordo allo stop."""
    monkeypatch.setattr(agent_mod, "PAUSA_RIPRESA_S", 5.0)
    backend = BackendCheCade([
        [StreamEvent("error", text="ReadError: x", retryable=True)],
    ])
    inizio = time.monotonic()
    eventi = list(agent_mod.run_turn(
        backend=backend, params=GenParams(model="fake"), tools_schema=[],
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
        ui_messages=[{"role": "user", "content": "x"}], system_prompt="SYS",
        env_header=None, max_steps=4, enable_nudge=False, require_plan=False,
        require_summary=False, compact_history=False, auto_preview=False,
        estratto_pensiero=False, libreria_attiva=False,
        # Lo stop arriva a pausa gia' cominciata.
        should_stop=lambda: time.monotonic() - inizio > 0.3,
    ))
    assert time.monotonic() - inizio < 2.0
    assert eventi[-1].reason == "stopped"
    assert backend.richieste == 1


# ---------------------------------------------------------------------------
# Troppe chiamate in un passo: si tronca, non si chiude il turno
# ---------------------------------------------------------------------------


def test_oltre_il_tetto_di_chiamate_si_eseguono_le_prime_e_il_turno_continua(tmp_path, monkeypatch):
    """Quaranta read_file in un passo chiudevano il turno con un "Protocol
    error" che nessuna ripresa riconosceva."""
    import json

    from core.tools import TOOLS_SCHEMA

    for i in range(40):
        (tmp_path / f"f{i}.txt").write_text(f"riga {i}\n", encoding="utf-8")
    tetto = agent_mod.MAX_TOOL_CALLS_PER_STEP
    chiamate = [
        StreamEvent("tool_call", tool_call={
            "id": f"c{i}", "name": "read_file",
            "arguments": json.dumps({"filepath": f"f{i}.txt"}),
        })
        for i in range(40)
    ]
    backend = BackendCheCade([chiamate, [StreamEvent("content", text="Letti.")]])
    monkeypatch.setattr(agent_mod, "PAUSA_RIPRESA_S", 0.0)
    messaggi = [{"role": "user", "content": "Leggi tutti i file."}]
    eventi = list(agent_mod.run_turn(
        backend=backend, params=GenParams(model="fake"), tools_schema=TOOLS_SCHEMA,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
        ui_messages=messaggi, system_prompt="SYS", env_header=None, max_steps=4,
        enable_nudge=False, require_plan=False, require_summary=False,
        compact_history=False, auto_preview=False, estratto_pensiero=False,
        libreria_attiva=False,
    ))
    fine = eventi[-1]
    assert fine.reason == "completed"
    assert fine.usage["nudges"].get("chiamate_troncate") == 1
    assistente = next(m for m in messaggi if m.get("tool_calls"))
    assert len(assistente["tool_calls"]) == tetto
    risultati = [m for m in messaggi if m.get("role") == "tool"]
    assert len(risultati) == tetto
    # Ogni chiamata in cronologia ha il suo risultato, e nessun risultato e'
    # di una chiamata scartata.
    assert {m["tool_call_id"] for m in risultati} == {c["id"] for c in assistente["tool_calls"]}
    nota = next(m for m in messaggi if m.get("hidden") and "le altre no" in m["content"])
    assert messaggi.index(nota) > messaggi.index(risultati[-1])
