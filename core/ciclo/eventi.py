"""Gli eventi che ``run_turn`` emette: il contratto fra il ciclo e chi lo guarda.

Il server li traduce in SSE (``event_to_sse``), la UI li disegna, i test li
contano. Stanno da soli perche' sono un contratto: cambiarne uno vuol dire
cambiare il server e il client, e va visto in un diff che non contenga altro.
``core/agent.py`` li ri-esporta con gli stessi nomi.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from ..cruscotto import Metriche


# ---------------------------------------------------------------------------
# Eventi
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class StepStarted:
    step: int
    total: int


# Il pensiero e la risposta in corso viaggiano a **incrementi**, non piu' come
# testo cumulativo, e questo e' il difetto piu' caro che l'harness abbia avuto.
#
# Com'era: ad ogni token generato si spediva tutto il testo accumulato fino a
# li'. Un passo da 20.000 token di ragionamento sono 20.000 eventi, il primo da
# pochi byte e l'ultimo da 80 kB: nell'ordine dei **centinaia di megabyte** per
# un solo passo, tutti serializzati in JSON, spediti sul filo, tenuti in RAM nel
# buffer del turno (che serve a chi si riattacca) e ridisegnati dal browser una
# volta per token. Il sintomo era il popup di Chrome: "la pagina non risponde".
#
# Com'e': ``append`` porta i soli caratteri nuovi e il client li accoda;
# ``text`` porta il testo completo e il client **sostituisce**. Ne arriva uno
# solo dei due. La regola per chi legge questi eventi e' quindi: se c'e'
# ``append``, accoda; altrimenti sostituisci con ``text``.
#
# Il testo completo continua ad arrivare alla fine di ogni passo, ed e' voluto:
# e' la rete di sicurezza. Un abbonato lento puo' vedersi scartare dei frame
# (``_SUBSCRIBER_QUEUE_MAX``), e con soli incrementi resterebbe con un testo
# sbagliato fino alla fine del turno.
@dataclass(slots=True)
class ReasoningDelta:
    text: str = ""      # testo completo: sostituisce
    append: str = ""    # soli caratteri nuovi: si accoda


@dataclass(slots=True)
class ContentDelta:
    text: str = ""
    append: str = ""


# Quanti aggiornamenti al secondo, al massimo, del testo in corso. Dieci sono
# il punto in cui l'occhio legge ancora un flusso continuo e il browser smette
# di soffrire: il freno non perde niente -- l'aggiornamento saltato viene
# incluso nel successivo, che porta tutto quello che nel frattempo e' arrivato.
STREAM_INTERVALLO_S = 0.1


class Rubinetto:
    """Trasforma il testo accumulato dal parser in incrementi, a passo d'uomo.

    Tiene due cose sole: cosa e' gia' stato spedito, e quando. Da quelle ricava
    se c'e' qualcosa di nuovo da dire e se e' il momento di dirlo.

    Il caso in cui il testo nuovo **non** comincia con quello gia' spedito
    esiste: il parser puo' riscrivere all'indietro quando un tag ``<think>``
    arriva spezzato fra due chunk. Li' non si puo' accodare, e si manda il
    testo intero -- e' raro, e sbagliare da questa parte significa mostrare
    testo doppio.
    """

    __slots__ = ("_pensiero", "_risposta", "_ultimo")

    def __init__(self) -> None:
        self._pensiero = ""
        self._risposta = ""
        self._ultimo = 0.0

    @staticmethod
    def _campi(gia_spedito: str, adesso: str) -> dict[str, str] | None:
        if adesso == gia_spedito:
            return None
        if gia_spedito and adesso.startswith(gia_spedito):
            return {"append": adesso[len(gia_spedito):]}
        return {"text": adesso}

    def aggiorna(self, pensiero: str, risposta: str) -> Iterator[Any]:
        """Gli eventi da mandare adesso: nessuno, se e' troppo presto."""
        adesso = time.monotonic()
        if adesso - self._ultimo < STREAM_INTERVALLO_S:
            return
        campi = self._campi(self._pensiero, pensiero)
        if campi is not None:
            self._pensiero = pensiero
            yield ReasoningDelta(**campi)
        campi = self._campi(self._risposta, risposta)
        if campi is not None:
            self._risposta = risposta
            yield ContentDelta(**campi)
        self._ultimo = adesso


@dataclass(slots=True)
class AssistantTurn:
    content: str
    reasoning: str
    has_tool_calls: bool
    # True quando le tool call sono state estratte dal testo invece di arrivare
    # dal function calling nativo: la UI lo segnala e non stampa il JSON.
    recovered: bool = False
    # Non vuoto quando questa risposta sembrava quella finale ma l'harness ha
    # riaperto il turno (verifica rossa, copertura, revisore, comandi ancora in
    # corso...): dice perche', e la UI la mostra come provvisoria. Senza, chi
    # guarda leggeva "ho finito" e poi vedeva il modello rimettersi a lavorare.
    riaperta: str = ""


@dataclass(slots=True)
class ToolStarted:
    call_id: str
    name: str
    args: dict[str, Any]


@dataclass(slots=True)
class ToolFinished:
    call_id: str
    name: str
    args: dict[str, Any]
    result: str
    duration_s: float
    ok: bool


@dataclass(slots=True)
class AwaitingUserInput:
    """Il ciclo si e' fermato: l'agente ha chiesto qualcosa e aspetta."""

    call_id: str
    question: str
    options: list[dict[str, str]] = field(default_factory=list)
    allow_multiple: bool = False


