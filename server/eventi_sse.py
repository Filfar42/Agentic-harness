"""Dagli eventi del ciclo al filo SSE, e il bus degli eventi globali.

``event_to_sse`` traduce gli eventi di ``core/ciclo/eventi.py`` per il
browser; ``EventBus`` porta a tutte le finestre aperte (e al telefono) i
cambi che non appartengono a un turno: chat create, cancellate, rinominate.
``server/main.py`` crea l'istanza (``EVENTS``) e ri-esporta tutto.
"""

from __future__ import annotations

import json
import queue
import threading
import time
from collections.abc import AsyncIterator, Iterator
from dataclasses import asdict, is_dataclass
from typing import Any

from core import agent as agent_mod
from server import runner as runner_mod


# ---------------------------------------------------------------------------
# Serializzazione degli eventi
# ---------------------------------------------------------------------------

_EVENT_NAMES = {
    agent_mod.StepStarted: "step",
    agent_mod.ReasoningDelta: "reasoning",
    agent_mod.ContentDelta: "content",
    agent_mod.AssistantTurn: "assistant",
    agent_mod.ToolStarted: "tool_start",
    agent_mod.ToolFinished: "tool_end",
    agent_mod.AwaitingUserInput: "question",
    agent_mod.PlanUpdated: "plan",
    agent_mod.NotesUpdated: "notes",
    agent_mod.HistoryCompacted: "compacted",
    agent_mod.PreviewUpdated: "preview",
    agent_mod.TurnFinished: "done",
    agent_mod.AgentError: "error",
    agent_mod.AvvisoHarness: "note",
    agent_mod.Metriche: "metriche",
    agent_mod.MemoriaProgetto: "memoria",
}


def sse(event_type: str, payload: dict[str, Any]) -> str:
    return f"data: {json.dumps({'type': event_type, **payload}, ensure_ascii=False)}\n\n"


def ora_del_server() -> float:
    """``t`` sui frame di un turno: l'ora del server, in secondi.

    Le interfacce ci misurano le durate dei blocchi di lavoro e dei pensieri
    ("Ha lavorato 41 s"). Con l'orologio del browser sarebbero sbagliate
    proprio nell'arretrato di un riattacco, che arriva tutto in un istante."""
    return round(time.time(), 3)


def _e_un_guasto_del_backend(event: Any) -> bool:
    """Questo errore giustifica di buttare via l'istanza del backend?

    Lo dice il flag che chi emette l'evento ha impostato, non una parola
    cercata nel testo: il ciclo sa se la connessione e' caduta, il server non
    lo sa. Un elenco di parole avrebbe preso "Il modello ha pensato troppo a
    lungo" e buttato via un backend perfettamente sano.

    Prima li giustificava **tutti**, e ``AgentError`` non e' un errore fatale:
    e' il canale con cui il ciclo racconta all'utente cosa sta succedendo. Lo
    emettono il watchdog del pensiero, la risposta troncata, il finto
    ``<tool_response>``, la finestra quasi piena -- tutte cose in cui il
    backend sta benissimo. E ``forget_backend`` non e' gratis: azzera
    l'istanza, le capability di pensiero e visione, e chiama
    ``forget_model_info()``, cioe' svuota proprio la memoria dei fallimenti
    introdotta per non pagare sei secondi di timeout ad ogni turno.
    """
    return bool(getattr(event, "guasto_backend", False))


def event_to_sse(event: Any) -> str:
    name = _EVENT_NAMES.get(type(event), "unknown")
    payload = asdict(event) if is_dataclass(event) else {"value": str(event)}
    return sse(name, {**payload, "t": ora_del_server()})


class EventBus:
    """Eventi di *processo*: "qualcosa e' cambiato", per chi ascolta.

    ``/api/stream/{id}`` racconta un solo turno a chi lo sta guardando; qui
    passa la notizia larga: e' partito un turno, e' finito, l'agente ha fatto
    una domanda, l'elenco delle chat e' cambiato. Le due interfacce (desktop
    e telefono) se lo sottoscrivono e si ridisegnano da sole, senza polling
    ne' refresh manuale.
    """

    _QUEUE_MAX = 500
    _KEEPALIVE_S = 15.0

    def __init__(self) -> None:
        self._subscribers: list[queue.Queue[str | None]] = []
        self._lock = threading.Lock()
        # Questa e' la risposta che non finisce mai per definizione: ogni
        # scheda aperta sulla UI ne tiene una. Senza questa riga, Ctrl+C non
        # spegne il server finche' c'e' un browser aperto -- uvicorn aspetta
        # educatamente che ``/api/events`` finisca, e non finisce.
        runner_mod.al_spegnimento(self.stacca_tutti)

    def subscribe(self) -> queue.Queue[str | None]:
        sub = runner_mod.SubscriberQueue(self._QUEUE_MAX)
        with self._lock:
            self._subscribers.append(sub)
        return sub

    def stacca_tutti(self) -> None:
        """Chiude tutte le connessioni al bus: un colpetto per ognuna."""
        with self._lock:
            subscribers = list(self._subscribers)
        for sub in subscribers:
            runner_mod.disconnect_subscriber(sub)

    def unsubscribe(self, sub: queue.Queue[str | None]) -> None:
        with self._lock:
            if sub in self._subscribers:
                self._subscribers.remove(sub)

    def publish(self, event_type: str, **payload: Any) -> None:
        frame = sse(event_type, payload)
        with self._lock:
            subscribers = list(self._subscribers)
        for sub in subscribers:
            try:
                sub.put_nowait(frame)
            except queue.Full:
                self.unsubscribe(sub)
                runner_mod.disconnect_subscriber(sub)

    async def async_stream(self) -> AsyncIterator[str]:
        """Wait on loop notifications, leaving request-worker capacity available."""
        sub = self.subscribe()
        assert isinstance(sub, runner_mod.SubscriberQueue)
        sub.attach_loop()
        try:
            yield sse("hello", {"ts": time.time()})
            while not runner_mod.SPEGNIMENTO.is_set():
                try:
                    frame = await sub.next_frame(self._KEEPALIVE_S)
                except TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if frame is None:
                    return
                yield frame
        finally:
            self.unsubscribe(sub)

    def stream(self) -> Iterator[str]:
        """SSE: saluto, poi ogni evento finche' il client resta collegato.

        Finisce in due casi soli: il client se ne va (il generatore viene
        chiuso), oppure il processo si sta spegnendo -- ed e' il secondo che
        va detto, perche' e' l'unico modo che ha Ctrl+C di funzionare.
        """
        sub = self.subscribe()
        try:
            yield sse("hello", {"ts": time.time()})
            while not runner_mod.SPEGNIMENTO.is_set():
                try:
                    frame = sub.get(timeout=self._KEEPALIVE_S)
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue
                if frame is None:      # il colpetto dello spegnimento
                    return
                yield frame
        finally:
            self.unsubscribe(sub)
