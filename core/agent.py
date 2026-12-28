"""Ciclo agentico, costruzione del contesto e parser di fallback.

Il loop e' un **generatore di eventi** e non sa niente dell'interfaccia: la UI
consuma gli eventi e decide come disegnarli. Cosi' un problema di rendering e
uno di orchestrazione restano due problemi distinti, e il ciclo si prova a
secco senza un browser.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import logging
import os
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePath
from typing import Any
from collections.abc import Callable, Generator, Iterator, Sequence

from .backend import PREFISSO_NOTA_HARNESS, StreamEvent
from .cruscotto import Metriche, Tachimetro  # noqa: F401 - Metriche ri-esportata (server)

from .context import deposit_references
from .inference import service_text
from .telemetry import track_backend
from .jsonsafe import JsonBoundaryError, loads_object
from .config import (
    HISTORY_COMPACT_THRESHOLD,
    budgets_for,
    finestra_efficace,
)
from .compaction import (
    SOGLIA_DEFAULT,
    TETTO_TOKEN_DEFAULT,
)
from .limiti import MARGINE_FINESTRA, tetto_compattazione_effettivo

from . import delega as delega_mod
from . import revisore as revisore_mod
from . import sandbox as sandbox_mod
from . import lavoratore as lavoratore_mod
from . import deposito as deposito_mod
from . import libreria
from . import pensiero
from . import regia_pensiero as regia
from .ciclo import specifica as specifica_mod
from .ciclo import confronto as confronto_mod
from .ciclo import regole as regole_mod
from .ciclo import test_partenza as test_partenza_mod
from . import spec_delega as spec_delega_mod
from . import memoria_progetto as memoria_mod
from . import progetto as progetto_mod
from . import wiki_search as wiki_search_mod
from . import verifiche as verifiche_mod
from .notes import render_block as render_notes
from .plan import render_block, render_summary
from .prompts import (
    CONTROLLI_CHIUSURA_NOTA,
    COVERAGE_NUDGE,
    DELEGA_ESEMPIO,
    RIAPERTA_SUFFISSO,
    REVISIONE_NOTA,
    TEST_PARTENZA_NOTA,
    PROMPT_RIEPILOGO_FINALE,
    PROMPT_RIEPILOGO_STALLO,
    render_promemoria_batch,
    render_ripresa,
    render_verifiche_aperte,
)
from .textutils import (
    ThinkStreamParser,
    chars_for_tokens,
    estimate_messages_tokens,
    estimate_tokens,
    strip_think,
    strip_tool_wrappers,
)
from .tools import (
    ASK_USER_TOOL,
    NOTES_TOOL,
    PLAN_TOOL,
    PREVIEW_TOOL,
    ToolContext,
    dispatch,
    esito_comando_finito,
    is_scratch_path,
    looks_like_readonly_request,
    looks_like_test_file,
    normalise_question,
    preview_kind,
    preview_root,
    reset_scratch,
    uncovered_symbols,
    validate_tool_arguments,
)

# Il ciclo a stati (25/09/2026): stato del turno, reti di sicurezza, monitor di
# avanzamento, ripresa. I segnali testuali e i rilevatori di stallo stavano qui:
# si ri-esportano con gli stessi nomi, perche' test e script li importano da
# ``core.agent``.
from .ciclo import reti as reti_mod
from .ciclo.controprove import Controprove
from .ciclo import ripresa as ripresa_mod
from .strumenti import attesa as attesa_mod
from .ciclo import profilo as profilo_mod
from . import selezione as selezione_mod
from .ciclo.avanzamento import Chiamata, leggi_esito
from .ciclo.visibilita import VistaLetture
from .ciclo.reti import (  # noqa: F401 - ri-esportati
    LOOP_THRESHOLD,
    MAX_ESPLORAZIONI_SENZA_DELEGA,
    MAX_TRUNCATED_NUDGES,
    MAX_VERIFY_NUDGES,
)
from .ciclo.segnali import (  # noqa: F401 - ri-esportati
    MAX_PAROLA_PERCORSO,
    MIN_ARTEFATTI,
    REQUIRED_ARGS,
    _as_tool_call,
    _PAROLA_PERCORSO,
    artefatti_nominati,
    extract_json_objects,
    is_streaming_tool_json,
    looks_like_clarifying_question,
    looks_like_raw_tool_json,
    looks_like_unexecuted_action,
    looks_multi_step,
    nomi_chiamate_nel_testo,
    parse_text_tool_call,
    parse_text_tool_calls,
    user_expects_tool_use,
)
from .ciclo.stato import (
    TOOL_ESPLORATIVI,
    StatoTurno,
)

# Eventi, costruzione dei messaggi, domande e gestione della cronologia
# stanno in ``core/ciclo/`` (punto 10 della review del 07/12/2026). Si
# ri-esportano con gli stessi nomi: server, test e script li importano da qui.
from .ciclo.eventi import (  # noqa: F401 - ri-esportati
    StepStarted,
    ReasoningDelta,
    ContentDelta,
    STREAM_INTERVALLO_S,
    Rubinetto,
    AssistantTurn,
    ToolStarted,
    ToolFinished,
    AwaitingUserInput,
    TurnFinished,
    HistoryCompacted,
    NotesUpdated,
    PlanUpdated,
    PreviewUpdated,
    AgentError,
    AvvisoHarness,
    MemoriaProgetto,
    AgentEvent,
)
from .ciclo.messaggi import (  # noqa: F401 - ri-esportati
    _compact_tool_result,
    _ARGOMENTI_PESANTI,
    MIN_CORPO_DA_POTARE,
    _prune_tool_call,
    _costo_argomenti_pesanti,
    risultati_integrali,
    zona_integrale,
    copie_superate,
    build_api_messages,
    _esito_del_tool,
)
from .ciclo.domande import (  # noqa: F401 - ri-esportati
    pending_question,
    resume_with_answer,
    GATE_PIANO,
    PUNTI_PER_IL_CANCELLO,
)
from .ciclo.cronologia import (  # noqa: F401 - ri-esportati
    context_pressure,
    compatta_cronologia,
    proponi_selezione,
    MARGINE_SCARTO,
    drop_oldest_turns,
)

logger = logging.getLogger(__name__)
MAX_TOOL_CALLS_PER_STEP = 32


# Livelli di pensiero, dal piu' economico al piu' caro. Solo questi si possono
# abbassare: un ``think`` booleano non ha una manopola da girare.
_THINK_LEVELS = ("low", "medium", "high", "max")


# Da questo passo in poi, con un punto del piano aperto, si e' dentro
# l'esecuzione da un pezzo: la mossa e' gia' stata scelta due volte, e il
# pensiero scende di **due** scalini invece di uno. Il numero viene dalla
# sessione del 19/08/2026 (Qwen3.8:27b, ctx 98k): al passo 3 di un punto aperto
# il modello produceva ancora 41.000 e 49.000 caratteri di solo pensiero prima
# di una edit_file -- non stava decidendo, stava rileggendosi.
DEEP_STEP = 3


# Riserva fra il prompt e il tetto di generazione, in token.
#
# La stima dei token non e' il tokenizer: e' una regola su caratteri e parole,
# e sbaglia in entrambe le direzioni. Un margine serve perche' l'errore che
# conta e' solo uno dei due -- sottostimare il prompt vuol dire promettere al
# modello uno spazio che il server non ha, ed e' esattamente la condizione che
# taglia le tool call a meta'.
# Il numero vive in ``core/limiti.py`` (``MARGINE_FINESTRA``, importato sopra):
# serve anche alla soglia di compattazione effettiva.

# Sotto questo tetto un passo agentico non ha piu' senso: non ci sta un
# pensiero, una risposta e una chiamata. Meglio saperlo prima di generare.
TETTO_INUTILE = 512


# Estremi del fattore con cui la stima dei token si corregge sulla misura del
# server (vedi ``calibra_stima``). Sotto 1 non si scende: sovrastimare costa un
# tetto di generazione un po' piu' basso, sottostimare costa la chiamata
# tagliata a meta'. Sopra 2 la misura e' piu' probabilmente sbagliata della
# stima (un prompt con immagini, un server che conta altro).
FATTORE_STIMA_MIN = 1.0
FATTORE_STIMA_MAX = 2.0


def calibra_stima(prompt_reale: Any, stimati: int) -> float | None:
    """Rapporto fra i token del prompt contati dal server e quelli stimati.

    La stima e' una regola sui caratteri (3,6 per token). Su JSON con molti
    escape, codice indentato o testo con accenti il tokenizer di Qwen ne fa di
    piu': a 60.000 token stimati un errore del 15% sono 9.000 token, contro un
    ``MARGINE_FINESTRA`` di 768. E' la stessa specie di guasto della chiamata
    tagliata del 29/08: il tetto di generazione promette spazio che non c'e'.

    Il server il numero vero lo dice gia', in ``usage.prompt_tokens``, a ogni
    passo. Qui lo si usa per correggere i passi successivi dello stesso turno.
    ``None`` quando la misura non e' utilizzabile.
    """
    if type(prompt_reale) not in (int, float) or prompt_reale <= 0 or stimati <= 0:
        return None
    return max(FATTORE_STIMA_MIN, min(FATTORE_STIMA_MAX, float(prompt_reale) / float(stimati)))


def fattore_dalla_cronologia(ui_messages: Sequence[dict[str, Any]]) -> float | None:
    """Il fattore di correzione della stima registrato all'ultimo passo.

    La misura vale per la conversazione, non per il turno: e' lo stesso
    tokenizer sullo stesso genere di testo. Si legge dalla traccia ``think``
    che ogni passo lascia sul messaggio dell'assistente, cosi' sopravvive
    anche a un riavvio dell'harness.
    """
    for msg in reversed(ui_messages):
        if msg.get("role") != "assistant":
            continue
        traccia = msg.get("think")
        valore = traccia.get("fattore_stima") if isinstance(traccia, dict) else None
        if type(valore) in (int, float) and valore > 0:
            return max(FATTORE_STIMA_MIN, min(FATTORE_STIMA_MAX, float(valore)))
    return None


def tetto_per_la_finestra(
    api_messages: Sequence[dict[str, Any]], num_ctx: int, max_tokens: int,
    *, reserved_tokens: int = 0, fattore: float = 1.0,
) -> tuple[int, int]:
    """Il tetto di generazione che ci sta **davvero**, e lo spazio rimasto.

    ``max_tokens`` e ``num_ctx`` sono due impostazioni indipendenti, e nessuno
    le confrontava: con una finestra da 32k e un tetto da 16k basta un prompt
    di 24k -- cioe' il livello a cui la compattazione lascia le cose -- perche'
    la somma sfondi. Il server non rifiuta: genera finche' la finestra e'
    piena e poi si ferma, dove capita. Se capita dentro gli argomenti di una
    tool call, quello che arriva qui e' JSON monco.

    Non e' un problema di llama.cpp -- vale per qualunque endpoint -- ma li' e'
    peggiore, perche' la finestra la fissa ``-c`` al lancio e non si allarga
    chiedendo, e perche' il server puo' rispondere con un *context shift*
    silenzioso invece che con un errore.

    Ritorna ``(tetto, spazio)``. ``spazio`` viaggia a parte perche' e' il
    numero che vale la pena raccontare: dice quanto manca alla parete, non
    quanto si e' deciso di chiedere.
    """
    if num_ctx <= 0 or max_tokens <= 0:
        return max_tokens, 0
    # ``fattore`` e' la correzione misurata dal server (``calibra_stima``):
    # 1.0 finche' non c'e' una misura, cioe' il comportamento di sempre.
    stimati = (estimate_messages_tokens(api_messages) + reserved_tokens) * max(1.0, fattore)
    spazio = int(num_ctx - stimati - MARGINE_FINESTRA)
    return min(max_tokens, max(spazio, 0)), spazio



def argomenti_illeggibili(
    arguments: str, done_reason: str, max_tokens: int
) -> dict[str, Any]:
    """Il risultato da restituire quando gli argomenti di una tool call non
    sono JSON valido.

    Due cause diversissime, finora raccontate con la stessa frase:

    * il modello ha scritto male il JSON -- succede, si riemette e passa;
    * la **generazione e' stata tagliata** a meta' della chiamata, perche' il
      tetto di ``max_tokens`` o la finestra del server sono finiti prima.

    Nel secondo caso "Argomenti JSON malformati / riemetti un oggetto JSON
    valido" e' un consiglio che non puo' funzionare: riemettere la stessa
    chiamata la fa finire nello stesso punto, e il ciclo si ripete finche' i
    passi non sono esauriti. Il server lo dice -- ``finish_reason: length`` --
    e da oggi lo dice anche a noi (vedi ``done_reason`` nel transport
    OpenAI-compatibile, dove per anni non e' stato letto).

    La coda degli argomenti viaggia comunque: e' l'unico modo, per chi legge
    il pannello, di vedere *dove* si e' fermata.
    """
    coda = (arguments or "")[:300]
    if done_reason != "length":
        return {
            "error": "Argomenti JSON malformati.",
            "hint": "Riemetti la chiamata con un oggetto JSON valido.",
            "received": coda,
        }
    return {
        "error": "Chiamata troncata: la generazione si e' fermata a meta' degli argomenti.",
        "causa": (
            "Il server ha chiuso con 'length'. O e' finito il tetto di "
            f"max_tokens ({max_tokens} token), o e' finito lo spazio nella "
            "finestra di contesto: in entrambi i casi la chiamata non e' mai "
            "stata emessa per intero."
        ),
        "hint": (
            "Riemetterla identica finira' nello stesso punto. Spezzala: meno "
            "contenuto per chiamata, piu' chiamate -- per esempio una scrittura "
            "corta e poi un edit_file che aggiunge il resto."
        ),
        "received": coda,
    }


def watchdog_chars_for_step(max_tokens: int, step: int) -> int:
    """Caratteri di ragionamento oltre i quali il passo viene interrotto.

    Due limiti, e vince il piu' stretto:

    * la **quota** del budget di generazione (``WATCHDOG_RATIO``), che protegge
      dal caso "il pensiero si mangia tutto e non resta niente per l'azione";
    * un **tetto assoluto** (``THINK_CEILING_*``), che protegge dal caso in cui
      il budget e' cosi' largo che la quota non limita piu' niente.

    Il secondo e' quello nuovo, e il motivo e' aritmetico: la quota e' una
    frazione di ``max_tokens``, quindi cresce con la finestra. Passando da 16k
    a 98k di contesto la soglia e' passata da 4.500 a 17.600 token senza che
    nessuno l'avesse deciso. Un tetto in token non si muove quando si cambia
    macchina.

    Con ``max_tokens`` piccolo il minimo resta la quota: sulle finestre strette
    il comportamento e' identico a prima.
    """
    if max_tokens <= 0:
        return 0
    tetto = THINK_CEILING_FIRST if step <= 1 else THINK_CEILING_STEP
    return chars_for_tokens(min(max_tokens * WATCHDOG_RATIO, tetto))


def think_for_step(configured: Any, _plan: Any, step: int, tipo: str | None = None) -> Any:
    """Livello di pensiero da usare in questo passo.

    L'idea: **pensare a lungo serve a decidere, non a eseguire**. Il primo
    passo di una fase resta al livello configurato: e' li' che si legge la
    richiesta o il nuovo punto del piano. I passi successivi hanno gia' la
    decisione e i risultati dei tool; ripagarla per intero e' tempo di GPU
    speso per riottenere la stessa risposta. Vale anche senza piano: un lavoro
    semplice non deve restare per sempre al livello massimo solo perche' non
    aveva bisogno di manage_plan.

    Si scende di uno dal secondo passo della fase e di **due** da
    ``DEEP_STEP`` in poi. Il pavimento resta 'low' e non si azzera mai: su un modello che ragiona
    togliere del tutto il pensiero peggiora le tool call, che e' esattamente il
    problema che si voleva evitare.

    ## Quando non puo' fare niente, e perche' non si vedeva

    Con ``native_think`` impostato su **'auto'** -- che e' il default --
    ``AppState.think_setting`` ritorna un **booleano** (la capability rilevata
    dal modello), non un livello: qui non c'e' nessuna scala su cui scendere e
    la funzione restituisce il valore intatto. La modulazione, cioe', esiste
    solo se l'utente ha scelto un livello esplicito.

    Non e' un difetto di questa funzione ed e' un fatto che va **visto**: nelle
    quattro sessioni qwen3.8 misurate il 23/08/2026 il pensiero non si
    accorciava mai col passo, e dai `<think>` salvati non c'era modo di capire
    se lo scalino non si applicasse o non si notasse. Adesso la traccia sul
    messaggio dell'assistente scrive sia il livello configurato sia quello
    davvero chiesto: ``configurato: "on"`` vuol dire esattamente questo --
    booleano, niente da modulare.
    """
    if not isinstance(configured, str):
        return configured          # booleano: niente da modulare
    livello = configured.strip().lower()
    if livello not in _THINK_LEVELS:
        return configured
    # Il tipo del punto decide di quanto scendere (``regia.scalini_livello``):
    # su un punto di diagnosi non si scende al secondo passo come su una
    # modifica gia' decisa. Senza tipo il comportamento e' quello di prima.
    scalini = regia.scalini_livello(tipo, step, DEEP_STEP)
    if not scalini:
        return configured
    return _THINK_LEVELS[max(0, _THINK_LEVELS.index(livello) - scalini)]


# Sentinella: "questa chiamata non ha niente a che vedere con l'anteprima".
# Serve perche' ``None`` significa gia' qualcosa di preciso -- chiudi
# l'anteprima -- e i due casi non vanno confusi.
_NO_PREVIEW = object()


def render_preview_note(preview: dict[str, Any] | None) -> str:
    """Cosa l'utente ha davanti nel pannello, detto al modello.

    Il pannello si apre **da solo** quando l'agente scrive un file visuale, e
    quello e' un fatto che lui non puo' dedurre da nessuna parte: l'ha aperto
    l'harness, non lui. Senza questa riga il comportamento osservato e'
    inevitabile -- prova a mostrare una cosa che e' gia' sullo schermo, o a
    riavviare un server che sta gia' girando.
    """
    if not preview:
        return ""
    if preview.get("kind") == "app":
        # Terminale e schermo sono due porte come le altre, ma per chi guarda
        # sono cose diverse -- e la mossa sbagliata e' diversa: riavviare un
        # server e' inutile, riavviare il terminale dell'utente gli butta via
        # quello che ci stava facendo.
        modo = preview.get("mode")
        if modo == "terminal":
            cosa = f"un terminale della sandbox, aperto sulla porta {preview.get('port')}"
            coda = (
                "E' suo, non tuo: i comandi continua a darli con run_command. "
                "Non riaprirlo e non fermarlo senza che te lo chieda -- "
                "potrebbe averci qualcosa a meta'."
            )
        elif modo == "gui":
            cosa = f"{preview.get('title') or 'una finestra'}, sulla porta {preview.get('port')}"
            coda = (
                "La finestra e' gia' davanti a lui e ci puo' cliccare dentro. "
                "Non rilanciarla: se hai cambiato il codice, fermala con "
                "action='stop' e riaprila con action='gui'."
            )
        else:
            cosa = (
                f"un'applicazione che hai avviato tu, in esecuzione sulla porta "
                f"{preview.get('port')} ({preview.get('url_path') or '/'})"
            )
            coda = (
                "E' gia' in esecuzione e gia' sul suo schermo: non riavviarla. "
                "Usa preview action='stop' per fermarla, o action='serve' su "
                "un'altra porta solo se ti serve una seconda applicazione."
            )
    else:
        percorso = str(preview.get("path") or "")
        radice = preview.get("root")
        if percorso.lower().endswith((".html", ".htm")):
            dove = f"la cartella {radice}" if radice else "la cartella del workspace"
            cosa = (
                f"la pagina {percorso}, servita insieme a tutta {dove}: fogli "
                "di stile, script e immagini ci sono gia'"
            )
        else:
            cosa = f"il file {percorso}"
        # Il pannello si ricarica da solo ad ogni write_file dentro la cartella
        # mostrata. Senza dirglielo il modello richiama preview dopo ogni
        # correzione -- un passo intero per non fare niente, e la stessa
        # ragione per cui questo blocco esiste.
        coda = (
            "E' gia' sul suo schermo e si ricarica da sola ogni volta che "
            "scrivi un file di quella cartella: non richiamare preview dopo "
            "una modifica. Chiamalo solo per mostrare qualcosa di diverso."
        )
        if percorso.lower().endswith((".html", ".htm")):
            # L'unico motivo legittimo per richiamarlo sulla stessa pagina, e
            # va detto qui: il pannello si e' aperto da solo su un write_file,
            # e quella strada mostra il file senza accendere niente.
            coda += (
                " L'unica eccezione: se la pagina ha bisogno del suo backend, "
                "chiama preview action='file' su di lei -- l'harness riconosce "
                "il progetto e lo avvia."
            )
    return f"<anteprima>\nL'utente sta guardando {cosa}.\n</anteprima>\n{coda}"


def preview_from_result(
    name: str, args: dict[str, Any], result: str, ok: bool, *, auto: bool = True
) -> Any:
    """L'anteprima implicata da una tool call, se ce n'e' una.

    Due sorgenti, e la distinzione e' il cuore del progetto di questa funzione:

    * il tool ``preview``, quando il modello **dichiara** cosa mostrare. Qui il
      payload lo costruisce lui e noi lo passiamo;
    * un ``write_file``/``edit_file`` su un file con una resa visiva, dove
      l'anteprima si **deduce**. Chiedere al modello di annunciare ogni file
      che scrive costerebbe un round-trip a testa e verrebbe dimenticato: se
      l'informazione ce l'abbiamo gia', deve essere gratis.

    Il dedotto si ferma ai tipi renderizzabili (.md, .html, .svg, immagini,
    .pdf). Su un .py no: dieci file di codice scritti di fila sarebbero dieci
    anteprime che nessuno ha chiesto, e il pannello diventerebbe rumore.
    """
    if not ok:
        return _NO_PREVIEW

    if name == PREVIEW_TOOL:
        try:
            payload = json.loads(result)
        except json.JSONDecodeError:
            return _NO_PREVIEW
        if not isinstance(payload, dict) or "preview" not in payload:
            return _NO_PREVIEW
        return payload["preview"]          # None = chiudi (action='stop')

    if auto and name in {"write_file", "edit_file"}:
        percorso = str(args.get("filepath") or "")
        if percorso and preview_kind(percorso) == "render":
            return {
                "kind": "render",
                "path": percorso,
                "title": percorso.rsplit("/", 1)[-1],
                "auto": True,
            }

    return _NO_PREVIEW


def ultima_risposta(ui_messages: Sequence[dict[str, Any]]) -> str:
    """Il testo dell'ultima risposta dell'assistente, dopo l'ultimo messaggio
    dell'utente. Serve a sapere se il turno ha detto qualcosa o no.

    Si guarda solo da li' in poi: la risposta del turno **precedente** e' in
    cronologia e non conta -- e' proprio l'errore che farebbe passare per
    "gia' risposto" un turno rimasto muto.
    """
    fuori = []
    for msg in reversed(ui_messages):
        if msg.get("role") == "user" and not msg.get("hidden"):
            break
        if msg.get("role") == "assistant":
            fuori.append(strip_think(str(msg.get("content") or "")).strip())
    return next((t for t in fuori if t), "")


# Tetto al riepilogo forzato: e' un referto su lavoro gia' fatto, non un
# ragionamento nuovo. Stessa taglia del riassunto di compattazione.
MAX_TOKEN_RIEPILOGO = 700


def riepilogo_finale(
    ui_messages: Sequence[dict[str, Any]],
    *,
    backend: Any,
    params: Any,
    budgets: Any,
    strip_thinking: bool,
    should_stop: Callable[[], bool] | None = None,
    prompt: str = PROMPT_RIEPILOGO_FINALE,
) -> str:
    """Chiede al modello cosa e' successo, quando i passi sono gia' finiti.

    Una chiamata sola, senza tool e senza pensiero: qui non c'e' niente da
    decidere, c'e' da raccontare. Un riepilogo mancato non deve peggiorare le
    cose -- si torna stringa vuota e il turno si chiude come prima.
    """
    api = build_api_messages(
        ui_messages,
        system_prompt=prompt,
        env_header=None,
        strip_thinking=strip_thinking,
        compact_old_tools=True,
        budgets=budgets,
    )
    if len(api) < 2:
        return ""
    # Il tetto passa da ``tetto_per_la_finestra`` come i passi normali.
    #
    # Questa chiamata arriva a passi esauriti, cioe' nel momento in cui la
    # cronologia e' al suo massimo: chiedere ``max_tokens`` pieni sulla finestra
    # piu' piena del turno e' esattamente il caso per cui quella funzione
    # esiste. Senza, il server tagliava il riepilogo dove capitava -- e un
    # riepilogo tagliato a meta' frase e' peggio di nessun riepilogo, perche'
    # sembra completo.
    tetto, _spazio = tetto_per_la_finestra(
        api,
        int(getattr(params, "num_ctx", 0) or 0),
        min(int(getattr(params, "max_tokens", 2048) or 2048), MAX_TOKEN_RIEPILOGO),
    )
    if tetto < TETTO_INUTILE:
        # Non c'e' spazio nemmeno per un riepilogo: meglio niente che una
        # frase mozzata.
        return ""
    p = replace(params, think=False, temperature=0.2, max_tokens=tetto)
    testo = service_text(backend, api, p, should_stop=should_stop)
    # Senza schema dei tool ma con una cronologia piena di chiamate, Qwen4 a
    # volte continua il lavoro scrivendo le chiamate nel testo
    # (``<tool_call><function=manage_plan>...``): il 07/12/2026 l'utente ha
    # ricevuto come "riepilogo" due chiamate XML e uno script di 40 righe. Non
    # vengono eseguite e non sono un referto: si tolgono, e se non resta
    # niente vale come riepilogo mancato.
    pulito, _scartato = strip_tool_wrappers(testo)
    return pulito


def _nome_livello(think: Any) -> str:
    """Il livello di pensiero in forma leggibile, qualunque cosa sia.

    ``think`` e' una stringa sui modelli che accettano i livelli e un booleano
    su tutti gli altri: una traccia che scrivesse ``true`` in un campo e
    ``high`` nell'altro sarebbe illeggibile fra un mese.
    """
    if isinstance(think, str):
        return think.strip().lower() or "?"
    if think is True:
        return "on"
    if think is False:
        return "off"
    return "?"


def _livello_inviato(backend: Any, params: Any) -> str:
    """Il livello che il template ha ricevuto davvero, in forma leggibile.

    Diverso da "usato" quando il backend l'ha tradotto sull'elenco del
    template (``high`` -> ``xhigh`` su Qwen3.8). "default" vuol dire che il
    payload non portava nessun livello e ha deciso il template. Un backend
    senza traduzione manda quello che riceve.
    """
    leggi = getattr(backend, "livello_inviato", None)
    if not callable(leggi):
        return _nome_livello(getattr(params, "think", None))
    try:
        valore = leggi(params)
    except Exception:  # diagnostica: non deve fermare il turno
        logger.exception("livello_inviato fallito")
        return "?"
    return "default" if valore is None else _nome_livello(valore)


def registra_errore(ui_messages: list[dict[str, Any]], messaggio: str) -> None:
    """Scrive nella cronologia l'errore che ha chiuso il turno.

    Senza, l'errore viveva solo nello stream: a fine turno la pagina rilegge
    la conversazione dal disco (evento ``turn`` del bus) e il riquadro rosso
    spariva un istante dopo essere comparso -- con dentro l'unica riga utile,
    l'eccezione del chat template. Il record ``error`` non raggiunge mai il
    modello: ``build_api_messages`` conosce solo user/summary/assistant/tool.
    """
    testo = str(messaggio or "").strip()
    if testo:
        ui_messages.append({"role": "error", "content": testo, "ts": time.time()})


def params_for_step(params: Any, plan: Any, step: int, tipo: str | None = None) -> Any:
    """I parametri di generazione di questo passo, col pensiero modulato.

    Ritorna l'oggetto originale quando non c'e' niente da cambiare: cosi' i
    backend e i test che confrontano l'identita' dei parametri continuano a
    vedere esattamente quello che hanno passato.
    """
    configurato = getattr(params, "think", None)
    livello = think_for_step(configurato, plan, step, tipo)
    if livello == configurato:
        return params
    try:
        return replace(params, think=livello)
    except TypeError:      # non e' una dataclass: si lascia stare
        return params


# Scelta esplicita: uno strumento nuovo non va eseguito sulla base di un
# incarico superato finché non se ne conoscono gli effetti.
LETTURE_LOCALI = frozenset({"read_file", "read_files", "list_files", "search_files", "simboli"})


def last_user_request(ui_messages: Sequence[dict[str, Any]]) -> str:
    for msg in reversed(ui_messages):
        if msg.get("role") == "user" and not msg.get("hidden"):
            return str(msg.get("content") or "")
    return ""


def answered_question_pending(ui_messages: Sequence[dict[str, Any]]) -> bool:
    """L'utente ha risposto a un ask_user_question dopo l'ultimo suo messaggio?

    Serve al vincolo di sola lettura: la sua uscita di sicurezza e' chiedere, e
    quell'uscita deve poter cambiare la risposta. Se il modello chiede "vuoi che
    la implementi?" e l'utente dice di si', il divieto non ha piu' ragione di
    esistere -- ma il messaggio visibile dell'utente e' ancora quello analitico
    di prima, quindi senza questo controllo il vincolo resterebbe in piedi.
    """
    for msg in reversed(ui_messages):
        if msg.get("role") == "user" and not msg.get("hidden"):
            return False
        if msg.get("role") == "tool" and msg.get("answered"):
            return True
    return False


# ---------------------------------------------------------------------------
# Loop agentico
# ---------------------------------------------------------------------------


def run_turn(
    *,
    backend: Any,
    params: Any,
    tools_schema: list[dict[str, Any]],
    tool_ctx: ToolContext,
    ui_messages: list[dict[str, Any]],
    system_prompt: str,
    env_header: str | None,
    max_steps: int = 12,
    strip_thinking: bool = True,
    compact_old_tools: bool = True,
    budgets: Any | None = None,
    enable_nudge: bool = True,
    require_summary: bool = True,
    require_plan: bool = True,
    think_watchdog: bool = True,
    auto_preview: bool = True,
    compact_history: bool = True,
    soglia: float = SOGLIA_DEFAULT,
    compact_max_tokens: int = TETTO_TOKEN_DEFAULT,
    libreria_attiva: bool = True,
    estratto_pensiero: bool = True,
    # Blocco di coda calcolato dal chiamante a ogni passo, ricevendo quanti
    # passi restano. Lo usa la delega per dire all'esploratore quanto tempo ha:
    # e' ``agent`` a conoscere ``delega``, non il contrario, quindi il testo
    # arriva da fuori come ``run_turn`` e ``build_messages``.
    blocco_coda: Callable[[int], str] | None = None,
    spec_delega: bool = True,
    plan_gate: bool = True,
    skills_block: str = "",
    abilita_delega: bool = True,
    should_stop: Callable[[], bool] | None = None,
    images: list[str] | None = None,
    allow_text_tool_calls: bool = False,
    initialize_workspace: bool = True,
    # Il monitor di avanzamento (``core/ciclo/avanzamento.py``): misura se i
    # passi producono qualcosa di verificabile e, se no, riorienta e poi chiude.
    monitor_avanzamento: bool = True,
    # L'istantanea con cui si e' chiuso il turno precedente (``TurnFinished.
    # checkpoint``, salvata dal server nella sessione). Serve alla ripresa dopo
    # un turno rimasto a meta': vedi ``core/ciclo/ripresa.py``.
    checkpoint_precedente: dict[str, Any] | None = None,
    # Compattazione selettiva (``core/selezione.py``), tentata prima del
    # riassunto: "spenta" | "regole" | "valutatore". Con "valutatore" serve
    # ``valutatore_selezione`` (client /v1/systemone: Laya locale o Jev).
    selezione: str = "spenta",
    valutatore_selezione: Any = None,
    # La memoria del progetto scritta dall'harness a fine turno (vedi
    # ``core/memoria_progetto.py``). Agisce solo se ``tool_ctx.progetto_dir``
    # c'e', cioe' se la chat sta in un progetto.
    memoria_progetto: bool = True,
    # Quanto l'harness guida il modello: "guidato" (di serie) o "capace".
    # Vedi ``core/ciclo/profilo.py`` per cosa cambia e le misure che lo motivano.
    profilo: str = profilo_mod.GUIDATO,
    # Il revisore dei casi limite (``core/revisore.py``): l'interruttore. Gira
    # solo se anche il profilo lo prevede (oggi: "capace").
    revisore: bool = False,
    inserisci_correzioni: Callable[[], None] | None = None,
    correzioni_in_attesa: Callable[[], bool] | None = None,
    # Prefisso stabile per i server che non riavvolgono la cache: vedi la voce
    # omonima in ``core/config.py``.
    livello_pensiero_fisso: bool = False,
    # Ai controlli di chiusura, i test nuovi girano sul codice com'era
    # all'inizio del turno: quelli che passano lo stesso non provano le
    # correzioni. Vedi ``core/ciclo/test_partenza.py``.
    test_sul_codice_di_partenza: bool = False,
    # Le regole della richiesta senza un test, e i valori attesi chiesti al
    # programma preso a modello (``core/ciclo/regole.py``). Solo nel "capace".
    controllo_regole: bool = False,
    # Il confronto con quel programma lo scrive e lo gioca l'harness
    # (``core/ciclo/confronto.py``). Solo nel "capace".
    confronto_automatico: bool = False,
) -> Iterator[AgentEvent]:
    """Esegue un turno completo. Muta ``ui_messages`` in-place via append.

    ``ui_messages`` e' l'unico stato: i messaggi che vi finiscono sono
    esattamente quelli che la UI ridisegna e che vengono salvati su disco.

    ``should_stop`` viene interrogato nei tre punti in cui l'interruzione e'
    sicura: prima di chiamare il modello, mentre arrivano i token, e prima di
    eseguire ogni tool. Non si taglia mai *dentro* un tool gia' partito: un
    write_file interrotto a meta' lascerebbe un file monco sul disco.

    Il ciclo e' una macchina a stati con le fasi che il 22/09 erano solo
    implicite -- **prepara** (contesto, compattazione, finestra), **genera**
    (stream, watchdog, continuazione), **valuta** (le reti di sicurezza in
    ``core/ciclo/reti.py``), **esegui** (i tool), **dopo i tool** (note,
    monitor di avanzamento) -- e lo stato del turno sta in un oggetto solo
    (``core/ciclo/stato.StatoTurno``). Vedi il referto del 25/09/2026.
    """
    turno = _Turno(
        backend=backend, params=params, tools_schema=tools_schema, tool_ctx=tool_ctx,
        ui_messages=ui_messages, system_prompt=system_prompt, env_header=env_header,
        max_steps=max_steps, strip_thinking=strip_thinking, compact_old_tools=compact_old_tools,
        budgets=budgets, enable_nudge=enable_nudge, require_summary=require_summary,
        require_plan=require_plan, think_watchdog=think_watchdog, auto_preview=auto_preview,
        compact_history=compact_history, soglia=soglia, compact_max_tokens=compact_max_tokens,
        libreria_attiva=libreria_attiva, estratto_pensiero=estratto_pensiero,
        blocco_coda=blocco_coda, spec_delega=spec_delega, plan_gate=plan_gate,
        skills_block=skills_block, abilita_delega=abilita_delega, should_stop=should_stop,
        images=images, allow_text_tool_calls=allow_text_tool_calls,
        initialize_workspace=initialize_workspace, monitor_avanzamento=monitor_avanzamento,
        checkpoint_precedente=checkpoint_precedente, selezione=selezione,
        valutatore_selezione=valutatore_selezione, memoria_progetto=memoria_progetto,
        profilo=profilo_mod.risolvi(profilo), revisore=revisore,
        inserisci_correzioni=inserisci_correzioni, correzioni_in_attesa=correzioni_in_attesa,
        livello_pensiero_fisso=livello_pensiero_fisso,
        test_sul_codice_di_partenza=test_sul_codice_di_partenza,
        controllo_regole=controllo_regole,
        confronto_automatico=confronto_automatico,
    )
    yield from turno.esegui()


# Le transizioni fra le fasi di un passo. ``AVANTI`` va alla fase successiva
# dello stesso passo; ``PROSSIMO`` chiude il passo e ne comincia un altro;
# ``FINE`` chiude il turno (il ``TurnFinished`` e' gia' stato emesso).
AVANTI = "avanti"
PROSSIMO = "prossimo"
FINE = "fine"


@dataclass
class _Preparazione:
    """Cio' che la fase PREPARA consegna a GENERA."""

    api_messages: list[dict[str, Any]]
    params_passo: Any
    tetto_passo: int
    spazio_finestra: int
    stima_passo: int
    watchdog_chars: int
    soglia_interrompi: int
    puo_continuare: bool
    regia_passo: Any
    reasoning_phase: str


@dataclass
class _Generazione:
    """Cio' che la fase GENERA consegna a VALUTA."""

    parser: Any
    tool_calls: list[dict[str, Any]]
    stream_error: str | None = None
    # Il verdetto del transport sull'errore (``StreamEvent.retryable``).
    errore_riprovabile: bool | None = None
    interrupted: bool = False
    watchdog_hit: bool = False
    done_reason: str = ""
    usage_passo: dict[str, Any] = field(default_factory=dict)
    chiusura_passo: str | None = None
    continuazione_rifiutata: bool = False
    osservatore: Any = None
    params_passo: Any = None
    # Riempiti da VALUTA: la risposta ripulita e se le chiamate vengono dal testo.
    answer: str = ""
    reasoning: str = ""
    recovered: bool = False
    # Il modello ha emesso piu' di ``MAX_TOOL_CALLS_PER_STEP`` chiamate: si
    # eseguono le prime, e il passo lo dice con una nota.
    chiamate_scartate: bool = False


class _Turno:
    """Un'esecuzione di ``run_turn``: dipendenze, stato e fasi.

    Una classe e non un generatore unico per una ragione sola: ogni fase e'
    una funzione con un nome, e le cose che le fasi si passano sono campi di un
    oggetto invece di variabili che attraversano mille righe. Le decisioni --
    quale rete si applica, se il turno sta avanzando -- stanno fuori, in
    ``core/ciclo/``, come funzioni pure.
    """

    def __init__(self, **kw: Any) -> None:
        self.__dict__.update(kw)
        self.livello_pensiero_fisso = bool(kw.get("livello_pensiero_fisso"))
        self.test_sul_codice_di_partenza = bool(kw.get("test_sul_codice_di_partenza"))
        self.partenza: test_partenza_mod.Partenza | None = None
        self.riferimento: regole_mod.Riferimento | None = None
        self.confronto_automatico = (
            bool(kw.get("confronto_automatico")) and self.profilo.confronto_automatico)
        self.confronto: confronto_mod.Confronto | None = None
        self.confronto_visto = ""      # l'impronta del codice gia' confrontato
        # Il profilo spegne alcune reti: qui si combinano con gli interruttori
        # delle impostazioni, cosi' il resto del ciclo legge un flag solo.
        self.profilo = profilo_mod.risolvi(kw.get("profilo"))
        self.think_watchdog = bool(self.think_watchdog and self.profilo.watchdog_pensiero)
        self.revisore = bool(kw.get("revisore")) and self.profilo.revisore
        self.controllo_regole = bool(kw.get("controllo_regole")) and self.profilo.controllo_regole
        self.reti_senza_tool = tuple(
            r for r in reti_mod.RETI_SENZA_TOOL if r.__name__ not in self.profilo.reti_spente
        )
        backend = track_backend(kw["backend"])
        self.backend = backend
        self.telemetry_offset = backend.collector.offset()
        self.turn_started = time.perf_counter()
        self.deferred_tools = 0
        self.read_seconds = 0.0
        self.read_calls = 0
        # Lo stesso istante sull'orologio di parete: viaggia nelle metriche del
        # cruscotto per chi si riattacca a turno in corso.
        self.turn_started_epoch = time.time()
        self.allowed_tools = {schema["function"]["name"] for schema in self.tools_schema}
        self.schema_tokens = (
            estimate_tokens(json.dumps(self.tools_schema, ensure_ascii=False))
            if self.tools_schema else 0
        )
        # Tetto COMPLESSIVO ai passi che le reti di sicurezza possono consumare.
        #
        # Ogni sollecito ha gia' il suo contatore, e ognuno preso da solo e'
        # tarato bene. Ma i tetti si sommano, e nel caso peggiore -- un modello
        # debole su un compito difficile, cioe' esattamente quello per cui i
        # solleciti esistono -- al lavoro restava un passo. Qui i solleciti si
        # contendono un budget unico; quando finisce, il turno smette di
        # correggersi e usa i passi che restano per lavorare.
        self.st = StatoTurno(
            max_passi=self.max_steps,
            max_passi_di_servizio=max(2, self.max_steps // 3),
        )
        self.total_usage: dict[str, Any] = {}
        self.controprove = Controprove()
        self.stopped = self.should_stop or (lambda: False)
        tool_ctx = self.tool_ctx
        ui_messages = self.ui_messages

        # I budget di troncamento seguono la finestra reale del modello, non le
        # costanti tarate su 16k. Vanno messi nel ToolContext *prima* del primo
        # passo: sono i tool a doverli rispettare, e li leggono da li'.
        # La correzione della stima dei token riparte da quella dell'ultimo
        # passo misurato, non da 1: il primo passo di ogni turno sottostimava
        # il prompt del 15-20% e chiedeva la risposta massima intera, che il
        # server rifiutava (Basalt, 16/12/2026: 65.894 + 65.536 > 131.072).
        ripreso = fattore_dalla_cronologia(ui_messages)
        if ripreso is not None:
            self.st.fattore_stima = ripreso
        # La soglia di compattazione si abbassa, se serve, perche' scatti
        # prima che prompt e risposta massima sfondino la finestra del server
        # (``core/limiti.py``). ``params.num_ctx`` e' gia' quello del server.
        self.compact_max_tokens = tetto_compattazione_effettivo(
            int(getattr(self.params, "num_ctx", 0) or 0),
            int(getattr(self.params, "max_tokens", 0) or 0),
            int(self.compact_max_tokens or 0),
            float(self.soglia),
        )
        if self.budgets is None:
            self.budgets = budgets_for(
                int(getattr(self.params, "num_ctx", 0) or 0), self.compact_max_tokens
            )
        tool_ctx.budgets = self.budgets
        self._monta_servizi()

        # Il cancello si apre una volta per turno: dopo che l'utente ha visto
        # il piano, ogni action='set' successiva e' una revisione fatta
        # lavorando.
        self.st.gate_mostrato = any(m.get("kind") == GATE_PIANO for m in ui_messages)

        # --- libreria dei concetti ------------------------------------------
        self.schedario = (
            tool_ctx.base
            if (self.libreria_attiva and getattr(tool_ctx, "base", None)) else None
        )
        self.blocco_libreria = self._blocco_libreria()

        # La richiesta ha piu' obiettivi: allora il piano non e' un suggerimento.
        self.st.multi_step = looks_multi_step(last_user_request(ui_messages))
        self.max_tokens_turno = int(getattr(self.params, "max_tokens", 0) or 0)
        # Una richiesta di sola lettura vale per il turno intero. Se pero'
        # l'utente ha appena risposto a un ask_user_question, ha parlato lui
        # dopo: il vincolo decade, altrimenti l'unica uscita di sicurezza
        # sarebbe murata.
        tool_ctx.readonly_request = looks_like_readonly_request(
            last_user_request(ui_messages)
        ) and not answered_question_pending(ui_messages)
        tool_ctx.new_symbols.clear()
        if self.initialize_workspace and not answered_question_pending(ui_messages):
            # Il banco di prova riparte vuoto ad ogni turno (non solo davanti a
            # una richiesta di analisi): il prompt dice che `.analisi/` "viene
            # svuotata", e una frase del prompt deve essere vera. Non si svuota
            # quando l'utente ha appena risposto a una domanda: quel turno e'
            # la continuazione del precedente.
            reset_scratch(tool_ctx)
        # La potatura del deposito sta qui e non a ogni scrittura. Il deposito
        # **non** si svuota come il banco di prova: un handle imbucato in un
        # turno deve restare valido per tutta la conversazione.
        if (
            self.initialize_workspace and getattr(tool_ctx, "deposito_attivo", False)
            and getattr(tool_ctx, "base", None)
        ):
            deposito_mod.pota(tool_ctx.base, int(getattr(tool_ctx, "deposito_max_mb", 0)),
                              protetti=deposit_references(ui_messages))
        self.verification = VerificationTracker(
            filtro=profilo_mod.misura_il_progetto if self.profilo.solo_verifiche_vere else None
        )
        tool_ctx.verification = self.verification
        self.specifica: specifica_mod.Specifica | None = None
        if getattr(tool_ctx, "base", None):
            self.verification.base = tool_ctx.base
            if not tool_ctx.readonly_request and tool_ctx.perimetro is None:
                self.specifica = specifica_mod.Specifica(tool_ctx.base)
        # Comandi in background (``core/strumenti/attesa.py``): lo stop del
        # turno interrompe anche l'attesa di un comando, e gli esiti finiti
        # aspettano qui il primo punto pulito della cronologia.
        tool_ctx.ferma_attesa = self.stopped
        tool_ctx.correzioni_in_attesa = self.correzioni_in_attesa
        self.notifiche_comandi: list[tuple[str, str, str]] = []
        self.attese_annunciate: set[str] = set()

        # --- chiamate orfane e ripresa (``core/ciclo/ripresa.py``) ---------
        # Una chiamata senza risultato in cronologia rompe i template severi e
        # lascia il modello senza sapere se l'effetto c'e' stato. Il server le
        # ripara gia' prima di chiamarci (e riscrive la coda); questo e' per chi
        # chiama ``run_turn`` direttamente.
        self.orfani_riparati = ripresa_mod.ripara_orfani(
            ui_messages, str(getattr(tool_ctx, "workspace", "") or "")
        )
        self.ripreso = False
        if ripresa_mod.va_ripreso(self.checkpoint_precedente, last_user_request(ui_messages)):
            self.ripreso = True
            ripresa_mod.ripristina_verifiche(self.verification, self.checkpoint_precedente)
            self._dopo_verifica()
            aperti = [f"{p.id}. {p.text}" for p in (tool_ctx.plan.open_steps if tool_ctx.plan else [])]
            ui_messages.append({
                "role": "user", "hidden": True, "kind": "ripresa",
                "content": render_ripresa(self.checkpoint_precedente, aperti),
                "ts": time.time(),
            })

        # --- traccia del pensiero -------------------------------------------
        # Sta sul messaggio dell'assistente e non in un file di log a parte:
        # e' gia' persistita nella sessione, gia' isolata nei test, e si legge
        # accanto al pensiero che descrive. Al modello non arriva mai.
        self.traccia: dict[str, Any] = {}
        self.stato_traccia = {"da": -1}
        # --- regia del pensiero (``core/regia_pensiero.py``) ------------------
        self.stato_punto = regia.StatoPunto()
        self.chiamate_passo: list[tuple[str, bool]] = []
        self.nomi_tool_schema = [
            str((t.get("function") or {}).get("name") or "")
            for t in (self.tools_schema or [])
            if isinstance(t, dict)
        ]

    # ------------------------------------------------------------------
    # Servizi montati sul ToolContext (delega, ricerca nelle wiki)
    # ------------------------------------------------------------------
    def _monta_servizi(self) -> None:
        tool_ctx = self.tool_ctx
        backend = self.backend
        # La delega si monta qui e non nel ToolContext perche' backend e
        # parametri li conosce il ciclo, non i tool. Il figlio non riceve il
        # tool di delega: un esploratore che delega e' una ricorsione che
        # nessuno ha chiesto.
        if self.abilita_delega and (
            tool_ctx.on_delega is None or getattr(tool_ctx.on_delega, "_harness_owned", False)
        ):
            def _delega(compito: str) -> dict[str, Any]:
                return delega_mod.esegui(
                    compito,
                    backend=backend.scope("delegate"),
                    params=self.params,
                    tools_schema=self.tools_schema,
                    tool_ctx=tool_ctx,
                    env_header=self.env_header,
                    run_turn=run_turn,
                    registra_esiti=self.spec_delega,
                    build_messages=build_api_messages,
                    should_stop=self.should_stop,
                )

            _delega._harness_owned = True
            tool_ctx.on_delega = _delega

        # Il lavoratore (``core/lavoratore.py``): come la delega, ma scrive.
        # Ha lo stesso profilo del padre e non genera altri lavoratori.
        if self.abilita_delega and (
            tool_ctx.on_lavoratore is None
            or getattr(tool_ctx.on_lavoratore, "_harness_owned", False)
        ):
            def _lavoratore(compito: str, perimetro: tuple[str, ...],
                            fatto_quando: str) -> dict[str, Any]:
                return lavoratore_mod.esegui(
                    compito, perimetro, fatto_quando,
                    backend=backend.scope("lavoratore"),
                    params=self.params,
                    tools_schema=self.tools_schema,
                    tool_ctx=tool_ctx,
                    env_header=self.env_header,
                    run_turn=run_turn,
                    profilo=self.profilo.nome,
                    should_stop=self.should_stop,
                )

            _lavoratore._harness_owned = True
            tool_ctx.on_lavoratore = _lavoratore

        # wiki_search si monta come la delega. Il cercatore non riceve ne'
        # delega ne' wiki_search, quindi non c'e' ricorsione possibile.
        if tool_ctx.on_wiki_search is None or getattr(
            tool_ctx.on_wiki_search, "_harness_owned", False
        ):
            def _wiki_search(progetto: str, query: str) -> dict[str, Any]:
                return wiki_search_mod.cerca_nella_wiki(
                    progetto,
                    query,
                    backend=backend.scope("wiki_search"),
                    params=self.params,
                    tools_schema=self.tools_schema,
                    tool_ctx=tool_ctx,
                    env_header=self.env_header,
                    run_turn=run_turn,
                    registri=getattr(tool_ctx, "registri_progetti", None),
                    should_stop=self.should_stop,
                )

            _wiki_search._harness_owned = True
            tool_ctx.on_wiki_search = _wiki_search

    # ------------------------------------------------------------------
    # Blocchi di coda
    # ------------------------------------------------------------------
    def _blocco_libreria(self) -> str:
        if self.schedario is None:
            return ""
        elenco = libreria.voci(self.schedario)
        if not elenco:
            return ""
        indice = libreria.render_block(elenco)
        aperto = self.tool_ctx.plan.current if self.tool_ctx.plan else None
        contesto = (aperto.text if aperto else "") or last_user_request(self.ui_messages)
        ripescato = libreria.precarico(self.schedario, elenco, contesto)
        return "\n\n".join(p for p in (ripescato, indice) if p)

    def _esempio_delega(self) -> str:
        """L'ultima delega che in questo workspace ha funzionato al primo colpo."""
        if not self.spec_delega or not getattr(self.tool_ctx, "base", None):
            return ""
        domanda = spec_delega_mod.esempio_riuscito(self.tool_ctx.base)
        return DELEGA_ESEMPIO.format(domanda=domanda) if domanda else ""

    def _blocco_stato_wiki(self) -> str:
        """Indice e coda del log della wiki, per i progetti in modalita' wiki.

        Il **workspace**, non ``progetto_dir``: la modalita' wiki si accende
        anche sulle cartelle nate prima di ``.vault.json``, riconosciute dalla
        struttura.
        """
        cartella = getattr(self.tool_ctx, "workspace", "") or ""
        if not cartella or not progetto_mod.is_modalita_wiki(cartella):
            return ""
        return progetto_mod.blocco_stato(cartella)

    def _config_progetto(self) -> progetto_mod.ProgettoConfig | None:
        tool_ctx = self.tool_ctx
        if not tool_ctx.progetto_dir:
            return None
        return progetto_mod.ProgettoConfig(
            nome=getattr(tool_ctx, "progetto_nome", "") or PurePath(tool_ctx.progetto_dir).name,
            memoria=tuple(tool_ctx.progetto_memoria),
        )

    def _blocco_memoria_progetto(self) -> str:
        config = self._config_progetto()
        if config is None or not config.memoria:
            return ""
        return progetto_mod.blocco_memoria(config, automatica=bool(self.memoria_progetto))

    def _costruisci(self, step: int, blocco_piano: str,
                    messaggi: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        tool_ctx = self.tool_ctx
        return build_api_messages(
            self.ui_messages if messaggi is None else messaggi,
            system_prompt=self.system_prompt,
            env_header=self.env_header,
            strip_thinking=self.strip_thinking,
            compact_old_tools=self.compact_old_tools,
            images=self.images,
            budgets=self.budgets,
            # ``max_steps - step`` e non ``- step + 1``: e' quanti passi
            # restano *dopo* questo, cioe' quelli su cui puo' contare.
            plan_block=blocco_piano,
            delega_block=self.blocco_coda(self.max_steps - step) if self.blocco_coda else "",
            preview_block=render_preview_note(tool_ctx.preview),
            notes_block=render_notes(tool_ctx.notes),
            skills_block=self.skills_block,
            libreria_block=self.blocco_libreria,
            wiki_state_block=self._blocco_stato_wiki(),
            progetto_block=self._blocco_memoria_progetto(),
            verifiche_block=render_verifiche_aperte(self.verification.pendenti),
            avanzamento_block=(
                render_promemoria_batch(self.st.letture_singole_di_fila)
                if self.st.letture_singole_di_fila >= PASSI_PER_IL_PROMEMORIA_BATCH else ""
            ),
        )

    # ------------------------------------------------------------------
    # Telemetria, chiusura, conteggi
    # ------------------------------------------------------------------
    def conta(self, nome: str) -> None:
        """Un sollecito in piu'. Lo stesso dizionario arriva in TurnFinished."""
        self.st.conta(nome)
        self.total_usage["nudges"] = self.st.solleciti

    def marca_pensiero(self) -> None:
        """Attacca la traccia al messaggio dell'assistente che l'ha prodotta.

        Si cerca all'indietro e solo fra i messaggi nati **dopo** la fine dello
        stream: un passo che non ha prodotto nessun messaggio (errore, stop)
        non deve marcare quello del passo precedente con numeri non suoi.
        """
        if not self.traccia:
            return
        ui_messages = self.ui_messages
        for i in range(len(ui_messages) - 1, self.stato_traccia["da"] - 1, -1):
            if ui_messages[i].get("role") == "assistant":
                ui_messages[i].setdefault("think", dict(self.traccia))
                break
        self.traccia.clear()

    def _dopo_verifica(self) -> None:
        """Allinea al registro la guardia sui test e la loro fotografia."""
        rosso = self.verification.unresolved
        self.tool_ctx.red_command = rosso[0] if rosso else None
        if self.specifica is not None:
            self.verification.indeboliti = self.specifica.controlla(
                bool(rosso), self.tool_ctx.authored_tests)

    def _rinfresca_verifiche(self) -> None:
        """Prima di decidere se si chiude: i verdi valgono per il disco di adesso?"""
        self.verification.rinfresca()
        self._dopo_verifica()

    def _qualita(self) -> dict[str, Any]:
        qualita = self.verification.riepilogo()
        # Codice scritto e nessun verde: l'interfaccia lo deve dire, perche'
        # "nessun rosso" si legge come "tutto a posto".
        qualita["codice_cambiato"] = bool(
            revisore_mod.file_di_codice(sorted(self.st.avanzamento.file_scritti())))
        if self.st.revisione_esito:
            qualita["revisione"] = self.st.revisione_esito
        return qualita

    def fine(self, reason: str, passi: int) -> TurnFinished:
        """Chiude il turno. Passa da qui per non perdere la traccia dell'ultimo
        passo, che e' proprio quello dei turni che finiscono male."""
        self.marca_pensiero()
        self._rinfresca_verifiche()
        backend = self.backend
        telemetry = backend.collector.snapshot(since=self.telemetry_offset)
        telemetry["turn_wall_ms"] = round((time.perf_counter() - self.turn_started) * 1000, 3)
        # Tempo di dispatch del padre. read_files conta una volta, incluse cache ed errori.
        elapsed = telemetry["turn_wall_ms"]
        read_ms = round(self.read_seconds * 1000, 3)
        telemetry["tools_deferred_by_steering"] = self.deferred_tools
        telemetry["controprove"] = self.controprove.events
        telemetry["file_reads"] = {
            "calls": self.read_calls, "wall_ms": read_ms,
            "percent": round(100 * read_ms / elapsed, 3) if elapsed else 0.0,
        }
        av = self.st.avanzamento
        telemetry["monitor_letture"] = {
            "passi_visibili": av.passi_visibili,
            "passi_fuori_vista": av.passi_fuori_vista,
            "recuperi": av.recuperi,
            "senza_progresso_finali": av.senza_progresso,
        }
        totals = telemetry["totals"]
        usage = dict(self.total_usage)
        for key in ("prompt_eval_ms", "eval_ms", "draft_n", "draft_accepted",
                    "cached_tokens", "prompt_processed_tokens"):
            if totals.get(key) is not None:
                usage[key] = totals[key]
        for source, target in (("usage_input_tokens", "prompt_tokens"),
                               ("usage_output_tokens", "completion_tokens"),
                               ("usage_total_tokens", "total_tokens")):
            if totals.get(source) is not None:
                usage[target] = totals[source]
        usage["model_wall_ms"] = totals["wall_time_ms"]
        usage["total_ms"] = elapsed
        usage["file_reads"] = telemetry["file_reads"]
        return TurnFinished(
            reason=reason, steps=passi, usage=usage, telemetry=telemetry,
            qualita=self._qualita(),
            checkpoint=self.st.istantanea(motivo=reason, passi=passi, verifiche=self.verification),
        )

    def halt(self, step: int, reasoning: str = "", answer: str = "") -> Iterator[AgentEvent]:
        """Chiude il turno salvando quel che il modello aveva gia' prodotto."""
        text = _wrap(reasoning.strip(), answer.strip())
        if text.strip():
            self.ui_messages.append(
                {"role": "assistant", "content": text, "stopped": True, "ts": time.time()}
            )
            yield AssistantTurn(
                content=answer.strip(), reasoning=reasoning.strip(), has_tool_calls=False
            )
        yield self.fine("stopped", step)

    # ------------------------------------------------------------------
    # Il ciclo
    # ------------------------------------------------------------------
    def esegui(self) -> Iterator[AgentEvent]:
        """Il turno, piu' la memoria del progetto prima della chiusura.

        La memoria si scrive fra l'ultimo passo e ``TurnFinished``, non dopo:
        cosi' la sua chiamata al modello entra nella telemetria del turno (e
        nel cruscotto), e chi guarda vede il turno finire quando e' finito
        davvero. ``fine()`` si rifa' per la stessa ragione.
        """
        tool_ctx = self.tool_ctx
        if (
            self.test_sul_codice_di_partenza
            and tool_ctx.sandbox == "docker"
            and not tool_ctx.readonly_request
            and tool_ctx.perimetro is None
        ):
            partenza = test_partenza_mod.Partenza()
            if partenza.fotografa(tool_ctx.base):
                self.partenza = partenza
        try:
            yield from self._cerca_riferimento()
            for evento in self._ciclo():
                if isinstance(evento, TurnFinished):
                    # Un comando in background appartiene al turno: chi lo
                    # aspettava non c'e' piu'.
                    attesa_mod.annulla_tutti(self.tool_ctx)
                if isinstance(evento, TurnFinished) and self._memoria_dovuta(evento):
                    yield from self._scrivi_memoria()
                    yield self.fine(evento.reason, evento.steps)
                    continue
                yield evento
        finally:
            attesa_mod.annulla_tutti(self.tool_ctx)
            if self.partenza is not None:
                self.partenza.chiudi()

    # ------------------------------------------------------------------
    # REGOLE DELLA RICHIESTA (``core/ciclo/regole.py``)
    # ------------------------------------------------------------------
    def _cerca_riferimento(self) -> Iterator[AgentEvent]:
        """Prima del primo passo: se c'e' un programma modello, si dice subito."""
        ctx = self.tool_ctx
        if (not (self.controllo_regole or self.confronto_automatico) or ctx.sandbox != "docker"
                or ctx.readonly_request or ctx.perimetro is not None):
            return

        def disponibile(comando: str) -> bool:
            try:
                return sandbox_mod.run(
                    comando, ctx.workspace, timeout_s=20, image=ctx.docker_image,
                    network=ctx.sandbox_network, ports=ctx.preview_ports).returncode == 0
            except sandbox_mod.SandboxError:
                return False

        rif = regole_mod.trova_riferimento(
            last_user_request(self.ui_messages), backend=self.backend.scope("regole"),
            params=self.params, disponibile=disponibile, should_stop=self.should_stop)
        if rif is None:
            return
        self.riferimento = rif
        self.conta("riferimento")
        if not self.controllo_regole:
            return
        self.ui_messages.append({
            "role": "user", "hidden": True, "rete": "riferimento",
            "content": regole_mod.NOTA_RIFERIMENTO.format(nome=rif.nome, come=rif.come)})
        yield AvvisoHarness(f"La richiesta prende a modello {rif.nome}, che nella sandbox c'e': "
                            "i valori attesi si chiedono a lui.")

    def _confronta(self) -> str:
        """La nota con le differenze dal programma vero, o vuoto se non c'e' niente da dire."""
        rif, base = self.riferimento, self.tool_ctx.base
        if not self.confronto_automatico or rif is None:
            return ""
        sorgenti = {}
        for f in self._file_di_codice_scritti():
            if f.endswith(".py") and not looks_like_test_file(f) and (base / f).is_file():
                sorgenti[f] = (base / f).read_text(encoding="utf-8", errors="replace")
        impronta = hashlib.sha256(json.dumps(sorgenti, sort_keys=True).encode()).hexdigest()
        if not sorgenti or impronta == self.confronto_visto:
            return ""
        ctx, prima = self.tool_ctx, self.confronto_visto
        self.confronto_visto = impronta

        def scrivi(testo: str) -> None:
            (base / confronto_mod.FILE).parent.mkdir(parents=True, exist_ok=True)
            (base / confronto_mod.FILE).write_text(testo, encoding="utf-8", newline="\n")

        def esegui(argomenti: str) -> tuple[int, str]:
            r = sandbox_mod.run(
                f"python3 {confronto_mod.FILE} {argomenti}", ctx.workspace,
                timeout_s=confronto_mod.MAX_SECONDI + 30, image=ctx.docker_image,
                network=ctx.sandbox_network, ports=ctx.preview_ports)
            return r.returncode, f"{r.stdout}\n{r.stderr}"

        try:
            if self.confronto is None and not prima:
                self.confronto = confronto_mod.prepara(
                    last_user_request(self.ui_messages), rif, sorgenti,
                    backend=self.backend.scope("confronto"), params=self.params,
                    scrivi=scrivi, esegui=esegui, should_stop=self.should_stop)
                if self.confronto is None:
                    self.conta("confronto_inutilizzabile")
            c = self.confronto
            if c is None or c.giri >= confronto_mod.MAX_GIRI or self.stopped():
                return ""
            esito = confronto_mod.gioca(c, scrivi=scrivi, esegui=esegui)
        except (OSError, sandbox_mod.SandboxError):
            logger.exception("Confronto automatico non riuscito")
            return ""
        if not esito or not esito.get("diversi"):
            return ""
        self.conta("confronto_diverso")
        return confronto_mod.nota(c, esito)

    def _sorgenti_del_turno(self) -> list[str]:
        """Prove e test su disco, piu' il codice passato ai tool in questo turno."""
        sorgenti = [t for _, t in self._file_di_prova(anche_scratch=True)]
        for m in reversed(self.ui_messages):
            if m.get("role") == "user" and not m.get("hidden"):
                break
            if m.get("role") == "tool":
                args = m.get("args") or {}
                sorgenti += [str(args[k]) for k in ("command", "code", "content") if args.get(k)]
        return sorgenti

    def _file_di_prova(self, *, anche_scratch: bool = False) -> list[tuple[str, str]]:
        base = self.tool_ctx.base
        toccati = {str(p) for p in getattr(self.tool_ctx, "touched_files", set()) or set()}
        trovati = []
        for cartella, sotto, nomi in os.walk(base):
            sotto[:] = sorted(d for d in sotto if d not in
                              ("node_modules", ".git", ".venv", "venv", "__pycache__"))
            for nome in sorted(nomi):
                p = Path(cartella, nome)
                rel = p.relative_to(base).as_posix()
                scratch = is_scratch_path(rel)
                if not rel.lower().endswith(revisore_mod.ESTENSIONI_CODICE) or not (
                        anche_scratch if scratch else looks_like_test_file(rel)):
                    continue
                try:
                    trovati.append((rel, p.read_text(encoding="utf-8", errors="replace")))
                except OSError:
                    continue
        # Prima i test di questo turno: in un progetto grande il resto si taglia.
        return sorted(trovati, key=lambda t: t[0] not in toccati)

    def _voci_regole(self) -> tuple[list[str], list[str], bool]:
        """Note e titoli per la chiusura, e se la lettura delle regole c'e' stata."""
        st = self.st
        if not self.controllo_regole or st.scattata("regole") or not self._file_di_codice_scritti():
            return [], [], False
        st.segna("regole")
        richiesta, rif = last_user_request(self.ui_messages), self.riferimento
        voci, brevi = [], []
        if rif is not None:
            moduli = [Path(f).stem for f in self._file_di_codice_scritti()
                      if not looks_like_test_file(f)]
            if not regole_mod.confronto_fatto(rif, moduli, self._sorgenti_del_turno()):
                self.conta("confronto_mancante")
                voci.append(regole_mod.NOTA_CONFRONTO_MANCANTE.format(nome=rif.nome, come=rif.come))
                brevi.append(f"manca un confronto con {rif.nome} su ingressi generati")
        test = "\n\n".join(f"# {n}\n{t}" for n, t in self._file_di_prova())
        scoperte = regole_mod.regole_scoperte(
            richiesta, test, documenti=regole_mod.documenti_nominati(richiesta, self.tool_ctx.base),
            backend=self.backend.scope("regole"), params=self.params, should_stop=self.should_stop)
        if scoperte:
            self.conta("regole_scoperte")
            voci.append(regole_mod.nota_regole(scoperte, rif))
            brevi.append(f"{len(scoperte)} regole della richiesta senza un test")
        return voci, brevi, scoperte is not None

    def _ciclo(self) -> Iterator[AgentEvent]:
        for step in range(1, self.max_steps + 1):
            if self.stopped():
                yield from self.halt(step - 1)
                return
            # I tool sanno a che passo siamo: serve alla cache delle riletture.
            self.tool_ctx.step = step
            # La traccia del passo precedente si attacca adesso: il suo
            # messaggio e' stato appeso da uno qualsiasi dei rami che chiudono
            # un passo, e farlo qui e' l'unico punto che li copre tutti.
            self.marca_pensiero()
            yield StepStarted(step=step, total=self.max_steps)
            yield from self._consegna_comandi()

            # Solo qui, a gruppo chiuso, prima di costruire il contesto.
            if step > 1 and self.inserisci_correzioni and not self.stopped():
                self.inserisci_correzioni()
            prep = yield from self._prepara(step)
            if prep is None:
                return
            gen = yield from self._genera(step, prep)
            transizione = yield from self._valuta(step, gen)
            if transizione == FINE:
                return
            if transizione == PROSSIMO:
                continue
            vista = None
            if self.monitor_avanzamento and any(
                c["name"] in ("read_file", "read_files", "run_command") for c in gen.tool_calls
            ):
                # La vista preparata include già compattazione, selezione e
                # taglio d'emergenza. Non contiene i risultati del passo in corso.
                vista = VistaLetture.dal_prompt(prep.api_messages)
                vista.limita_cache(self.tool_ctx.base, self.tool_ctx.read_cache)
            transizione = yield from self._esegui_tool(step, gen)
            if transizione == FINE:
                return
            transizione = yield from self._dopo_tool(step, gen, vista)
            if transizione == FINE:
                return

        yield from self._passi_finiti()

    # ------------------------------------------------------------------
    # PREPARA
    # ------------------------------------------------------------------
    def _prepara(self, step: int) -> Iterator[AgentEvent]:
        st = self.st
        tool_ctx = self.tool_ctx
        params = self.params
        current = tool_ctx.plan.current if tool_ctx.plan else None
        new_phase = (str(current.id), current.text) if current else None
        phase_changed = new_phase != st.phase_key
        st.phase_step = 1 if step == 1 or phase_changed or st.retry_reasoning else st.phase_step + 1
        reasoning_phase = "recovery" if st.retry_reasoning else (
            "decision" if st.phase_step == 1 else "execution"
        )
        st.phase_key = new_phase
        st.retry_reasoning = False
        # Il watchdog ha due interruzioni **per punto del piano**, non per
        # turno (``MAX_WATCHDOG_FIRES``). Per turno, in un turno da cento
        # passi dal terzo taglio in poi nessun passo era piu' protetto; per
        # punto resta la ragione del tetto -- non contendersi il controllo
        # all'infinito sullo **stesso** problema -- e ogni punto nuovo torna
        # sorvegliato. Senza piano la fase non cambia mai: vale per turno.
        if phase_changed and step > 1:
            st.watchdog_fires = 0
        if phase_changed:
            self.blocco_libreria = self._blocco_libreria()

        # I tool del passo appena chiuso contano per il punto a cui
        # appartenevano: si registrano **prima** di passare al punto nuovo.
        ultimo_passo, self.chiamate_passo = self.chiamate_passo, []
        if ultimo_passo:
            self.stato_punto.registra_passo(ultimo_passo)
        self.stato_punto.nuovo_punto(new_phase)
        regia_passo = regia.decidi(
            getattr(current, "tipo", None) if current else None,
            reasoning_phase,
            self.stato_punto,
            ha_piano=current is not None,
            passo_nel_turno=step,
            verifica_rossa=bool(getattr(tool_ctx, "red_command", None)),
            ultimo_passo=ultimo_passo,
        )
        blocco_piano = render_block(tool_ctx.plan, steps_left=self.max_steps - step)
        if regia_passo.sintesi and not self.stato_punto.sintesi_suggerita:
            # Una volta per punto: ripeterlo ad ogni lettura diventerebbe il
            # rumore di fondo che il modello impara a ignorare.
            self.stato_punto.sintesi_suggerita = True
            blocco_piano = "\n\n".join(
                b for b in (
                    blocco_piano,
                    regia.SUGGERIMENTO_SINTESI.format(n=self.stato_punto.letture_di_fila),
                ) if b
            )

        api_messages = self._costruisci(step, blocco_piano)

        # Compattazione a soglia, *fra un passo e l'altro*, misurata sulla
        # **finestra efficace** (vedi ``TETTO_TOKEN_DEFAULT``).
        finestra_compat = finestra_efficace(params.num_ctx, self.compact_max_tokens)
        # La pressione si corregge con ``fattore_stima``, come fa l'ultima
        # spiaggia qui sotto. Misurata grezza, con un fattore di 1,2 e una
        # finestra sotto i ~43k token (dove la finestra efficace coincide con
        # ``num_ctx``) c'era una fascia -- grezzo fra 0,625 e 0,75 -- in cui la
        # compattazione non scattava e lo scarto dei turni vecchi si': la
        # difesa con perdita arrivava prima di quella senza. Riprodotto nella
        # review del 07/12/2026 (16k, pressione grezza 0,736: 13 messaggi -> 10).
        if self.compact_history and step >= st.compattazione_ferma_fino_a and context_pressure(
            api_messages, finestra_compat, reserved_tokens=self.schema_tokens,
        ) * st.fattore_stima > self.soglia:
            prima_tok = estimate_messages_tokens(api_messages)
            selezionata = None
            if self.selezione in ("regole", "valutatore"):
                selezionata, api_messages = yield from self._selezione(
                    step, blocco_piano, api_messages, finestra_compat, prima_tok,
                )
            esito = None if selezionata is not None else compatta_cronologia(
                self.ui_messages,
                backend=self.backend.scope("compaction"),
                params=params,
                budgets=self.budgets,
                strip_thinking=self.strip_thinking,
                finestra=finestra_compat,
                schedario=self.schedario,
                should_stop=self.stopped,
            )
            if esito is None and selezionata is None and not self.stopped():
                st.compattazione_ferma_fino_a = step + PAUSA_COMPATTAZIONE_FALLITA
                self.conta("compattazione_rinviata")
            if esito is not None:
                self.tool_ctx.read_cache.clear()
                self.conta("compattazione")
                st.avanzamento.cronologia_compattata()
                # L'indice si rilegge dal disco solo qui: e' l'unico momento in
                # cui puo' essere cambiato.
                self.blocco_libreria = self._blocco_libreria()
                api_messages = self._costruisci(step, blocco_piano)
                yield HistoryCompacted(
                    messages=esito.messaggi_prima,
                    tokens_before=prima_tok,
                    tokens_after=estimate_messages_tokens(api_messages),
                    summary=esito.riassunto,
                )

        # Ultima spiaggia: se anche dopo il riassunto il contesto sfonda, si
        # buttano i turni piu' vecchi dalla sola vista API. Resta l'ULTIMA
        # spiaggia: la soglia e' la maggiore fra quella dello scarto e quella
        # dell'utente, cosi' non scatta mai prima della compattazione.
        if self.stopped():
            yield from self.halt(step - 1)
            return None
        margine_sfondamento = max(HISTORY_COMPACT_THRESHOLD, float(self.soglia))
        if context_pressure(
            api_messages, params.num_ctx, reserved_tokens=self.schema_tokens,
        ) * st.fattore_stima > margine_sfondamento:
            api_messages = drop_oldest_turns(
                api_messages, params.num_ctx, soglia=margine_sfondamento,
                reserved_tokens=self.schema_tokens, fattore=st.fattore_stima,
                richiesta=last_user_request(self.ui_messages),
            )
        # Quanto pesa, secondo la stima, la richiesta che parte davvero: e' il
        # denominatore della calibrazione, a fine stream.
        stima_passo = estimate_messages_tokens(api_messages) + self.schema_tokens

        # Il budget di servizio e' finito: si dice, invece di smettere in
        # silenzio.
        if not st.servizio_disponibile and not st.servizio_esaurito:
            st.servizio_esaurito = True
            yield AgentError(
                f"Passi di servizio esauriti ({st.max_passi_di_servizio} di "
                f"{self.max_steps}): i solleciti automatici si spengono e i passi "
                f"restanti vanno tutti al lavoro."
            )

        # La soglia si ricalcola ad ogni passo: il primo di un turno ha diritto
        # a piu' pensiero degli altri.
        params_passo = params_for_step(
            params, tool_ctx.plan, st.phase_step, regia_passo.tipo_effettivo
        )
        if self.livello_pensiero_fisso:
            # Il livello configurato per tutto il turno: su glimmer ogni cambio
            # riscrive il prompt di sistema e costa il ricalcolo intero.
            params_passo = params
        # Il tetto si taglia **dopo** la compattazione e il drop dei turni
        # vecchi: prima di quelli il prompt non e' ancora quello che partira'.
        tetto_passo, spazio_finestra = tetto_per_la_finestra(
            api_messages, params.num_ctx, self.max_tokens_turno,
            reserved_tokens=self.schema_tokens, fattore=st.fattore_stima,
        )
        # Due modi di chiudere un pensiero troppo lungo: **continuare** (il
        # pensiero resta, gli si accoda una frase che chiude) o
        # **interrompere** (il pensiero si butta e il passo si rifa'). Vedi
        # ``core/regia_pensiero.py``.
        backend = self.backend
        puo_continuare = bool(
            self.think_watchdog
            and getattr(backend, "supports_think_continuation", False) is True
            and callable(getattr(backend, "modo_continuazione", None))
            and backend.modo_continuazione() is not None
        )
        if self.think_watchdog and tetto_passo > 0:
            storico = watchdog_chars_for_step(tetto_passo, st.phase_step)
            per_tipo = min(
                chars_for_tokens(regia_passo.budget),
                chars_for_tokens(tetto_passo * WATCHDOG_RATIO),
            )
            # La soglia per *buttare* il pensiero non scende mai sotto lo
            # storico, nemmeno quando il backend saprebbe continuare.
            soglia_interrompi = max(storico, per_tipo)
            watchdog_chars = per_tipo if puo_continuare else soglia_interrompi
        else:
            watchdog_chars = 0
            soglia_interrompi = 0
        if tetto_passo != self.max_tokens_turno:
            try:
                params_passo = replace(params_passo, max_tokens=tetto_passo)
            except TypeError:      # non e' una dataclass: si lascia stare
                pass
        # Una volta sola per turno: e' l'unica cosa che l'utente puo' sistemare
        # (alzare -c, abbassare max_tokens, chat nuova).
        if tetto_passo < TETTO_INUTILE and not st.avvisato_finestra:
            st.avvisato_finestra = True
            yield AgentError(
                f"Finestra quasi piena: restano {max(spazio_finestra, 0)} token "
                f"su {params.num_ctx}. Da qui in avanti la generazione verra' "
                "tagliata a meta' -- anche dentro una chiamata a un tool. "
                "Alza la finestra del server, abbassa max_tokens, o comincia "
                "una conversazione nuova."
            )
        # ...e sotto il tetto inutile il turno **finisce**, invece di generare
        # lo stesso: una risposta vuota farebbe scattare i solleciti, che
        # riducono ancora lo spazio. Un giro a vuoto che si stringe da solo.
        if tetto_passo < TETTO_INUTILE:
            yield AgentError(
                f"Turno interrotto al passo {step}: nella finestra non resta "
                f"spazio per generare ({max(spazio_finestra, 0)} token liberi "
                f"su {params.num_ctx}, ne servono almeno {TETTO_INUTILE}). "
                "Il lavoro fatto finora e' salvo: comincia una conversazione "
                "nuova, o alza la finestra del modello."
            )
            yield self.fine("finestra_piena", step)
            return None
        return _Preparazione(
            api_messages=api_messages, params_passo=params_passo, tetto_passo=tetto_passo,
            spazio_finestra=spazio_finestra, stima_passo=stima_passo,
            watchdog_chars=watchdog_chars, soglia_interrompi=soglia_interrompi,
            puo_continuare=puo_continuare, regia_passo=regia_passo,
            reasoning_phase=reasoning_phase,
        )

    # ------------------------------------------------------------------
    # GENERA
    # ------------------------------------------------------------------
    def _genera(self, step: int, prep: _Preparazione) -> Iterator[AgentEvent]:
        st = self.st
        backend = self.backend
        stopped = self.stopped
        parser = ThinkStreamParser()
        gen = _Generazione(parser=parser, tool_calls=[], params_passo=prep.params_passo)
        tool_calls = gen.tool_calls
        # Un rubinetto per passo: cosa e' gia' arrivato alla UI vale per questa
        # generazione e non per la prossima, che riparte da testo vuoto.
        rubinetto = Rubinetto()
        events: Iterator[StreamEvent] | None = None
        osservatore = regia.OsservatorePensiero(
            prep.watchdog_chars,
            tipo=prep.regia_passo.tipo_effettivo,
            nomi_tool=self.nomi_tool_schema,
            # Chiudere su "decisione gia' scritta" ha senso solo se chiudere
            # costa poco: col solo watchdog che butta il pensiero, no.
            rileva_decisione=prep.puo_continuare,
        )
        gen.osservatore = osservatore
        modo_continuazione: bool | None = None
        pensiero_al_taglio = 0
        pensiero_nativo = False
        messaggi_stream = prep.api_messages
        params_stream = prep.params_passo
        tetto_passo = prep.tetto_passo
        # Il cruscotto del passo: velocita', fase, prefill, draft. Vede gli
        # stessi eventi del ciclo e non ne cambia nessuno (``core/cruscotto``).
        tachimetro = Tachimetro(
            step,
            prompt_stimato=prep.stima_passo,
            finestra=int(getattr(prep.params_passo, "num_ctx", 0) or 0),
            un_token_per_chunk=getattr(backend, "un_token_per_chunk", False) is True,
            prompt_intero=getattr(backend, "prompt_tokens_is_total", False) is True,
            turno_inizio=round(self.turn_started_epoch, 3),
        )
        # Il primo frame parte subito: dice "attesa" e quanto e' grosso il
        # prompt, che durante il prefill e' l'unica cosa che si sa.
        yield tachimetro.aggiorna(forza=True)
        prima_richiesta = True
        try:
            stream_options = {"should_stop": stopped} if getattr(
                backend, "supports_cancellation", False
            ) else {}
            while True:
                if not prima_richiesta:
                    tachimetro.nuova_richiesta()
                prima_richiesta = False
                events = backend.stream(messaggi_stream, self.tools_schema, params_stream,
                                        **stream_options)
                taglio: str | None = None
                for ev in events:
                    tachimetro.evento(ev)
                    metriche = tachimetro.aggiorna()
                    if metriche is not None:
                        yield metriche
                    if stopped():
                        # Chiudere il generatore fa cadere la connessione HTTP:
                        # senza, la generazione continuerebbe a occupare la GPU.
                        gen.interrupted = True
                        close = getattr(events, "close", None)
                        if callable(close):
                            close()
                        break
                    if ev.kind == "battito":
                        continue
                    if ev.kind == "reasoning":
                        pensiero_nativo = True
                        if parser.feed_reasoning(ev.text):
                            yield from rubinetto.aggiorna(parser.reasoning, parser.answer)
                    elif ev.kind == "content":
                        r_changed, a_changed = parser.feed(ev.text)
                        if r_changed or a_changed:
                            yield from rubinetto.aggiorna(parser.reasoning, parser.answer)
                    elif ev.kind == "tool_call" and ev.tool_call:
                        if len(tool_calls) >= MAX_TOOL_CALLS_PER_STEP:
                            # Troncatura, non errore. Prima qui c'era un
                            # "Protocol error" che nessuna ripresa riconosceva:
                            # quaranta read_file in un passo (llama-server ha
                            # ``parallel_tool_calls`` acceso) chiudevano il
                            # **turno** intero. Le chiamate oltre il tetto non
                            # entrano mai in cronologia, quindi l'abbinamento
                            # chiamata-esito resta integro; il modello lo
                            # sa dalla nota in coda ai risultati (_dopo_tool).
                            gen.chiamate_scartate = True
                            close = getattr(events, "close", None)
                            if callable(close):
                                close()
                            break
                        tool_calls.append(ev.tool_call)
                    elif ev.kind == "usage" and ev.usage:
                        gen.done_reason = str(ev.usage.get("done_reason") or "")
                        gen.usage_passo = dict(ev.usage)
                        for key, value in ev.usage.items():
                            if isinstance(value, (int, float)):
                                self.total_usage[key] = self.total_usage.get(key, 0) + value
                            else:
                                self.total_usage[key] = value
                    elif ev.kind == "error":
                        gen.stream_error = ev.text
                        gen.errore_riprovabile = getattr(ev, "retryable", None)
                        break

                    if gen.chiusura_passo is not None:
                        # Dentro una continuazione. Se il modello, invece di
                        # agire, ricomincia a pensare da capo, il server non ha
                        # rispettato il pensiero precompilato: si smette subito
                        # e si ricade sul watchdog che interrompe.
                        if (
                            not tool_calls
                            and not parser.answer.strip()
                            and len(parser.reasoning) - pensiero_al_taglio
                            > regia.CONTINUAZIONE_MAX_PENSIERO
                        ):
                            gen.continuazione_rifiutata = True
                            taglio = "rifiutata"
                            close = getattr(events, "close", None)
                            if callable(close):
                                close()
                            break
                        continue

                    # Watchdog sul ragionamento: vale per il canale nativo e
                    # per i tag <think> nel testo. La continuazione invece vale
                    # solo per il canale nativo.
                    if prep.watchdog_chars and not tool_calls:
                        ragione = osservatore.aggiorna(parser.reasoning)
                        if (
                            ragione
                            and prep.puo_continuare
                            and pensiero_nativo
                            and not parser.answer.strip()
                            and tetto_passo - estimate_tokens(parser.reasoning)
                            >= regia.CONTINUAZIONE_MIN_TOKEN
                        ):
                            taglio = ragione
                        elif (
                            len(parser.reasoning) > prep.soglia_interrompi
                            and st.watchdog_fires < MAX_WATCHDOG_FIRES
                            and step < self.max_steps
                        ):
                            taglio = "interrompi"
                        if taglio:
                            close = getattr(events, "close", None)
                            if callable(close):
                                close()
                            break

                if taglio in regia.CHIUSURE and not (gen.interrupted or gen.stream_error):
                    modo_continuazione = backend.modo_continuazione()
                    rimasti = tetto_passo - estimate_tokens(parser.reasoning)
                    params_continua = None
                    if (
                        modo_continuazione is not None
                        and rimasti >= regia.CONTINUAZIONE_MIN_TOKEN
                    ):
                        try:
                            params_continua = replace(
                                prep.params_passo, think=modo_continuazione, max_tokens=rimasti
                            )
                        except TypeError:      # non e' una dataclass
                            params_continua = None
                    if params_continua is not None:
                        # La frase entra nel pensiero che l'utente vede: la
                        # chiusura non e' un segreto, e' scritta dove e' successa.
                        parser.feed_reasoning(regia.chiusura(taglio))
                        yield from rubinetto.aggiorna(parser.reasoning, parser.answer)
                        pensiero_al_taglio = len(parser.reasoning)
                        gen.chiusura_passo = taglio
                        messaggi_stream = [
                            *prep.api_messages,
                            {"role": "assistant", "content": "", "thinking": parser.reasoning},
                        ]
                        params_stream = params_continua
                        continue
                    # Continuare non si puo': resta il vecchio modo, e l'unico
                    # esito onesto e' il sollecito.
                    modo_continuazione = None
                    gen.watchdog_hit = True
                elif taglio in ("interrompi", "rifiutata"):
                    gen.watchdog_hit = True
                break
        except Exception as exc:
            logger.exception("Model stream failed at step %s", step)
            gen.stream_error = f"{type(exc).__name__}: {exc}"
        finally:
            close = getattr(events, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    logger.exception("Failed to close model stream")

        if (
            gen.chiusura_passo is not None and modo_continuazione is not None
            and not gen.interrupted
        ):
            esito_c = getattr(backend, "esito_continuazione", None)
            if callable(esito_c):
                esito_c(
                    modo_continuazione,
                    bool(
                        not gen.continuazione_rifiutata
                        and not gen.stream_error
                        and (tool_calls or parser.answer.strip())
                    ),
                )
        if gen.continuazione_rifiutata:
            self.conta("continuazione_rifiutata")

        parser.finish()
        # Il frame definitivo del passo, anche se il passo e' finito male: e'
        # proprio li' che serve sapere quanto aveva generato e in quanto.
        yield tachimetro.chiudi()

        # La calibrazione vale solo se la richiesta misurata e' quella stimata
        # e se il server dichiara il prompt intero (``prompt_tokens_is_total``).
        if (
            gen.chiusura_passo is None
            and getattr(backend, "prompt_tokens_is_total", False) is True
        ):
            misurato = calibra_stima(gen.usage_passo.get("prompt_tokens"), prep.stima_passo)
            if misurato is not None:
                st.fattore_stima = misurato
        self._traccia(step, prep, gen)
        return gen

    def _traccia(self, step: int, prep: _Preparazione, gen: _Generazione) -> None:
        """La traccia di questo passo sul messaggio dell'assistente (``think``)."""
        params = self.params
        tool_ctx = self.tool_ctx
        parser = gen.parser
        usage_passo = gen.usage_passo
        traccia = self.traccia
        traccia.clear()
        traccia.update(
            {
                "passo": step,
                "fase": prep.reasoning_phase,
                "passo_nel_punto": self.st.phase_step,
                "configurato": _nome_livello(getattr(params, "think", None)),
                "usato": _nome_livello(getattr(prep.params_passo, "think", None)),
                "inviato": _livello_inviato(self.backend, prep.params_passo),
                "punto_aperto": bool(getattr(tool_ctx.plan, "current", None)),
                "punto": (
                    tool_ctx.plan.current.id
                    if getattr(tool_ctx.plan, "current", None)
                    else None
                ),
                "pensato": len(parser.reasoning),
                "risposto": len(parser.answer),
                "chiamate": len(gen.tool_calls),
                "watchdog": bool(gen.watchdog_hit),
                "tipo": prep.regia_passo.tipo,
                "tipo_effettivo": prep.regia_passo.tipo_effettivo,
                "budget": int(prep.regia_passo.budget),
                "motivo_budget": prep.regia_passo.motivo,
                "soglia": int(prep.watchdog_chars),
                "chiusura": gen.chiusura_passo,
                "continuata": bool(gen.chiusura_passo) and not gen.continuazione_rifiutata,
                "ripensamenti": int(gen.osservatore.ripensamenti),
                "oscillazione": bool(gen.osservatore.oscillazione),
                "spazio": int(prep.spazio_finestra),
                "tetto": int(prep.tetto_passo),
                "prompt_stimato": int(prep.stima_passo),
                "prompt_reale": usage_passo.get("prompt_tokens"),
                "cache": usage_passo.get("cached_tokens"),
                "ricalcolati": usage_passo.get("prompt_processed_tokens"),
                "fattore_stima": round(self.st.fattore_stima, 3),
                "senza_progresso": self.st.avanzamento.senza_progresso,
            }
        )
        if traccia["inviato"] not in (traccia["usato"], "?"):
            traccia["traduzione_livello"] = f"{traccia['usato']} -> {traccia['inviato']}"
        self.stato_traccia["da"] = len(self.ui_messages)

    # ------------------------------------------------------------------
    # VALUTA
    # ------------------------------------------------------------------
    def _valuta(self, step: int, gen: _Generazione) -> Iterator[AgentEvent]:
        st = self.st
        parser = gen.parser
        ui_messages = self.ui_messages
        if gen.interrupted or self.stopped():
            yield from self.halt(step, parser.reasoning, parser.answer)
            return FINE

        if gen.stream_error:
            # Una chiamata caduta non e' un turno perso: la cronologia e i file
            # sono intatti, manca solo la risposta a questo passo.
            # Il verdetto del transport, se c'e', vince sul testo. Senza, vale
            # la regola di prima: il testo, e solo per i backend che non
            # riprovano da soli.
            if gen.errore_riprovabile is not None:
                riprovabile = gen.errore_riprovabile
            else:
                riprovabile = errore_riprovabile(gen.stream_error) and not getattr(
                    self.backend, "manages_retries", False
                )
            if (
                step < self.max_steps
                and st.riprese_stream < MAX_RIPRESE_STREAM
                and riprovabile
                and st.servizio_disponibile
            ):
                st.riprese_stream += 1
                self.conta("ripresa_stream")
                st.passi_di_servizio += 1
                yield AgentError(
                    f"Chiamata al modello interrotta ({gen.stream_error}) — riprendo "
                    f"da dove eravamo, tentativo {st.riprese_stream} di "
                    f"{MAX_RIPRESE_STREAM}.",
                    guasto_backend=True,
                )
                # Il caso piu' frequente e' il modello che sta entrando in VRAM.
                # A scatti, non un ``sleep`` intero: uno stop premuto in questo
                # secondo deve arrivare subito, come in ``_wait_retry``.
                fine_pausa = time.monotonic() + PAUSA_RIPRESA_S
                while time.monotonic() < fine_pausa and not self.stopped():
                    time.sleep(min(0.05, max(0.0, fine_pausa - time.monotonic())))
                return PROSSIMO
            registra_errore(ui_messages, gen.stream_error)
            yield AgentError(gen.stream_error, guasto_backend=True)
            yield self.fine("error", step)
            return FINE

        # Il testo completo, una volta per passo: la rete di sicurezza degli
        # incrementi per chi si e' perso un frame.
        if parser.reasoning:
            yield ReasoningDelta(text=parser.reasoning)
        if parser.answer:
            yield ContentDelta(text=parser.answer)

        contesto = self._contesto_reti(step, gen, parser.answer, parser.reasoning)
        if gen.watchdog_hit:
            contesto.watchdog = True
            contesto.pensiero_token = estimate_tokens(parser.reasoning)
            intervento = reti_mod.rete_pensiero(contesto)
            st.avanzamento.passo_a_vuoto("pensiero interrotto")
            return (yield from self._applica(step, intervento, parser.answer, parser.reasoning))

        answer, faked_tool_output = strip_tool_wrappers(parser.answer.strip())
        reasoning = parser.reasoning.strip()
        if faked_tool_output:
            # Il modello ha scritto un <tool_response> di sua invenzione: non
            # e' una risposta, e non deve impedire il riepilogo finale.
            yield AgentError(
                "Il modello ha inventato un risultato di tool "
                f"(<tool_response>): {faked_tool_output[:200]}"
            )

        # --- recupero delle tool call stampate come testo --------------------
        # Solo se chi chiama lo chiede: di serie un esempio mostrato resta testo.
        gen.recovered = False
        if self.allow_text_tool_calls and not gen.tool_calls and answer:
            candidates, leftover = parse_text_tool_calls(answer)
            if candidates:
                gen.tool_calls[:] = candidates
                answer = leftover
                gen.recovered = True
        gen.answer = answer
        gen.reasoning = reasoning

        if gen.tool_calls:
            return AVANTI

        # --- comandi ancora in corso: chiudere adesso vorrebbe dire chiudere
        # senza il loro esito. Si aspetta, si consegna, e la parola torna al
        # modello. E' anche la strada di "non ho altro da fare: aspetto".
        if attesa_mod.in_corso(self.tool_ctx) and step < self.max_steps:
            yield from self._raccogli_comandi(attendi=True)
            if self.stopped():
                yield from self.halt(step, reasoning, answer)
                return FINE
            riaperta = _riaperta(answer, "attesa_comandi")
            _registra_il_detto(ui_messages, reasoning, answer, riaperta)
            if riaperta:
                ui_messages.append({"role": "user", "hidden": True, "rete": "attesa_comandi",
                                    "content": PREFISSO_NOTA_HARNESS + RIAPERTA_SUFFISSO})
            yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                riaperta=riaperta)
            self.conta("attesa_comandi")
            return PROSSIMO

        # --- nessuna tool call: le reti di sicurezza, in ordine ---------------
        self._rinfresca_verifiche()
        contesto = self._contesto_reti(step, gen, answer, reasoning)
        contesto.chiamate_nel_testo = nomi_chiamate_nel_testo(answer)
        contesto.risposta_inventata = faked_tool_output or ""
        intervento = reti_mod.decidi_senza_tool(contesto, self.reti_senza_tool[1:])
        if intervento is not None:
            st.avanzamento.passo_a_vuoto(f"sollecito {intervento.rete}")
            return (yield from self._applica(step, intervento, answer, reasoning))

        if self.controprove.fragments and step < self.max_steps and not self.verification.unresolved:
            report = self._controprova(None)
            if self.stopped():
                yield from self.halt(step, reasoning, answer)
                return FINE
            if report and report["stato"] == "controesempio":
                riaperta = _riaperta(answer, "controprova")
                _registra_il_detto(ui_messages, reasoning, answer, riaperta)
                ui_messages.append({
                    "role": "user", "hidden": True, "rete": "controprova",
                    "content": PREFISSO_NOTA_HARNESS + "Nella copia isolata una sonda generata "
                    "fallisce. Valuta l'aspettativa sul requisito, correggi solo se pertinente "
                    "e verifica con pytest. Dati della sonda: " + json.dumps(report, ensure_ascii=False),
                })
                yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                    riaperta=riaperta)
                self.conta("controprova")
                return PROSSIMO

        differenze = self._confronta() if (
            step < self.max_steps and self.verification.stato() == "verde") else ""
        if differenze:
            riaperta = _riaperta(answer, "confronto")
            _registra_il_detto(ui_messages, reasoning, answer, riaperta)
            ui_messages.append({"role": "user", "hidden": True, "rete": "confronto",
                                "content": differenze + (RIAPERTA_SUFFISSO if riaperta else "")})
            yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                riaperta=riaperta)
            return PROSSIMO

        # Chi chiude senza un piano arriva qui e non ai controlli di chiusura.
        voci = self._voci_regole()[0] if (
            step < self.max_steps and self.verification.stato() == "verde") else []
        if voci:
            riaperta = _riaperta(answer, "regole")
            _registra_il_detto(ui_messages, reasoning, answer, riaperta)
            ui_messages.append({"role": "user", "hidden": True, "rete": "regole",
                                "content": "\n\n".join(voci)
                                + (RIAPERTA_SUFFISSO if riaperta else "")})
            yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                riaperta=riaperta)
            return PROSSIMO

        if self._serve_revisione(step):
            rilievi, cambiati = yield from self._revisione()
            if rilievi:
                riaperta = _riaperta(answer, "revisione")
                _registra_il_detto(ui_messages, reasoning, answer, riaperta)
                ui_messages.append({"role": "user", "hidden": True, "rete": "revisione",
                                    "workspace_changed": cambiati,
                                    "content": REVISIONE_NOTA.format(rilievi=rilievi)
                                    + (RIAPERTA_SUFFISSO if riaperta else "")})
                yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                    riaperta=riaperta)
                self.conta("revisione")
                st.segna("revisione")
                return PROSSIMO

        ui_messages.append(
            {"role": "assistant", "content": _wrap(reasoning, answer), "ts": time.time()}
        )
        yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False)
        if gen.done_reason == "length":
            yield AvvisoHarness("La risposta finale e' incompleta: il modello ha finito i token "
                                "generabili prima di terminarla.")
        # Anche una generazione senza tool può ricevere una correzione.
        if step < self.max_steps and self.correzioni_in_attesa and self.correzioni_in_attesa():
            return PROSSIMO
        yield self.fine("completed", step)
        return FINE

    # ------------------------------------------------------------------
    # COMANDI IN BACKGROUND (``core/strumenti/attesa.py``)
    # ------------------------------------------------------------------
    def _raccogli_comandi(self, attendi: bool = False) -> Iterator[AgentEvent]:
        """Prende gli esiti dei comandi finiti (o li aspetta tutti).

        L'esito entra subito nel registro delle verifiche, cosi' un
        ``complete`` subito dopo vede il verdetto; in cronologia va invece al
        primo punto pulito (``_consegna_comandi``), mai fra una chiamata e il
        suo risultato. Un esito su file cambiati nel frattempo non vale come
        verde: un rosso si', e' comunque un segnale.
        """
        tool_ctx = self.tool_ctx
        if attendi:
            for c in attesa_mod.in_corso(tool_ctx):
                if not c.finito() and c.id not in self.attese_annunciate:
                    # La UI vede l'attesa come un tool che lavora: e' quello
                    # che succede, e la scheda si chiude con la notifica.
                    self.attese_annunciate.add(c.id)
                    yield ToolStarted(call_id=f"notifica-{c.id}", name="run_command",
                                      args={"command": c.comando, "notifica": c.id})
                attesa_mod.aspetta(c, None, self.stopped)
        for c in attesa_mod.finiti(tool_ctx):
            result = self._controprova(esito_comando_finito(tool_ctx, c))
            riuscito = _comando_riuscito(result)
            if not (riuscito and '"da_rifare"' in result):
                self.verification.record("run_command", result)
                self._dopo_verifica()
            self.notifiche_comandi.append((c.id, c.comando, result))

    def _controprova(self, result: str | None) -> str | dict[str, Any] | None:
        if self.tool_ctx.step >= self.max_steps:
            return result
        return self.controprove.completa(
            result, self.tool_ctx, self.backend, self.params,
            last_user_request(self.ui_messages), self.stopped,
        )

    def _consegna_comandi(self) -> Iterator[AgentEvent]:
        """All'inizio del passo: gli esiti pronti diventano notifiche."""
        yield from self._raccogli_comandi()
        pronte, self.notifiche_comandi = self.notifiche_comandi, []
        for cid, comando, result in pronte:
            self.ui_messages.append({
                "role": "user", "hidden": True, "rete": "notifica_comando",
                "content": (
                    f"<notifica>\nIl comando {cid} (`{comando}`), che girava in "
                    f"background, e' finito. Esito:\n{result}\n</notifica>"
                ),
            })
            self.conta("notifica_comando")
            # Alla UI come un risultato di tool: la scheda "IN CORSO" resta
            # dov'era, l'esito compare qui.
            args = {"command": comando, "notifica": cid}
            if cid not in self.attese_annunciate:
                yield ToolStarted(call_id=f"notifica-{cid}", name="run_command", args=args)
            self.attese_annunciate.discard(cid)
            yield ToolFinished(call_id=f"notifica-{cid}", name="run_command", args=args,
                               result=result, duration_s=0.0,
                               ok=_comando_riuscito(result))

    # ------------------------------------------------------------------
    # CONTROLLI DI CHIUSURA
    # ------------------------------------------------------------------
    def _pronto_per_chiudere(self, step: int) -> bool:
        """Il piano e' tutto chiuso e la verifica e' verde: il riepilogo e' vicino.

        E' il momento in cui il modello sta per scrivere "ho finito". I
        controlli che prima scattavano solo *dopo* quel messaggio (copertura,
        revisore, comandi in background) girano qui, una volta per turno, cosi'
        le correzioni finali avvengono prima del riepilogo e non dopo.
        """
        st = self.st
        if st.controlli_chiusura_fatti or st.uscita_concessa or step >= self.max_steps:
            return False
        if self.stopped():
            return False
        piano = getattr(self.tool_ctx, "plan", None)
        if not (piano and getattr(piano, "finished", False)):
            return False
        if attesa_mod.in_corso(self.tool_ctx):
            # Un comando ancora in corso puo' essere la verifica stessa: si
            # aspetta, e il suo esito decide se il verde c'e'.
            return True
        self._rinfresca_verifiche()
        return self.verification.stato() == "verde"

    def _controlli_di_chiusura(self, step: int) -> Iterator[AgentEvent]:
        st = self.st
        st.controlli_chiusura_fatti = True
        if attesa_mod.in_corso(self.tool_ctx):
            yield from self._raccogli_comandi(attendi=True)
            if self.stopped() or self.verification.stato() != "verde":
                # L'esito rosso arriva come notifica al passo dopo: e' gia'
                # quello il lavoro da fare, e i controlli si rifanno.
                st.controlli_chiusura_fatti = self.stopped()
                return
        voci, brevi, lette = self._voci_regole()
        if lette:
            # Prende il posto del controllo sui simboli: quello chiedeva test
            # di funzioni interne, questo della regola che nessuno prova.
            st.segna("copertura")
        if (
            self.enable_nudge
            and reti_mod.rete_copertura in self.reti_senza_tool
            and not st.scattata("copertura")
        ):
            scoperti = uncovered_symbols(self.tool_ctx)
            if scoperti:
                st.segna("copertura")
                self.conta("coverage")
                elenco = ", ".join(f"{n} (in {f})" for n, f in scoperti[:5])
                voci.append(COVERAGE_NUDGE.format(symbols=elenco))
                brevi.append(f"funzioni nuove senza test ({elenco})")
        if self.partenza is not None and not st.scattata("test_partenza"):
            st.segna("test_partenza")
            verdi = self.partenza.controlla(
                self.tool_ctx.base, str(getattr(self.tool_ctx, "docker_image", "") or "")
            )
            if verdi:
                self.conta("test_partenza")
                elenco = "\n".join(f"- {n}" for n in verdi[:test_partenza_mod.MAX_RIPORTATE])
                if len(verdi) > test_partenza_mod.MAX_RIPORTATE:
                    elenco += f"\n- ... e altri {len(verdi) - test_partenza_mod.MAX_RIPORTATE}"
                voci.append(TEST_PARTENZA_NOTA.format(test=elenco))
                brevi.append(f"{len(verdi)} test nuovi passano anche sul codice di partenza")
        cambiati = False
        if self._serve_revisione(step):
            rilievi, cambiati = yield from self._revisione()
            if rilievi:
                st.segna("revisione")
                self.conta("revisione")
                voci.append(REVISIONE_NOTA.format(rilievi=rilievi))
                brevi.append("il revisore ha trovato casi limite che falliscono")
        if not voci:
            return
        self.conta("controlli_chiusura")
        self.ui_messages.append({
            "role": "user", "hidden": True, "rete": "controlli_chiusura",
            "workspace_changed": cambiati,
            "content": CONTROLLI_CHIUSURA_NOTA.format(voci="\n\n".join(voci)),
        })
        yield AvvisoHarness(
            "Piano chiuso, ma prima del riepilogo finale restano correzioni: "
            + "; ".join(brevi) + ". Il modello le fa adesso."
        )

    # ------------------------------------------------------------------
    # REVISIONE (``core/revisore.py``)
    # ------------------------------------------------------------------
    def _file_di_codice_scritti(self) -> list[str]:
        scritti = set(self.st.avanzamento.file_scritti())
        scritti |= {str(p) for p in getattr(self.tool_ctx, "touched_files", set()) or set()}
        return sorted(revisore_mod.file_di_codice(sorted(scritti)))

    def _serve_revisione(self, step: int) -> bool:
        """Una volta per turno, a chiusura, con codice scritto e una verifica verde."""
        if not self.revisore or self.st.revisione_fatta or step >= self.max_steps:
            return False
        if self.verification.stato() != "verde":
            return False
        return bool(self._file_di_codice_scritti())

    def _revisione(self) -> Generator[AgentEvent, None, tuple[str, bool]]:
        self.st.revisione_fatta = True
        tool_ctx = self.tool_ctx
        file = self._file_di_codice_scritti()
        verdi = [v.comando for v in self.verification.verifiche.values()
                 if v.stato == verifiche_mod.VERDE]
        contratto = getattr(tool_ctx.plan, "contratto", {}) or {}
        testo = revisore_mod.compito(
            last_user_request(self.ui_messages), str(contratto.get("fatto_quando") or ""),
            file, sorted(getattr(tool_ctx, "new_symbols", {}) or {}), verdi,
            self.riferimento.nome if self.riferimento else "",
        )
        call_id = f"revisore-{int(time.time() * 1000)}"
        args = {"file": file}
        yield ToolStarted(call_id=call_id, name=revisore_mod.NOME, args=args)
        inizio = time.monotonic()
        try:
            esito = revisore_mod.esegui(
                testo,
                backend=self.backend.scope("revisore"),
                params=self.params,
                tools_schema=self.tools_schema,
                tool_ctx=tool_ctx,
                env_header=self.env_header,
                run_turn=run_turn,
                build_messages=build_api_messages,
                should_stop=self.should_stop,
            )
        except Exception as exc:  # noqa: BLE001 - il revisore non deve rompere il turno
            logger.warning("revisore fallito: %s", exc)
            esito = {"rilievi": "", "passi": 0, "concluso": False, "motivo": str(exc)}
        rilievi = str(esito.get("rilievi") or "")
        # Un revisore che non conclude non blocca l'autore, ma non e' un si'.
        concluso = bool(esito.get("concluso", True))
        self.st.revisione_esito = (
            "non_conclusa" if not concluso else "rilievi" if rilievi else "nessun_rilievo")
        detto = rilievi or revisore_mod.NESSUN_RILIEVO
        if not concluso:
            detto = "\n".join(filter(None, (
                f"{revisore_mod.NON_CONCLUSA}: {esito.get('motivo') or 'nessuna risposta'}",
                rilievi, str(esito.get("prove") or ""))))
        yield ToolFinished(
            call_id=call_id, name=revisore_mod.NOME, args=args,
            result=json.dumps({"passi": esito.get("passi", 0), "rilievi": detto},
                              ensure_ascii=False),
            duration_s=round(time.monotonic() - inizio, 2), ok=concluso,
        )
        cambiati = bool(esito.get("file_toccati"))
        if cambiati:
            tool_ctx.read_cache.clear()
        return rilievi, cambiati

    def _contesto_reti(self, step: int, gen: _Generazione, answer: str,
                       reasoning: str) -> reti_mod.Contesto:
        return reti_mod.Contesto(
            stato=self.st,
            passo=step,
            max_passi=self.max_steps,
            risposta=answer,
            ragionamento=reasoning,
            done_reason=gen.done_reason,
            richiesta=last_user_request(self.ui_messages),
            piano=self.tool_ctx.plan,
            verifiche=self.verification,
            tool_ctx=self.tool_ctx,
            enable_nudge=self.enable_nudge,
            require_summary=self.require_summary,
            max_tokens=int(getattr(self.params, "max_tokens", 0) or 0),
        )

    def _applica(self, step: int, iv: reti_mod.Intervento, answer: str,
                 reasoning: str) -> Iterator[AgentEvent]:
        """Il punto unico in cui una rete diventa messaggi ed eventi."""
        st = self.st
        ui_messages = self.ui_messages
        answer = iv.detto or answer
        # Una risposta con del testo che non chiude il turno: l'utente l'ha
        # appena letta come finale, quindi va detto che non lo e' e perche'.
        riaperta = (
            _riaperta(answer, iv.rete)
            if iv.turno_assistente and not iv.chiudi and iv.registra != "mai" else ""
        )
        if iv.errore_prima:
            yield AgentError(iv.errore_prima)
        if iv.registra == "sempre":
            record = {"role": "assistant", "content": _wrap(reasoning, answer), "ts": time.time()}
            if riaperta:
                record["riaperta"] = riaperta
            ui_messages.append(record)
        elif iv.registra == "se_detto":
            _registra_il_detto(ui_messages, reasoning, answer, riaperta)
        if iv.sollecito:
            ui_messages.append({"role": "user", "hidden": True, "rete": iv.rete,
                                "content": iv.sollecito + (RIAPERTA_SUFFISSO if riaperta else "")})
        if iv.turno_assistente:
            yield AssistantTurn(content=answer, reasoning=reasoning, has_tool_calls=False,
                                riaperta=riaperta)
        if iv.errore_dopo and iv.chiudi == "error":
            registra_errore(ui_messages, iv.errore_dopo)
        if iv.errore_dopo:
            yield AgentError(iv.errore_dopo)
        if iv.conteggio:
            self.conta(iv.conteggio)
        st.segna(iv.rete)
        if iv.rete == "pensiero" and not iv.chiudi:
            st.watchdog_fires += 1
        if iv.servizio:
            st.passi_di_servizio += 1
        if iv.chiudi:
            yield self.fine(iv.chiudi, step)
            return FINE
        return PROSSIMO

    # ------------------------------------------------------------------
    # ESEGUI
    # ------------------------------------------------------------------
    def _esegui_tool(self, step: int, gen: _Generazione) -> Iterator[AgentEvent]:
        st = self.st
        tool_ctx = self.tool_ctx
        ui_messages = self.ui_messages
        tool_calls = gen.tool_calls
        answer, reasoning, recovered = gen.answer, gen.reasoning, gen.recovered
        st.scatti.pop("tagliata", None)      # contano solo quelle di fila
        self.chiamate_eseguite: list[Chiamata] = []
        # Validate envelopes as a batch before any effect; duplicate ids make
        # results ambiguous and malformed envelopes must never reach indexing.
        seen_ids: set[str] = set()
        malformed = False
        for call in tool_calls:
            if (
                not isinstance(call, dict)
                or not isinstance(call.get("id"), str)
                or not call["id"]
                or call["id"] in seen_ids
                or not isinstance(call.get("name"), str)
                or not isinstance(call.get("arguments"), str)
            ):
                malformed = True
                break
            seen_ids.add(call["id"])
        if malformed:
            registra_errore(
                ui_messages, "Protocol error: malformed or duplicate tool-call envelope"
            )
            yield AgentError("Protocol error: malformed or duplicate tool-call envelope")
            yield self.fine("error", step)
            return FINE

        assistant_record: dict[str, Any] = {
            "role": "assistant",
            "content": _wrap(reasoning, answer),
            "tool_calls": [
                {
                    "id": call["id"],
                    "type": "function",
                    "function": {"name": call["name"], "arguments": call["arguments"]},
                }
                for call in tool_calls
            ],
            "recovered": recovered,
            "ts": time.time(),
        }
        ui_messages.append(assistant_record)
        yield AssistantTurn(
            content=answer,
            reasoning=reasoning,
            has_tool_calls=True,
            recovered=recovered,
        )

        # ask_user_question sospende il turno, quindi va eseguito per ultimo:
        # cosi' tutti gli altri tool dello stesso passo hanno gia' il loro
        # risultato in cronologia e non restano tool_call_id scoperti.
        asks = [c for c in tool_calls if c["name"] == ASK_USER_TOOL]
        ordered = [c for c in tool_calls if c["name"] != ASK_USER_TOOL] + asks

        def reject_call(call: dict[str, Any], error: dict[str, Any]) -> ToolFinished:
            """Close a call without execution, preserving the protocol pairing."""
            result = json.dumps(error, ensure_ascii=False)
            ui_messages.append({
                "role": "tool", "tool_call_id": call["id"], "name": call["name"],
                "content": result, "args": {}, "duration_s": 0.0,
                "ok": False, "ts": time.time(),
            })
            return ToolFinished(call_id=call["id"], name=call["name"], args={},
                                result=result, duration_s=0.0, ok=False)

        def close_remaining(
            calls: list[dict[str, Any]], *, per_stop: bool = False
        ) -> Iterator[ToolFinished]:
            # Due cause diverse, due frasi diverse: lo stop dell'utente non e'
            # una domanda in sospeso.
            errore = ({
                "error": "Chiamata non eseguita: il turno e' stato interrotto dall'utente.",
                "error_code": "turn_stopped", "retryable": False,
                "hint": "Se serve ancora, rivalutala alla prossima richiesta.",
            } if per_stop else {
                "error": "Chiamata non eseguita: il turno e' sospeso.",
                "error_code": "turn_suspended", "retryable": False,
                "hint": "Attendi la risposta dell'utente e rivaluta questa azione.",
            })
            for pending in calls:
                yield reject_call(pending, dict(errore))

        # Dopo una correzione sono ancora utili le letture locali indipendenti.
        # Dalla prima azione rinviata in poi anche una lettura può dipendere
        # dall'effetto mancante. Le domande hanno il loro percorso separato.
        rinvio = False

        def da_rivalutare(nome: str) -> bool:
            return rinvio or (
                nome not in LETTURE_LOCALI
                and self.correzioni_in_attesa is not None and self.correzioni_in_attesa()
            )

        def rinvia(call: dict[str, Any]) -> Iterator[AgentEvent]:
            nonlocal rinvio
            prima = not rinvio
            rinvio = True
            self.deferred_tools += 1
            yield reject_call(call, {
                "error": "Azione non eseguita per una correzione dell'utente.",
                "error_code": "steering_pending", "retryable": False,
                "hint": "Leggi il nuovo vincolo e valuta di nuovo il lavoro ancora necessario.",
            })
            if prima:
                yield AvvisoHarness(
                    f"Correzione ricevuta. Ho sospeso {call['name']} e le operazioni successive "
                    "di questo passo per rivalutarle."
                )

        for call_index, call in enumerate(ordered):
            if call["name"] not in self.allowed_tools:
                yield reject_call(call, {
                    "error": f"Tool '{call['name']}' non disponibile in questo turno.",
                    "error_code": "tool_not_allowed", "retryable": False,
                    "hint": "Usa solo i tool presenti nello schema della richiesta corrente.",
                })
                continue
            if self.stopped():
                yield from close_remaining(ordered[call_index:], per_stop=True)
                yield from self.halt(step)
                return FINE
            try:
                validated_args = loads_object(call["arguments"])
            except JsonBoundaryError as exc:
                error = argomenti_illeggibili(
                    call["arguments"], gen.done_reason,
                    int(getattr(gen.params_passo, "max_tokens", 0) or 0),
                )
                error.update(error_code="invalid_json", retryable=False,
                             details=[{"path": "$", "message": str(exc)}])
            else:
                error = validate_tool_arguments(call["name"], validated_args)
            if error:
                yield reject_call(call, error)
                continue
            if call["name"] == ASK_USER_TOOL:
                raw_args = validated_args
                question = normalise_question(raw_args if isinstance(raw_args, dict) else {})

                if not question["question"]:
                    yield reject_call(call, {
                        "error": "Parametro 'question' mancante.",
                        "error_code": "invalid_arguments", "retryable": False,
                        "hint": "Riformula la domanda in una frase.",
                    })
                    continue

                # Il risultato di questo tool arriva dall'utente: lo si scrive
                # in cronologia solo alla ripresa (vedi resume_with_answer).
                yield from close_remaining(ordered[call_index + 1:])
                ui_messages.append(
                    {
                        "role": "pending_question",
                        "tool_call_id": call["id"],
                        "name": ASK_USER_TOOL,
                        **question,
                        "ts": time.time(),
                    }
                )
                yield AwaitingUserInput(
                    call_id=call["id"],
                    question=question["question"],
                    options=question["options"],
                    allow_multiple=question["allow_multiple"],
                )
                yield self.fine("awaiting_user", step)
                return FINE

            args = validated_args

            if self.stopped():
                # Il tool non parte, ma la sua tool_call e' gia' in cronologia:
                # va comunque chiusa con un risultato.
                cancelled = json.dumps(
                    {"error": "Interrotto dall'utente prima dell'esecuzione."},
                    ensure_ascii=False,
                )
                ui_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "name": call["name"],
                        "content": cancelled,
                        "args": args,
                        "duration_s": 0.0,
                        "ok": False,
                        "ts": time.time(),
                    }
                )
                yield ToolFinished(
                    call_id=call["id"],
                    name=call["name"],
                    args=args,
                    result=cancelled,
                    duration_s=0.0,
                    ok=False,
                )
                continue

            if da_rivalutare(call["name"]):
                yield from rinvia(call)
                continue

            # Diario degli effetti: l'intento si scrive **prima** dell'effetto.
            # Il server salva su ToolStarted dei tool con effetti, quindi un
            # crash durante l'esecuzione lascia su disco la traccia che la
            # chiamata era partita (vedi ``core/ciclo/ripresa.py``).
            # Niente ``hidden``: quel flag vuol dire "sollecito dell'harness al
            # modello"; l'intento non arriva ne' al modello ne' alla UI, che
            # ignorano il ruolo ``intento``.
            if call["name"] in ripresa_mod.CON_DIARIO:
                ui_messages.append(ripresa_mod.intento(
                    call["id"], call["name"], args,
                    str(getattr(tool_ctx, "workspace", "") or ""),
                ))
            yield ToolStarted(call_id=call["id"], name=call["name"], args=args)

            if (
                call["name"] == PLAN_TOOL
                and str(args.get("action") or "").strip().lower() == "complete"
                and attesa_mod.in_corso(tool_ctx)
            ):
                # Chiudere un punto chiede una verifica verde: se la verifica
                # sta ancora girando, il verdetto si aspetta, non si indovina.
                yield from self._raccogli_comandi(attendi=True)

            # ToolStarted può aver atteso il salvataggio del diario. Ultimo
            # controllo prima di ammettere davvero l'azione al dispatch.
            if self.stopped():
                yield from close_remaining(ordered[call_index:], per_stop=True)
                yield from self.halt(step)
                return FINE
            if da_rivalutare(call["name"]):
                yield from rinvia(call)
                continue

            started = time.perf_counter()
            result = dispatch(tool_ctx, call["name"], args)
            if call["name"] == "run_command" and not _in_corso(result):
                result = self._controprova(result)
            elif _esito_del_tool(result):
                self.controprove.modifica(call["name"], args)
            duration = time.perf_counter() - started
            if call["name"] in ("read_file", "read_files"):
                self.read_seconds += duration
                self.read_calls += 1

            ok = _esito_del_tool(result)
            in_corso = call["name"] == "run_command" and _in_corso(result)
            # Ripetizioni, fallimenti ripetuti e file che tornano indietro non
            # si contano piu' qui: sono diagnosi dell'arbitro del progresso
            # (``core/ciclo/avanzamento.py``), che le legge dalle chiamate del
            # passo in ``_dopo_tool``.
            if not in_corso:
                self.verification.record(call["name"], result)
            self._dopo_verifica()
            if call["name"] == "run_command" and not in_corso and not _comando_riuscito(result):
                ok = False
            if not ok:
                st.retry_reasoning = True
            if reti_mod.e_una_possibile_scrittura(call["name"], args, ok):
                st.scritture_riuscite += 1
            self.chiamate_passo.append((str(call["name"]), bool(ok)))
            self.chiamate_eseguite.append(Chiamata(str(call["name"]), dict(args), bool(ok),
                                                   leggi_esito(result)))
            st.tools_used = True
            ui_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": call["name"],
                    "content": result,
                    "args": args,
                    "duration_s": round(duration, 2),
                    "ok": ok,
                    "ts": time.time(),
                }
            )
            yield ToolFinished(
                call_id=call["id"],
                name=call["name"],
                args=args,
                result=result,
                duration_s=duration,
                ok=ok,
            )
            if call["name"] == PLAN_TOOL and ok:
                yield PlanUpdated(
                    steps=tool_ctx.plan.to_list(),
                    summary=render_summary(tool_ctx.plan),
                )
                # Il cancello: su un piano lungo l'utente lo legge prima che
                # parta il lavoro. Scatta una volta sola.
                if (
                    self.plan_gate
                    and not st.gate_mostrato
                    and str(args.get("action") or "").strip().lower() == "set"
                    and len(tool_ctx.plan.steps) >= PUNTI_PER_IL_CANCELLO
                ):
                    st.gate_mostrato = True
                    yield from close_remaining(ordered[call_index + 1:])
                    domanda = {
                        "question": (
                            f"Il piano ha {len(tool_ctx.plan.steps)} punti e il "
                            "lavoro sta per cominciare. Lo leggi prima?"
                        ),
                        "options": [
                            {
                                "label": "Procedi",
                                "description": "Il piano va bene: comincia dal primo punto.",
                            },
                            {
                                "label": "Correggi",
                                "description": (
                                    "Scrivi cosa cambiare e il piano viene "
                                    "riscritto prima che parta il lavoro."
                                ),
                            },
                        ],
                        "allow_multiple": False,
                    }
                    ui_messages.append(
                        {
                            "role": "pending_question",
                            "kind": GATE_PIANO,
                            "tool_call_id": "",
                            "name": ASK_USER_TOOL,
                            **domanda,
                            "ts": time.time(),
                        }
                    )
                    yield AwaitingUserInput(
                        call_id="",
                        question=domanda["question"],
                        options=domanda["options"],
                        allow_multiple=False,
                    )
                    yield self.fine("awaiting_user", step)
                    return FINE
            if call["name"] == NOTES_TOOL and ok:
                yield NotesUpdated(notes=tool_ctx.notes.to_list())
            anteprima = preview_from_result(
                call["name"], args, result, ok, auto=self.auto_preview
            )
            if anteprima is not _NO_PREVIEW:
                # La cartella servita si sa solo qui, dove c'e' il workspace.
                if (
                    isinstance(anteprima, dict)
                    and anteprima.get("path")
                    and "root" not in anteprima
                ):
                    anteprima["root"] = preview_root(
                        tool_ctx.workspace, str(anteprima["path"])
                    )
                tool_ctx.preview = anteprima
                yield PreviewUpdated(payload=anteprima)
        return AVANTI

    # ------------------------------------------------------------------
    # DOPO I TOOL
    # ------------------------------------------------------------------
    def _dopo_tool(self, step: int, gen: _Generazione,
                   vista: VistaLetture | None = None) -> Iterator[AgentEvent]:
        st = self.st
        tool_ctx = self.tool_ctx
        ui_messages = self.ui_messages
        # --- estratto del pensiero dei punti appena chiusi ------------------
        # La casella postale si svuota **sempre**, anche quando non si estrae.
        chiusi = list(tool_ctx.punti_chiusi)
        tool_ctx.punti_chiusi.clear()
        if chiusi and self.estratto_pensiero and self.schedario is not None and not self.stopped():
            # La traccia di questo passo si attacca adesso: il pensiero del
            # passo che ha chiuso il punto appartiene a quel punto.
            self.marca_pensiero()
            for chiuso in chiusi:
                blocchi = pensiero.blocchi_del_punto(ui_messages, chiuso["id"])
                if not blocchi:
                    continue
                distillato = pensiero.estrai(
                    blocchi,
                    punto=chiuso["text"],
                    backend=self.backend.scope("memory_extract"),
                    params=self.params,
                    should_stop=self.stopped,
                )
                if not distillato:
                    continue
                voce = libreria.archivia_estratto(
                    self.schedario,
                    punto=chiuso["text"],
                    estratto=distillato,
                    saltato=bool(chiuso.get("saltato")),
                )
                if voce is not None:
                    # L'indice in coda cambia adesso, non al turno prossimo.
                    self.blocco_libreria = self._blocco_libreria()

        if self.stopped():
            # A tool conclusi e risultati in cronologia: il punto piu' pulito.
            yield self.fine("stopped", step)
            return FINE

        # --- conteggi del passo ---------------------------------------------
        # Un passo, un punto: il segnale e' il passo che *solo* guarda.
        nomi_del_passo = {c["name"] for c in gen.tool_calls}
        if nomi_del_passo and nomi_del_passo <= set(TOOL_ESPLORATIVI):
            st.esplorazioni_di_fila += 1
        else:
            st.esplorazioni_di_fila = 0
        if len(gen.tool_calls) == 1 and gen.tool_calls[0]["name"] == "read_file":
            st.letture_singole_di_fila += 1
        else:
            st.letture_singole_di_fila = 0
        st.avanzamento.registra_passo(step, self.chiamate_eseguite, vista=vista)

        # --- note in coda ai risultati (``core/ciclo/reti.note_dopo_tool``) --
        # Dopo i risultati, mai in mezzo: spezzerebbero l'adiacenza fra
        # l'assistant con le tool_calls e i suoi risultati.
        for nota in reti_mod.note_dopo_tool(reti_mod.ContestoDopo(
            stato=st, passo=step, max_passi=self.max_steps, recuperate=gen.recovered,
            tool_ctx=tool_ctx, require_plan=self.require_plan and self.profilo.nota_piano,
            enable_nudge=self.enable_nudge,
            abilita_delega=self.abilita_delega and self.profilo.nota_delega,
            monitor=self.monitor_avanzamento,
            esempio_delega=self._esempio_delega,
        )):
            self.conta(nota.conteggio)
            ui_messages.append({"role": "user", "content": nota.testo, "hidden": True,
                                "rete": nota.conteggio})
        # --- controlli di chiusura, prima del riepilogo finale ---------------
        if self._pronto_per_chiudere(step):
            yield from self._controlli_di_chiusura(step)

        if gen.chiamate_scartate:
            self.conta("chiamate_troncate")
            ui_messages.append({"role": "user", "hidden": True, "content": (
                f"{PREFISSO_NOTA_HARNESS} in questo passo hai emesso piu' di "
                f"{MAX_TOOL_CALLS_PER_STEP} chiamate: ho eseguito le prime "
                f"{MAX_TOOL_CALLS_PER_STEP}, le altre no. Ripeti solo quelle che "
                "servono ancora, in passi piu' piccoli."
            )})

        # --- monitor di avanzamento: la chiusura ---------------------------
        if (
            self.monitor_avanzamento
            and st.avanzamento.da_chiudere
            and step < self.max_steps
        ):
            self.conta("stallo_chiuso")
            yield AgentError(
                f"Turno fermato: {st.avanzamento.senza_progresso} passi di fila senza "
                "niente di verificabile (nessun file nuovo, nessuna scrittura andata "
                "a segno, nessuna verifica passata, nessun punto chiuso)."
            )
            yield from self._riepilogo_forzato(PROMPT_RIEPILOGO_STALLO)
            yield self.fine("stallo", step)
            return FINE
        return AVANTI

    # ------------------------------------------------------------------
    # COMPATTAZIONE SELETTIVA (``core/selezione.py``)
    # ------------------------------------------------------------------
    def _selezione(
        self, step: int, blocco_piano: str, api_messages: list[dict[str, Any]],
        finestra: int, prima_tok: int,
    ) -> Iterator[AgentEvent]:
        """Prova a liberare contesto togliendo chiamate vecchie; None se non basta.

        Generatore con valore di ritorno (``yield from``): emette l'evento di
        compattazione solo se la selezione resta, e torna la selezione (o
        None) con la vista da usare.
        """
        piano = "; ".join(
            f"{p.id}. {p.text}" for p in (self.tool_ctx.plan.open_steps if self.tool_ctx.plan else [])
        )
        valutatore = self.valutatore_selezione if self.selezione == "valutatore" else None

        def pressione(messaggi: list[dict[str, Any]]) -> float:
            return context_pressure(self._costruisci(step, blocco_piano, messaggi), finestra,
                                    reserved_tokens=self.schema_tokens)

        proposta = proponi_selezione(
            self.ui_messages, budgets=self.budgets, strip_thinking=self.strip_thinking,
            finestra=finestra, valutatore=valutatore, piano=piano, pressione=pressione,
        )
        if proposta is None:
            self.conta("selezione_impossibile")
            return None, api_messages
        fine, sel = proposta
        self.ui_messages.insert(fine, sel.record)
        prova = self._costruisci(step, blocco_piano)
        if context_pressure(prova, finestra, reserved_tokens=self.schema_tokens) > (
            selezione_mod.QUOTA_OBIETTIVO
        ):
            # Non basta: si toglie e si riassume come prima. Stessa regola di
            # fast-jev (``minReductionRatio``): meglio un riassunto che una
            # selezione che riscatta al passo dopo.
            del self.ui_messages[fine]
            self.conta("selezione_insufficiente")
            return None, api_messages
        self.tool_ctx.read_cache.clear()
        self.conta("compattazione_selettiva")
        if sel.errore:
            self.conta("valutatore_giu")
        yield HistoryCompacted(
            messages=sel.candidati, tokens_before=prima_tok,
            tokens_after=estimate_messages_tokens(prova),
            summary=sel.record["descrizione"],
        )
        return sel, prova

    # ------------------------------------------------------------------
    # MEMORIA DEL PROGETTO (``core/memoria_progetto.py``)
    # ------------------------------------------------------------------
    def _memoria_dovuta(self, fine: TurnFinished) -> bool:
        """Si scrive la memoria del progetto alla chiusura di questo turno?"""
        return bool(
            self.memoria_progetto
            and getattr(self.tool_ctx, "progetto_dir", "")
            and fine.reason in memoria_mod.MOTIVI_DI_CHIUSURA
            and not self.stopped()
            and memoria_mod.turno_ha_lavorato(self.ui_messages)
        )

    def _scrivi_memoria(self) -> Iterator[AgentEvent]:
        """Un passo in piu', in coda alla conversazione, per la memoria.

        La richiesta e' la stessa cronologia dei passi del turno (stesso prompt
        di sistema, stesso environment, stessi schemi dei tool) piu' un
        messaggio in fondo: il server riusa il prefisso in cache. Niente
        pensiero, niente strumenti nella risposta, al massimo
        ``MAX_TOKEN_MEMORIA`` token. Una risposta che non si legge o un disco
        che dice di no non fanno fallire il turno, che e' gia' finito: si dice
        cosa e' successo nella goccia, e basta.
        """
        tool_ctx = self.tool_ctx
        cartella = str(tool_ctx.progetto_dir)
        yield MemoriaProgetto(fase="inizio", progetto=cartella)
        # Dal disco, non dal ToolContext: l'utente puo' averla corretta dalla
        # schermata del progetto mentre il turno girava, e le sue correzioni
        # sono proprio quelle che l'harness non deve scavalcare.
        config = progetto_mod.leggi_config(cartella)
        aperti = [
            f"{p.id}. {p.text}" for p in (tool_ctx.plan.open_steps if tool_ctx.plan else [])
        ]
        api = build_api_messages(
            self.ui_messages,
            system_prompt=self.system_prompt,
            env_header=self.env_header,
            strip_thinking=self.strip_thinking,
            compact_old_tools=self.compact_old_tools,
            images=self.images,
            budgets=self.budgets,
            nota_comunicazione=False,
        )
        # Le note della chat vanno dentro la richiesta: sono "cosa ha capito"
        # il modello in questa conversazione, cioe' la materia prima migliore
        # per la memoria -- e muoiono con la chat.
        richiesta = "\n\n".join(
            b for b in (render_notes(tool_ctx.notes),
                        memoria_mod.richiesta(config, piano_aperto=aperti)) if b
        )
        api.append({"role": "user", "content": richiesta})
        tetto, _spazio = tetto_per_la_finestra(
            api,
            int(getattr(self.params, "num_ctx", 0) or 0),
            min(int(getattr(self.params, "max_tokens", 2048) or 2048),
                memoria_mod.MAX_TOKEN_MEMORIA),
        )
        if tetto < TETTO_INUTILE:
            yield MemoriaProgetto(
                fase="fine", progetto=cartella,
                motivo="La finestra di contesto e' troppo piena per un passo in piu': "
                "la memoria resta com'era.",
            )
            return
        p = replace(self.params, think=False, temperature=0.1, max_tokens=tetto)
        testo = service_text(
            self.backend.scope("memoria_progetto"), api, p,
            should_stop=self.stopped, tools=self.tools_schema,
        )
        if self.stopped():
            yield MemoriaProgetto(fase="fine", progetto=cartella,
                                  motivo="Interrotta: la memoria resta com'era.")
            return
        operazioni = memoria_mod.interpreta(testo)
        if operazioni is None:
            yield MemoriaProgetto(
                fase="fine", progetto=cartella,
                motivo="La risposta del modello non era leggibile: la memoria "
                "resta com'era." if testo else "Il modello non ha risposto: la "
                "memoria resta com'era.",
            )
            return
        esito = progetto_mod.applica_operazioni(
            cartella, operazioni, autore="harness",
            chat=getattr(tool_ctx, "chat_id", ""), titolo_chat=getattr(tool_ctx, "chat_titolo", ""),
        )
        if esito.cambiata:
            tool_ctx.progetto_memoria = tuple(progetto_mod.leggi_config(cartella).memoria)
            tool_ctx.progetto_memoria_changed()
        dati = esito.as_dict()
        dati["riassunto"] = memoria_mod.riassunto_esito(dati)
        # Nella cronologia, per la goccia che si ridisegna riaprendo la chat.
        # Al modello non arriva: ``build_api_messages`` non conosce il ruolo.
        self.ui_messages.append({"role": "memoria", "esito": dati, "ts": time.time()})
        yield MemoriaProgetto(fase="fine", progetto=cartella, esito=dati,
                              motivo=esito.errore)

    # ------------------------------------------------------------------
    # CHIUSURA A PASSI FINITI
    # ------------------------------------------------------------------
    def _riepilogo_forzato(self, prompt: str) -> Iterator[AgentEvent]:
        """Una chiamata sola, senza tool, per dire all'utente cosa e' successo."""
        if not (self.require_summary and self.st.tools_used
                and not ultima_risposta(self.ui_messages)):
            return
        self.conta("riepilogo_forzato")
        testo = riepilogo_finale(
            self.ui_messages,
            backend=self.backend.scope("final_summary"),
            params=self.params,
            budgets=self.budgets,
            strip_thinking=self.strip_thinking,
            should_stop=self.stopped,
            prompt=prompt,
        )
        if testo:
            self.ui_messages.append(
                {
                    "role": "assistant",
                    "content": testo,
                    # Detto, perche' non e' una risposta come le altre: e' un
                    # referto chiesto dall'harness a turno gia' finito.
                    "forzato": True,
                    "ts": time.time(),
                }
            )
            yield AssistantTurn(content=testo, reasoning="", has_tool_calls=False)

    def _passi_finiti(self) -> Iterator[AgentEvent]:
        # I passi sono finiti. Non e' un sollecito e non poteva esserlo:
        # ``SUMMARY_NUDGE`` chiede di scrivere al passo **successivo**, e qui
        # un passo successivo non c'e' piu'.
        self.marca_pensiero()
        if self.stopped():
            yield from self.halt(self.max_steps)
            return
        yield from self._riepilogo_forzato(PROMPT_RIEPILOGO_FINALE)
        yield self.fine("stopped" if self.stopped() else "max_steps", self.max_steps)


