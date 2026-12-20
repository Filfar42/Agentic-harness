"""Quando la cronologia non sta piu' nella finestra: compattare o scartare.

La pressione sul contesto, il riassunto dei turni vecchi
(``compatta_cronologia``), la selezione proposta e lo scarto dei turni piu'
vecchi (``drop_oldest_turns``), che e' l'ultima difesa e non deve mai buttare
la richiesta in corso. Il ciclo li chiama da ``core/agent.py``, che li
ri-esporta: i test che sostituiscono ``agent.compatta_cronologia`` continuano
a colpire la chiamata vera, perche' il chiamante e' rimasto li'.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any

from .. import libreria
from .. import selezione as selezione_mod
from ..backend import PREFISSO_NOTA_HARNESS
from ..compaction import (
    CODA_DEFAULT,
    Compattazione,
    costruisci_riassunto,
    numera_aperti,
    render_messaggio,
    richieste_utente,
    taglio,
    trascrizione,
)
from ..config import HISTORY_COMPACT_THRESHOLD, Budgets
from ..evidenze import mostra_registro, nota_scritture, registro_tool
from ..textutils import estimate_messages_tokens, estimate_tokens
from .messaggi import build_api_messages


# Nota di misura (30/08/2026), per chi fosse tentato di metterci una cache.
#
# Un passo agentico esegue tre stime complete della richiesta: la pressione per
# la compattazione, quella per lo sfondamento, e il tetto di generazione. Su una
# cronologia da 241 messaggi con un prompt da 24.000 caratteri, ``build_api_
# messages`` costa **2,4 ms** e una stima dei token **0,3 ms**: circa 7 ms per
# passo, contro secondi di generazione. Memoizzarle vorrebbe dire una cache da
# invalidare a ogni messaggio aggiunto -- cioe' un difetto silenzioso in
# cambio di niente.
def context_pressure(
    api_messages: Sequence[dict], num_ctx: int, *, reserved_tokens: int = 0,
) -> float:
    if num_ctx <= 0:
        return 0.0
    return (estimate_messages_tokens(api_messages) + max(0, reserved_tokens)) / num_ctx


def compatta_cronologia(
    ui_messages: list[dict[str, Any]],
    *,
    backend: Any,
    params: Any,
    budgets: Budgets,
    strip_thinking: bool,
    soglia_coda: float = CODA_DEFAULT,
    finestra: int | None = None,
    schedario: Any = None,
    should_stop: Callable[[], bool] | None = None,
) -> Compattazione | None:
    """Riassume il tratto vecchio della cronologia e ne toglie la vista al modello.

    Non cancella niente: inserisce un messaggio di ruolo ``summary``, e
    ``build_api_messages`` riparte da li'. I messaggi precedenti restano in
    ``ui_messages`` -- quindi nella sessione salvata e nella chat -- perche' a
    dover risalire e' l'utente, mentre a doverlo ripagare ad ogni passo sarebbe
    il modello. Sono due esigenze diverse e non c'e' motivo di sacrificare la
    prima alla seconda.

    Ritorna ``None`` quando non c'e' niente da guadagnare o il riassunto non e'
    riuscito: in quel caso e' meglio un contesto pieno che una cronologia
    buttata via senza averla riassunta.
    """
    # La coda si misura sulla stessa finestra su cui e' scattata la soglia:
    # con il tetto assoluto attivo quella non e' ``num_ctx`` ma la finestra
    # efficace, e usare qui quella vera terrebbe una coda piu' grande della
    # soglia che ha appena fatto compattare -- cioe' compattare per niente.
    from ..compaction import limita_stato_attivo, riassunto_strutturato, stato_attivo

    if should_stop is not None and should_stop():
        return None
    num_ctx = int(finestra or 0) or int(getattr(params, "num_ctx", 0) or 0)
    if num_ctx <= 0:
        return None

    def costo(pezzo: Sequence[dict[str, Any]]) -> int:
        # ``compact_old_tools=False`` di proposito: il tratto che si sta
        # misurando e' la *coda*, cioe' esattamente la parte che il modello
        # riceve integrale. Misurarla compattata direbbe che ci sta comoda e
        # ne farebbe tenere troppa.
        return estimate_messages_tokens(
            build_api_messages(
                pezzo,
                system_prompt="",
                env_header=None,
                strip_thinking=strip_thinking,
                compact_old_tools=False,
                budgets=budgets,
            )
        )

    ultimo_riassunto = max(
        (i for i, m in enumerate(ui_messages) if m.get("role") == "summary"),
        default=-1,
    )
    # La UI conserva gli eventi originali. Il riassuntore vede soltanto il
    # tratto successivo al checkpoint, non tutta la cronologia dall'origine.
    inizio_attivo = ultimo_riassunto + 1
    cut_delta = taglio(
        ui_messages[inizio_attivo:],
        costo=costo,
        budget_coda=int(num_ctx * soglia_coda),
    )
    if not cut_delta:
        return None
    cut = inizio_attivo + cut_delta
    vecchi = ui_messages[inizio_attivo:cut]
    prima = costo(vecchi)
    # La specifica originale resta testuale anche al secondo checkpoint.
    richieste = richieste_utente(ui_messages[:cut])
    da_riassumere = list(vecchi)
    evidenze_precedenti = []
    stato_precedente = ""
    fonte_precedente = ""
    if ultimo_riassunto >= 0:
        precedente = ui_messages[ultimo_riassunto]
        evidenze_precedenti = precedente.get("evidenze") or []
        testo_precedente = str(precedente.get("content") or "")
        stato_precedente = stato_attivo(str(precedente.get("active_state", testo_precedente) or ""))
        percorso = precedente.get("archive_path")
        archiviato = False
        if schedario and isinstance(percorso, str):
            # Stesso criterio del recupero: un file dietro symlink/junction o
            # fuori dalla libreria non rende il checkpoint recuperabile.
            archiviato = any(v.percorso == percorso.replace("\\", "/")
                             for v in libreria.voci(schedario))
            if archiviato:
                fonte_precedente = percorso
        # Vecchie sessioni o archiviazione fallita: non perdere il solo
        # riassunto disponibile. Il fallback riassume quello, mai i raw vecchi.
        if not archiviato or not riassunto_strutturato(testo_precedente):
            da_riassumere.insert(0, precedente)
    trascritto = trascrizione(da_riassumere)
    if stato_precedente:
        trascritto = (
            "[STATO ATTIVO PRECEDENTE: confronta con i nuovi eventi]\n"
            + limita_stato_attivo(numera_aperti(stato_precedente), fonte_precedente)
            + "\n\n[NUOVI EVENTI]\n" + trascritto
        )
    trascritto = nota_scritture(evidenze_precedenti) + trascritto
    riassunto = costruisci_riassunto(
        trascritto,
        backend=backend,
        params=params,
        should_stop=should_stop,
    )
    if not riassunto or (should_stop is not None and should_stop()):
        # Senza riassunto non si compatta, nemmeno tenendo le richieste
        # dell'utente: resterebbe la specifica e sparirebbe tutto il lavoro
        # fatto per soddisfarla, che e' il modo peggiore di liberare contesto.
        # Se la finestra sfonda davvero interviene ``drop_oldest_turns``, che
        # almeno lo dichiara.
        return None

    # Archiviare **prima** di inserire il messaggio: se il disco rifiuta, la
    # compattazione avviene lo stesso (``archivia`` torna None e basta), ma il
    # riassunto non deve mai finire in cronologia credendo di essere al sicuro
    # su disco quando non c'e'.
    stato_completo = stato_attivo(stato_precedente, riassunto)
    archivio = riassunto
    if stato_completo:
        archivio += "\n\n<stato_attivo>\n" + stato_completo + "\n</stato_attivo>"
    if fonte_precedente:
        # Catena recuperabile anche quando uno stato eccedente il budget e'
        # stato abbreviato nel checkpoint precedente.
        archivio += f"\n[Stato precedente: read_file {fonte_precedente}]"
    voce = libreria.archivia(
        schedario, riassunto=archivio, richieste=richieste_utente(vecchi)
    ) if schedario else None
    stato = limita_stato_attivo(stato_completo, voce.percorso if voce else "")
    if stato != stato_completo and voce is None:
        # Senza un archivio vero non si puo' promettere di recuperare le
        # verifiche tagliate: conserviamo la vista precedente.
        return None

    registro = registro_tool(evidenze_precedenti, vecchi, num_ctx)
    testo = render_messaggio(riassunto, richieste, voce=voce, stato=stato)
    ui_messages.insert(
        cut,
        {
            "role": "summary",
            "content": testo,
            "replaced": cut - (ultimo_riassunto + 1),
            "source_start": inizio_attivo,
            "source_end": cut,
            "archive_path": voce.percorso if voce is not None else None,
            "active_state": stato,
            "evidenze": registro,
            "ts": time.time(),
        },
    )
    return Compattazione(
        messaggi_prima=cut_delta,
        messaggi_dopo=1,
        token_prima=prima,
        token_dopo=estimate_tokens(testo + mostra_registro(registro, ui_messages[cut + 1:])),
        riassunto=riassunto,
        richieste=richieste,
    )


def proponi_selezione(
    ui_messages: list[dict[str, Any]],
    *,
    budgets: Budgets,
    strip_thinking: bool,
    finestra: int,
    valutatore: Any = None,
    soglia_coda: float = CODA_DEFAULT,
    piano: str = "",
    pressione: Callable[[list[dict[str, Any]]], float] | None = None,
    max_caratteri_stato: int | None = None,
) -> tuple[int, selezione_mod.Selezione] | None:
    """Prepara una compattazione selettiva sullo stesso tratto del riassunto.

    Il tratto e' quello che ``compatta_cronologia`` riassumerebbe (stesso
    ``taglio``, stessa coda tenuta intera): le due strade si confrontano sullo
    stesso materiale. Non tocca ``ui_messages``: torna il punto d'inserimento e
    la selezione, e decide il chiamante se basta (``QUOTA_OBIETTIVO``).

    ``pressione`` (la pressione della vista costruita su una cronologia data)
    serve a non disturbare il valutatore quando e' inutile: prima si prova il
    tetto -- tutte le chiamate candidate tolte, il massimo che qualunque
    valutatore potrebbe fare -- e se nemmeno quello scende sotto la quota si
    torna None subito. Nel replay delle 54 sessioni era il caso di meta' delle
    compattazioni a 32k: domande a Laya che non avrebbero evitato niente.
    """
    if finestra <= 0:
        return None

    def costo(pezzo: Sequence[dict[str, Any]]) -> int:
        return estimate_messages_tokens(
            build_api_messages(
                pezzo, system_prompt="", env_header=None, strip_thinking=strip_thinking,
                compact_old_tools=False, budgets=budgets,
            )
        )

    ultimo_riassunto = max(
        (i for i, m in enumerate(ui_messages) if m.get("role") == "summary"), default=-1,
    )
    inizio = ultimo_riassunto + 1
    delta = taglio(ui_messages[inizio:], costo=costo, budget_coda=int(finestra * soglia_coda))
    if not delta:
        return None
    fine = inizio + delta
    if pressione is not None:
        tetto = selezione_mod.record_tutto_via(ui_messages, inizio, fine)
        if not tetto["decisioni"]:
            return None
        prova = list(ui_messages)
        prova.insert(fine, tetto)
        if pressione(prova) > selezione_mod.QUOTA_OBIETTIVO:
            return None
    # fast-jev usa come obiettivo le ultime tre richieste dell'utente.
    obiettivo = "\n".join(richieste_utente(ui_messages)[-3:])
    sel = selezione_mod.seleziona(
        ui_messages, inizio, fine, obiettivo=obiettivo, piano=piano, valutatore=valutatore,
        max_caratteri_stato=max_caratteri_stato or selezione_mod.MAX_CARATTERI_STATO,
    )
    if not sel.record["decisioni"]:
        return None
    sel.record["descrizione"] = selezione_mod.descrivi(sel)
    return fine, sel


# Di quanto scendere sotto la soglia quando si buttano turni: senza margine si
# tornava esattamente alla parete, il passo dopo la superava di nuovo e si
# buttava un altro turno. Ogni scarto sposta l'inizio della cronologia, cioe'
# il server ricalcola tutto il prompt: a finestra piena, a ogni passo.
MARGINE_SCARTO = 0.10


def drop_oldest_turns(
    api_messages: list[dict],
    num_ctx: int,
    soglia: float = HISTORY_COMPACT_THRESHOLD,
    *,
    reserved_tokens: int = 0,
    fattore: float = 1.0,
    richiesta: str | None = None,
) -> list[dict]:
    """Sliding window: elimina i turni piu' vecchi mantenendo system + coda.

    ``richiesta`` e' il testo della richiesta del turno in corso: lo scarto
    non va oltre l'ultimo messaggio ``user`` con quel testo. L'ancora qui sotto
    e' il **primo** ``user`` della vista -- in una chat lunga quello di ore
    prima, o il riassunto -- e la richiesta corrente, che sta in mezzo, veniva
    scartata come un gruppo qualunque: il modello continuava a lavorare senza
    piu' sapere cosa gli era stato chiesto. Nella vista API i solleciti
    nascosti sono ``user`` come la richiesta, per questo si confronta il testo
    e non il ruolo. Se fermarsi li' non basta a rientrare, ci pensa il tetto
    della finestra (``finestra_piena``): meglio un turno fermato che dice
    perche' di uno che prosegue senza il compito.

    Rimuove sempre gruppi completi (assistant + relativi tool) per non lasciare
    ``tool_call_id`` orfani, che fanno fallire il template di chat.

    Lineare, non quadratica. Prima ogni ``pop(0)`` ricalcolava la pressione
    sull'**intera** lista: misurato, 80 ms su 800 messaggi, con il costo per
    messaggio che cresce con la dimensione -- cioe' proprio quando questa
    funzione serve, che e' quando la cronologia e' enorme. Qui il costo di ogni
    messaggio si calcola una volta sola e si sottrae.
    """
    head = [m for m in api_messages if m.get("role") == "system"]
    body = [m for m in api_messages if m.get("role") != "system"]

    # L'ancora: il primo messaggio della cronologia visibile al modello, se e'
    # dell'utente. E' la richiesta che ha aperto la conversazione o il
    # riassunto che la porta con se' (``render_messaggio`` ci scrive le
    # richieste dell'utente). Buttarla lasciava il modello a lavorare su una
    # coda di tool senza sapere piu' per chi: la prima cosa che usciva dalla
    # finestra era proprio il compito.
    ancora = body[:1] if body and body[0].get("role") == "user" else []
    resto = body[len(ancora):]

    scala = max(1.0, fattore)
    costi = [estimate_messages_tokens([m]) * scala for m in resto]
    totale = (
        (estimate_messages_tokens(head) + estimate_messages_tokens(ancora)
         + max(0, reserved_tokens)) * scala
        + sum(costi)
    )
    tetto = num_ctx * soglia
    obiettivo = num_ctx * max(0.0, soglia - MARGINE_SCARTO)
    limite = len(resto)
    if richiesta:
        for k in range(len(resto) - 1, -1, -1):
            if resto[k].get("role") == "user" and resto[k].get("content") == richiesta:
                limite = k
                break
    i = 0
    if totale > tetto:
        while i < limite and totale > obiettivo and len(resto) - i > 2:
            totale -= costi[i]
            i += 1
            # I risultati seguono la chiamata che li ha chiesti: un ``tool``
            # senza l'``assistant`` che lo precede e' un messaggio che il
            # backend rifiuta.
            while i < len(resto) and resto[i].get("role") == "tool":
                totale -= costi[i]
                i += 1
    if not i:
        return head + body

    # La nota sta dopo l'ancora e con ruolo 'user', non in testa come
    # 'system': ``messaggi_per_il_filo`` fonde i system iniziali nel prompt di
    # sistema, e una frase in piu' li' cambia il prefisso dal primo messaggio.
    nota = {
        "role": "user",
        "content": (
            f"{PREFISSO_NOTA_HARNESS} i turni piu' vecchi di questa conversazione "
            "sono stati rimossi dal contesto per rientrare nella finestra. Se ti "
            "serve un'informazione precedente, rileggila dal disco con read_file."
        ),
    }
    return head + ancora + [nota] + resto[i:]