@dataclass(slots=True)
class TurnFinished:
    reason: str  # "completed" | "max_steps" | "error" | "awaiting_user"
    steps: int
    usage: dict[str, Any] = field(default_factory=dict)
    telemetry: dict[str, Any] = field(default_factory=dict)
    # Stato delle verifiche alla fine del turno. ``reason`` dice **come si e'
    # fermato il turno**, non se il lavoro e' riuscito: "completed" significava
    # anche "ha esaurito i solleciti con due test rossi aperti", e da fuori le
    # due cose erano indistinguibili. Qui c'e' l'altra meta': cosa risulta
    # verificato, cosa e' rimasto rosso e cosa e' stato giustificato per
    # iscritto. Vedi ``core/verifiche.py``.
    qualita: dict[str, Any] = field(default_factory=dict)
    # L'istantanea del turno per il turno dopo (``StatoTurno.istantanea``):
    # perche' si e' fermato, le verifiche rimaste rosse, le chiamate fallite
    # piu' volte, i file scritti. Il server la salva nella sessione e la
    # ripassa a ``run_turn`` al messaggio successivo (``core/ciclo/ripresa.py``).
    checkpoint: dict[str, Any] = field(default_factory=dict)
    # I file creati o modificati nel turno non passano di qui: la UI li ricava
    # dai risultati di write_file/edit_file che gia' riceve (vedi fileTocca in
    # web/app.js). Cosi' la stessa regola vale sia in diretta sia quando una
    # sessione salvata viene riaperta, invece di esistere in due copie che poi
    # divergono. E in nessuno dei due casi la lista la scrive il modello.


@dataclass(slots=True)
class HistoryCompacted:
    """La cronologia e' uscita dalla vista del modello, riassunta.

    Va detto all'utente invece che fatto di nascosto: e' l'unico momento in cui
    l'agente smette di avere davanti quello che ha visto, e se due passi dopo
    dimentica un dettaglio, la spiegazione e' questa e non un capriccio del
    modello.
    """

    messages: int
    tokens_before: int
    tokens_after: int
    summary: str = ""


@dataclass(slots=True)
class NotesUpdated:
    """Il foglio di note e' cambiato: la UI ridisegna la scheda."""

    notes: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class PlanUpdated:
    """Il piano e' cambiato: la UI ridisegna il pannello, niente altro.

    Evento a se' e non un campo di ToolFinished perche' il piano cambia anche
    quando a cambiarlo non e' una tool call visibile, e perche' il pannello
    deve poter reagire senza dover ispezionare il JSON dei risultati.
    """

    steps: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""


@dataclass(slots=True)
class PreviewUpdated:
    """C'e' qualcosa da guardare: un file prodotto o un'applicazione avviata.

    ``payload`` e' None quando l'anteprima va chiusa (processo fermato).
    """

    payload: dict[str, Any] | None = None


@dataclass(slots=True)
class AvvisoHarness:
    """Un avviso dell'harness per chi guarda, che non e' un errore.

    Lo usano i controlli di chiusura: quando il piano e' tutto chiuso,
    l'harness dice *prima* del riepilogo finale cosa va ancora corretto.
    Sul filo SSE e' ``note``, lo stesso avviso che la UI gia' disegna.
    """

    message: str


@dataclass(slots=True)
class AgentError:
    message: str
    # Questo errore indica un backend da ricostruire?
    #
    # ``AgentError`` non e' un errore fatale: e' il canale con cui il ciclo
    # racconta all'utente cosa sta succedendo. Lo emettono il watchdog del
    # pensiero, la risposta troncata, la finestra quasi piena, il finto
    # ``<tool_response>`` -- tutte cose in cui il backend sta benissimo. Il
    # server buttava via l'istanza su **tutti**, e con essa le capability
    # rilevate e la memoria dei fallimenti di ``model_info``: un watchdog del
    # pensiero rimetteva in conto sei secondi di timeout al turno dopo.
    #
    # Il flag e' un dato e non una parola da cercare nel testo: chi emette
    # l'evento sa se il backend e' rotto, chi lo legge no.
    guasto_backend: bool = False


# Tutto cio' che ``run_turn`` puo' emettere, e serve che sia **tutto**: e' il
# contratto su cui il server scrive ``event_to_sse``, e un evento che non
# compare qui e' un evento che chi legge non sa di dover gestire.
# ``HistoryCompacted`` e ``NotesUpdated`` mancavano pur essendo emessi da anni.
@dataclass(slots=True)
class MemoriaProgetto:
    """L'harness sta aggiornando la memoria del progetto, o ha finito.

    ``fase`` e' "inizio" o "fine". Alla fine ``esito`` dice cosa e' cambiato
    (``progetto.EsitoMemoria.as_dict``) e ``motivo`` perche' non e' cambiato
    niente, quando e' cosi' per una ragione che l'utente deve sapere: la
    finestra piena, una risposta illeggibile, un disco che ha detto di no.
    """

    fase: str
    esito: dict[str, Any] = field(default_factory=dict)
    motivo: str = ""
    progetto: str = ""


AgentEvent = (
    StepStarted
    | ReasoningDelta
    | ContentDelta
    | AssistantTurn
    | ToolStarted
    | ToolFinished
    | AwaitingUserInput
    | HistoryCompacted
    | NotesUpdated
    | PlanUpdated
    | PreviewUpdated
    | TurnFinished
    | AgentError
    | AvvisoHarness
    | Metriche
    | MemoriaProgetto
)