# ``MAX_VERIFY_NUDGES``, ``MAX_TRUNCATED_NUDGES``, ``LOOP_THRESHOLD`` e
# ``MAX_ESPLORAZIONI_SENZA_DELEGA`` vivono in ``core/ciclo/reti.py`` con le reti
# che li usano; ``TOOL_ESPLORATIVI`` in ``core/ciclo/stato.py``. Qui restano
# importati con gli stessi nomi.

# Passi di attesa prima di ritentare una compattazione che non e' riuscita.
PAUSA_COMPATTAZIONE_FALLITA = 3
# Passi di fila con una sola lettura prima del promemoria di batch in coda.
# Due: il primo passo a lettura singola e' normale (si guarda una cosa e si
# decide), il secondo di fila e' gia' una serie che si poteva chiedere insieme.
PASSI_PER_IL_PROMEMORIA_BATCH = 2

# Errori della chiamata al modello che valgono una ripresa. Il confine non e'
# "grave / non grave": e' **la conversazione e' ancora valida?**. Un timeout, una
# connessione caduta, un 502 del reverse proxy davanti a Ollama lasciano intatti
# la cronologia, il piano e i file gia' scritti: manca solo la risposta di
# questo passo, e chiederla di nuovo costa un passo. Un 404 sul modello o un
# payload rifiutato invece si ripresenteranno identici, e riprovare vuol dire
# solo far aspettare l'utente prima di dirgli la stessa cosa.
#
# Perche' serve: un turno lungo puo' durare mezz'ora e aver gia' prodotto
# venti file. Buttarlo perche' una singola HTTP e' caduta significa perdere il
# lavoro **e** far ricominciare l'utente da capo, che e' il costo piu' alto
# possibile per l'errore piu' banale.
_ERRORI_RIPROVABILI = (
    re.compile(r"\btimeout\b", re.I),
    re.compile(r"errore di rete verso", re.I),
    re.compile(r"errore verso ollama", re.I),
    re.compile(r"\bHTTP 5\d\d\b"),
    re.compile(r"connection (reset|aborted|refused|error)", re.I),
    re.compile(r"(remote ?protocol|read|write|connect|pool) ?error", re.I),
    re.compile(r"(peer closed connection|server disconnected|incomplete (read|chunked))", re.I),
    re.compile(r"\btemporarily unavailable\b", re.I),
    re.compile(r"(apiconnectionerror|apitimeouterror|internalservererror|serviceunavailable|readtimeout|connecttimeout|writetimeout)", re.I),
)
# Due riprese e poi si dice com'e' andata. Oltre, si trasformerebbe un servizio
# spento in un turno che gira a vuoto consumando passi senza dirlo a nessuno.
MAX_RIPRESE_STREAM = 2
# Pausa fra una ripresa e l'altra. Piccola: e' un respiro, non un backoff.
PAUSA_RIPRESA_S = 1.0


def errore_riprovabile(testo: str) -> bool:
    """L'errore di stream lascia la conversazione utilizzabile?

    Si guarda il testo perche' e' quello che i backend producono: ``StreamEvent
    ("error", text=...)`` non porta un codice. Il criterio e' volutamente
    stretto -- si riprova solo su quello che si riconosce -- cosi' un errore
    nuovo o inatteso continua a chiudere il turno e a finire sotto gli occhi
    dell'utente invece di essere riprovato due volte in silenzio.
    """
    if not testo:
        return False
    return any(rx.search(testo) for rx in _ERRORI_RIPROVABILI)


WATCHDOG_RATIO = 0.55
# Tetti assoluti al pensiero di un singolo passo, in token. La sola quota del
# budget bastava finche' il budget era piccolo: con ``num_ctx`` a 16k il tetto
# di generazione e' 8.192 token e il 55% fa 4.500, che e' una soglia vera. Con
# la finestra a 98k e ``max_tokens`` a 32k lo stesso 55% diventa 17.600 token
# di solo pensiero prima che qualcuno intervenga -- non e' piu' un guard-rail,
# e' un permesso. La sessione del 19/08/2026 lo mostra: 60.000 caratteri di
# ``<think>`` in un passo, e il watchdog che scatta quando il danno e' fatto.
# Il primo passo del turno ha piu' spazio perche' e' l'unico che deve davvero
# decidere; dal secondo in poi si sta eseguendo, e per eseguire bastano poche
# centinaia di token.
#
# Ritaratura del 07/12/2026 su Qwen4-35B-A3B (7 sessioni, 170 passi tracciati,
# llama-server): pensa molto meno del 3.8 -- mediana 608 caratteri contro
# 3.394, massimo 9.636 contro 52.480 -- e i passi lunghi stanno dove si decide
# (``manage_plan`` p90 6.036 caratteri), che con Qwen4 spesso non e' il primo:
# prima legge, poi pianifica. L'unica interruzione delle 170 e' caduta proprio
# li', a 2.004 token, al passo 2 dopo una ``read_file``. Su un backend che non
# sa continuare il pensiero interrotto si butta e si ripaga, quindi il tetto
# dei passi successivi sale a 3.000 token (10.800 caratteri): sopra ogni passo
# misurato, e ancora cinque volte sotto le fughe del 3.8.
THINK_CEILING_FIRST = 5000
THINK_CEILING_STEP = 3000
# Due interruzioni per punto del piano (per turno, se il piano non c'e'): il
# contatore si azzera in ``_prepara`` quando cambia il punto. Alla terza sullo
# stesso punto il modello ha evidentemente bisogno di quel pensiero: lo si
# lascia finire e, se sfora, ci pensa il rilevamento del troncamento -- meglio
# un passo lento di uno in cui l'harness e il modello si contendono il
# controllo all'infinito. Era per turno fino al 07/12/2026: scelta
# dell'utente, dopo la review che lo mostrava scoperto sui turni lunghi.
MAX_WATCHDOG_FIRES = 2
# Exit code che segnalano un comando sbagliato, non un progetto rotto.
# La definizione vive nel registro, insieme al resto delle regole su cosa conta
# come verifica; qui resta il nome con cui il ciclo e i test la chiamano.
SHELL_NOT_A_VERIFICATION = verifiche_mod.SHELL_NON_E_UNA_VERIFICA


# Il registro delle verifiche vive in ``core/verifiche.py``. Stava qui dentro

# come ``VerificationTracker``: un dizionario ``comando -> (tentativi, codice)``
# che sapeva dire qual era il rosso piu' insistente e dimenticarli tutti insieme.
# Erano due limiti. L'identita' per stringa faceva di ``pytest x -q`` e
# ``python -m pytest x -q`` due verifiche diverse -- la seconda verde e la prima
# rossa per sempre -- e ``clear()`` cancellava l'intero registro, cosi' che
# dichiarare non pertinente **una** verifica ne faceva sparire anche altre.
#
# Il nome resta qui perche' e' quello che il ciclo e i test chiamano.
VerificationTracker = verifiche_mod.RegistroVerifiche


def _comando_riuscito(result: str) -> bool:
    """Il comando e' andato a buon fine? Come ``_esito_del_tool``, sulla busta.

    Prima: ``'"esito": "ok"' not in result[:200]``. Due modi di sbagliare, e
    tutti e due dipingono di rosso una tendina verde. Il campo ``esito`` viene
    dopo ``command`` e ``stdout`` nella busta di ``run_command``: con un
    comando lungo o un output che comincia subito, a 200 caratteri non ci si
    arriva e ogni comando riuscito veniva contato come fallito. E al contrario,
    un output che contiene ``"esito": "ok"`` per conto suo -- il log di un
    altro turno, un JSON di prova -- lo faceva passare per riuscito.
    """
    try:
        payload = json.loads(result)
    except (json.JSONDecodeError, TypeError):
        return '"esito": "ok"' in result[:200]
    if not isinstance(payload, dict):
        return True
    return payload.get("esito") == "ok"


def _in_corso(result: str) -> bool:
    """``run_command`` ha lasciato il comando in background?"""
    try:
        payload = json.loads(result)
    except (json.JSONDecodeError, TypeError):
        return False
    return isinstance(payload, dict) and payload.get("esito") == "IN CORSO"


def _riaperta(answer: str, rete: str) -> str:
    """Il motivo da mostrare sotto una risposta che non chiude il turno.

    Vuoto se il modello non ha scritto niente: senza testo non c'e' una
    risposta "finale" che l'utente possa aver frainteso.
    """
    return reti_mod.motivo_riapertura(rete) if (answer or "").strip() else ""


def _registra_il_detto(
    ui_messages: list[dict[str, Any]], reasoning: str, answer: str, riaperta: str = ""
) -> None:
    """Mette in cronologia quello che il modello ha detto, **se** ha detto qualcosa.

    I tre rami dei solleciti (coverage, ask, tool) lo accodavano senza guardare:
    quando il modello non produce ne' pensiero ne' risposta -- e succede, e' il
    caso stesso che fa scattare il sollecito -- la sessione si riempiva di
    messaggi ``assistant`` con contenuto vuoto. Al modello non arrivano
    (``build_api_messages`` scarta un assistant senza contenuto ne' tool call),
    ma restano nel file e nella UI, dove somigliano a risposte perdute.

    Il ramo del riepilogo la guardia ce l'aveva gia': questa funzione e' quella
    guardia, scritta una volta sola.
    """
    if reasoning or answer:
        record: dict[str, Any] = {
            "role": "assistant", "content": _wrap(reasoning, answer), "ts": time.time()
        }
        if riaperta:
            record["riaperta"] = riaperta
        ui_messages.append(record)


def _wrap(reasoning: str, answer: str) -> str:
    """Ricompone il messaggio salvato: pensiero fra tag + risposta.

    Il tag resta nel log della UI (serve a ridisegnare la tendina quando si
    ricarica una sessione) ma viene rimosso da ``build_api_messages`` prima di
    tornare al modello.
    """
    if reasoning and answer:
        return f"<think>{reasoning}</think>\n{answer}"
    if reasoning:
        return f"<think>{reasoning}</think>"
    return answer
