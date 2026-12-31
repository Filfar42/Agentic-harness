"""Dalla cronologia della UI ai messaggi della richiesta al modello.

``build_api_messages`` e' la funzione che decide cosa il modello vede ad ogni
passo: risultati integrali o compattati, argomenti pesanti potati, copie
superate tolte. E' anche la funzione che deve restare deterministica per il
prefisso in cache del server del modello: sta da sola perche' una modifica
qui si misura con la sonda del prefisso, non col resto del ciclo.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..config import Budgets
from ..evidenze import mostra_registro
from ..context import compact_result
from ..jsonsafe import JsonBoundaryError, loads_object
from ..textutils import estimate_tokens, estrai_think, strip_think
from ..strumenti import immagini as immagini_mod
from ..strumenti.argomenti import normalizza_argomenti
from ..strumenti.nomi import ASK_USER_TOOL


# ---------------------------------------------------------------------------
# Costruzione del contesto
# ---------------------------------------------------------------------------


def _compact_tool_result(
    raw: str, *, full: bool, budgets: Budgets | None = None
) -> str:
    """Riduce i corpi conservando esiti, JSON e riferimenti recuperabili."""
    return compact_result(raw, full=full, budgets=budgets or Budgets())


# Argomenti che contengono il *corpo* di qualcosa, non un riferimento. Sono
# l'unica parte di una tool call che vale la pena potare: filepath, command e
# pattern costano decine di token e servono a capire cosa e' successo, mentre
# `content` di un write_file puo' valerne diecimila e, a chiamata eseguita, e'
# una copia di un file che sta sul disco.
_ARGOMENTI_PESANTI = {
    "write_file": ("content",),
    "edit_file": ("old_string", "new_string"),
    "edit_files": ("old_string", "new_string"),
    # Gli script inline (``python3 - <<'EOF' ... EOF``): nei log del 25/09 il
    # 34,9% degli argomenti inviati era ``run_command.command``, la voce piu'
    # grossa dopo i corpi dei file -- e la potatura non la toccava. Si tiene la
    # prima riga, che dice *cosa* e' stato lanciato; il resto e' gia' eseguito
    # e il suo esito sta nel risultato.
    "run_command": ("command",),
    # Il programma di ``script``: come uno script inline di run_command.
    "script": ("code",),
}
# Sotto questa lunghezza un corpo non si pota: il risparmio non ripaga la
# riscrittura del messaggio, che fa divergere il prefisso.
MIN_CORPO_DA_POTARE = 400


def _corpi(
    nome: str, args: dict[str, Any], chiavi: tuple[str, ...]
) -> list[tuple[dict[str, Any], str]]:
    """Dove stanno i corpi: negli argomenti, o in ogni voce di ``edits``."""
    voci = args.get("edits") if nome == "edit_files" else [args]
    return [(v, k) for v in (voci if isinstance(voci, list) else ())
            if isinstance(v, dict) for k in chiavi]


def _prune_tool_call(call: dict[str, Any]) -> dict[str, Any]:
    """Toglie il corpo da una tool call gia' eseguita e ormai vecchia.

    E' la voce di gran lunga piu' grossa del contesto e nessuno la guardava:
    su una sessione reale di questo progetto, 33.312 token su 42.126 inviati
    erano il contenuto dei file dentro gli argomenti di ``write_file``. La
    compattazione dei risultati non li toccava, perche' vivono nel messaggio
    *assistant*, non in quello *tool*.

    Toglierli non perde informazione: il file e' stato scritto, sta sul disco,
    e ``read_file`` lo rilegge quando serve. Tenerlo in cronologia significa
    pagare due volte lo stesso testo per il resto della conversazione.
    """
    fn = call.get("function") or {}
    nome = str(fn.get("name") or "")
    chiavi = _ARGOMENTI_PESANTI.get(nome)
    if not chiavi:
        return call
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except json.JSONDecodeError:
        return call
    if not isinstance(args, dict):
        return call

    potato = False
    for voce, chiave in _corpi(nome, args, chiavi):
        corpo = voce.get(chiave)
        if not isinstance(corpo, str) or len(corpo) < MIN_CORPO_DA_POTARE:
            # Sotto la soglia il risparmio non ripaga la riscrittura del
            # messaggio, che fa divergere il prefisso e costa un prompt eval.
            continue
        righe = corpo.count("\n") + 1
        if nome in ("run_command", "script"):
            prima = corpo.split("\n", 1)[0][:160]
            voce[chiave] = (
                f"{prima} <omesso: script di {righe} righe, {len(corpo)} caratteri, "
                "gia' eseguito: l'esito e' nel risultato di questa chiamata.>"
            )
        else:
            voce[chiave] = (
                f"<omesso: {righe} righe, {len(corpo)} caratteri di una modifica "
                "eseguita. read_files restituisce la versione attuale del file, "
                "che puo' differire da questo contenuto storico.>"
            )
        potato = True

    if not potato:
        return call
    return {
        **call,
        "function": {**fn, "arguments": json.dumps(args, ensure_ascii=False)},
    }


def _costo_argomenti_pesanti(call: dict[str, Any]) -> int:
    """Token dei corpi che ``_prune_tool_call`` toglierebbe da questa chiamata."""
    fn = call.get("function") or {}
    nome = str(fn.get("name") or "")
    chiavi = _ARGOMENTI_PESANTI.get(nome)
    if not chiavi:
        return 0
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except (json.JSONDecodeError, TypeError):
        return 0
    if not isinstance(args, dict):
        return 0
    return sum(
        estimate_tokens(corpo)
        for corpo in (voce.get(k) for voce, k in _corpi(nome, args, chiavi))
        if isinstance(corpo, str) and len(corpo) >= MIN_CORPO_DA_POTARE
    )


def risultati_integrali(
    ui_messages: Sequence[dict[str, Any]],
    tool_positions: Sequence[int],
    budgets: Budgets,
) -> set[int]:
    """Quali risultati di tool restano integrali, con isteresi.

    La finestra "ultimi N integrali" scorreva di un risultato a ogni passo:
    a ogni passo il risultato che ne usciva veniva compattato, cioe' si
    riscriveva un messaggio a N risultati dalla fine, e il server doveva
    ricalcolare da li' in poi -- anche gli N risultati che aveva gia' in cache.
    Misurato con ``scripts/sonda_prefisso.py`` su una sessione sintetica da 40
    passi con le proporzioni dei tool del 23/08/2026: 245.000 token ricalcolati
    su 490.000 inviati, mediana 5.700 per passo, senza che nulla fosse cambiato
    in quei messaggi.

    Qui il confine fra compattati e integrali si sposta **a scatti**: resta
    fermo finche' la zona integrale sta nella quota di token
    (``budgets.tool_result_full_tokens``, la stessa da cui ``budgets_for``
    ricava N), e quando la sfora salta in un colpo solo agli ultimi N. Il
    prefisso diverge una volta per scatto invece che a ogni passo.

    L'invariante di ``budgets_for`` regge: al momento dell'invio la zona
    integrale o sta nella quota, o contiene esattamente N risultati -- che per
    costruzione ci stanno. Nel costo entrano anche i corpi di ``write_file`` /
    ``edit_file`` che la potatura toglierebbe dal messaggio assistant: seguono
    la stessa finestra, e contarli zero terrebbe integrali dieci scritture da
    diecimila caratteri perche' i loro risultati sono ``{"status": "ok"}``.

    Pura funzione della cronologia: ricostruita a ogni passo dal primo
    risultato, da' lo stesso confine che aveva dato al passo prima.
    """
    return zona_integrale(ui_messages, tool_positions, budgets)[0]


def zona_integrale(
    ui_messages: Sequence[dict[str, Any]],
    tool_positions: Sequence[int],
    budgets: Budgets,
) -> tuple[set[int], int]:
    """``risultati_integrali`` piu' la posizione dell'ultimo scatto.

    Lo scatto e' l'indice (in ``ui_messages``) del risultato che ha fatto
    saltare il confine l'ultima volta, -1 se non e' mai saltato. Tutto cio' che
    si decide "allo scatto" -- le copie superate, A7b -- si decide guardando
    la cronologia fino a li': fra uno scatto e l'altro la vista non cambia.
    """
    finestra = max(1, int(budgets.tool_result_full_window))
    quota = int(getattr(budgets, "tool_result_full_tokens", 0) or 0)
    if quota <= 0:
        zona = tool_positions[-finestra:]
        scatto = zona[0] if len(tool_positions) > finestra and zona else -1
        return set(zona), scatto
    pesanti: dict[str, int] = {}
    for msg in ui_messages:
        if msg.get("role") == "assistant":
            for call in msg.get("tool_calls") or []:
                costo = _costo_argomenti_pesanti(call)
                if costo:
                    pesanti[str(call.get("id") or "")] = costo
    operazioni = _operazioni_sui_file(ui_messages)
    confine = 0
    zona = 0
    scatto = -1
    costi: dict[int, int] = {}
    # Letture tenute integrali oltre il confine: l'ultima copia viva di un
    # file sopravvive allo scatto se ci sta (vedi ``_letture_vive``).
    tenute: list[int] = []
    for j, pos in enumerate(tool_positions):
        msg = ui_messages[pos]
        costo = estimate_tokens(
            _compact_tool_result(str(msg.get("content", "")), full=True, budgets=budgets)
        ) + pesanti.get(str(msg.get("tool_call_id") or ""), 0)
        costi[pos] = costo
        zona += costo
        if j - confine + 1 + len(tenute) > finestra and zona > quota:
            nuovo = j - finestra + 1
            base = tool_positions[nuovo:j + 1]
            candidati = [*tenute, *tool_positions[confine:nuovo]]
            zona = sum(costi[p] for p in base)
            tenute = []
            spazio = int(quota * QUOTA_LETTURE_TENUTE) - zona
            for p in _letture_vive(candidati, operazioni, fino_a=pos):
                if costi[p] <= spazio:
                    tenute.append(p)
                    spazio -= costi[p]
                    zona += costi[p]
            confine = nuovo
            scatto = pos
    return set(tenute) | set(tool_positions[confine:]), scatto


# Quanta parte della quota integrale possono riempire, dopo uno scatto, gli
# ultimi N risultati piu' le letture vive tenute oltre il confine. Sotto 1 per
# non ritrovarsi oltre la quota al risultato successivo, cioe' a uno scatto per
# passo -- il ricalcolo del KV cache che l'isteresi esiste per evitare.
QUOTA_LETTURE_TENUTE = 0.75


def _letture_nuove(nome: str, args: dict[str, Any], contenuto: str) -> list[dict[str, Any]]:
    """Le voci di una lettura che portano davvero il file nel contesto: un
    ``invariato`` rinvia a una copia precedente e non la sostituisce."""
    if nome == "read_file":
        return [] if '"invariato"' in contenuto else [args]
    voci = normalizza_argomenti(nome, args).get("files")
    voci = voci if isinstance(voci, list) else []
    if '"invariato"' in contenuto or '"error"' in contenuto:
        try:
            esiti = json.loads(contenuto).get("files") or []
        except (ValueError, AttributeError):
            esiti = []
        if len(esiti) == len(voci):
            voci = [v for v, e in zip(voci, esiti, strict=True) if isinstance(e, dict)
                    and e.get("status") != "invariato" and "error" not in e]
    return [v for v in voci if isinstance(v, dict)]


def _operazioni_sui_file(
    ui_messages: Sequence[dict[str, Any]],
) -> dict[int, tuple[str, frozenset[str]]]:
    """Per posizione del risultato: ``("lettura" | "scrittura", file)``.

    Solo le operazioni riuscite. Una lettura che risponde ``invariato`` rinvia
    a una copia precedente e non e' una copia a sua volta; una lettura parziale
    conta come lettura del file (e' quella che il modello sta guardando).
    """
    chiamate: dict[str, tuple[str, dict[str, Any]]] = {}
    for msg in ui_messages:
        if msg.get("role") != "assistant":
            continue
        for call in msg.get("tool_calls") or []:
            fn = call.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except (TypeError, ValueError):
                continue
            if isinstance(args, dict):
                chiamate[str(call.get("id") or "")] = (str(fn.get("name") or ""), args)

    def norm(fp: Any) -> str:
        return str(fp or "").replace("\\", "/").lstrip("./")

    esito: dict[int, tuple[str, frozenset[str]]] = {}
    for pos, msg in enumerate(ui_messages):
        if msg.get("role") != "tool" or msg.get("ok") is False:
            continue
        nome, args = chiamate.get(str(msg.get("tool_call_id") or ""), ("", {}))
        contenuto = str(msg.get("content") or "")
        if nome in ("read_file", "read_files"):
            voci = _letture_nuove(nome, args, contenuto)
            file = frozenset(norm(v.get("filepath")) for v in voci if v.get("filepath"))
            if file:
                esito[pos] = ("lettura", file)
        elif nome in ("write_file", "edit_file", "edit_files") and _esito_del_tool(contenuto):
            voci = normalizza_argomenti(nome, args).get("edits") if nome == "edit_files" else [args]
            file = frozenset(
                norm(v.get("filepath")) for v in voci or [] if isinstance(v, dict)
                and v.get("filepath")
            )
            if file:
                esito[pos] = ("scrittura", file)
    return esito


def _letture_vive(
    candidati: Sequence[int],
    operazioni: dict[int, tuple[str, frozenset[str]]],
    *,
    fino_a: int,
) -> list[int]:
    """Le letture fra ``candidati`` ancora uguali al disco, dalla piu' recente.

    E' la memoria di lavoro del modello: il codice che sta correggendo. Con la
    sola finestra "ultimi N risultati" un file letto quattro chiamate fa usciva
    dal prompt anche se nessuno l'aveva toccato, e il modello lo rileggeva --
    nella sessione glimmer del 19/12/2026 il 91% delle righe rilette non era
    piu' visibile, e il monitor chiudeva il turno per stallo. Una lettura e'
    viva se, fino a ``fino_a``, almeno uno dei suoi file non e' stato ne'
    riscritto ne' riletto dopo di lei.
    """
    ultimo: dict[str, tuple[int, str]] = {}
    for pos in sorted(operazioni):
        if pos > fino_a:
            break
        tipo, file = operazioni[pos]
        for fp in file:
            ultimo[fp] = (pos, tipo)
    vive = [
        p for p in candidati
        if p in operazioni and operazioni[p][0] == "lettura"
        and any(ultimo.get(fp) == (p, "lettura") for fp in operazioni[p][1])
    ]
    return sorted(vive, reverse=True)


def copie_superate(
    ui_messages: Sequence[dict[str, Any]],
    zona: set[int],
    fino_a: int,
) -> set[int]:
    """Le letture integrali rese vecchie da un evento successivo, fino allo scatto (A7b).

    Una ``read_file`` nella zona integrale e' superata se, dopo di lei e non
    oltre ``fino_a``, lo stesso file e' stato riletto per intero o scritto con
    successo: il suo contenuto non e' piu' quello del disco, e tenerlo
    integrale costa token e confonde (nel replay delle 54 sessioni erano il
    5% dei token inviati). Solo fino allo scatto, e non a ogni passo: compattare
    un messaggio a meta' cronologia fa ricalcolare il prefisso da li', e allo
    scatto il prefisso diverge gia' al confine -- piu' indietro -- quindi la
    compattazione e' gratis. Fra uno scatto e l'altro la vista resta ferma.
    """
    if fino_a < 0 or not zona:
        return set()
    esiti = {str(m.get("tool_call_id") or ""): (i, m) for i, m in enumerate(ui_messages)
             if m.get("role") == "tool"}
    # Per esito: i file con la loro lettura intera o parziale. Una lettura di
    # piu' file e' superata solo quando lo sono tutti: si compatta il messaggio.
    letture: dict[int, list[tuple[str, bool]]] = {}
    eventi: list[tuple[int, str, bool]] = []  # (pos esito, file, sostituisce tutto)
    for m in ui_messages:
        if m.get("role") != "assistant":
            continue
        for call in m.get("tool_calls") or []:
            fn = call.get("function") or {}
            nome = str(fn.get("name") or "")
            if nome not in ("read_file", "read_files", "write_file", "edit_file", "edit_files"):
                continue
            trovato = esiti.get(str(call.get("id") or ""))
            if trovato is None:
                continue
            pos, esito = trovato
            contenuto = str(esito.get("content") or "")
            if esito.get("ok") is False or not _esito_del_tool(contenuto):
                continue
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except (TypeError, ValueError):
                continue
            if not isinstance(args, dict):
                continue
            lettura = nome.startswith("read_")
            if lettura:
                voci = _letture_nuove(nome, args, contenuto)
            elif nome == "edit_files":
                voci = normalizza_argomenti(nome, args).get("edits") or []
            else:
                voci = [args]
            for voce in voci:
                if not isinstance(voce, dict) or not voce.get("filepath"):
                    continue
                fp = str(voce["filepath"]).replace("\\", "/").lstrip("./")
                intera = not (voce.get("start_line") or voce.get("end_line"))
                eventi.append((pos, fp, intera or not lettura))
                if lettura and pos in zona:
                    letture.setdefault(pos, []).append((fp, intera))
    superate: set[int] = set()
    for pos, file in letture.items():
        if all(
            # Una lettura parziale dopo non supera una lettura intera prima.
            any(pos < pos_e <= fino_a and fp_e == fp and (tutto or not intera)
                for pos_e, fp_e, tutto in eventi)
            for fp, intera in file
        ):
            superate.add(pos)
    return superate


# Immagini aperte dai tool: se ne tengono fra 4 e 7. Un tetto fisso a 4
# toglierebbe la piu' vecchia a ogni immagine nuova, cioe' riscriverebbe un
# messaggio in mezzo alla cronologia (e il KV cache) ogni volta; a blocchi
# succede una volta ogni quattro.
IMMAGINI_DEI_TOOL = 4


def _immagini_dei_tool(
    ui_messages: Sequence[dict[str, Any]], posizioni: Sequence[int],
    base: str | Path | None,
) -> dict[int, list[str]]:
    """Le immagini da allegare a ogni risultato di tool ancora integrale.

    Un risultato con piu' immagini le porta tutte o nessuna: il suo testo le
    dichiara allegate insieme.
    """
    if base is None:
        return {}
    citate = [
        (pos, rif) for pos in posizioni for rif in immagini_mod.riferimenti(ui_messages[pos])
    ]
    fuori = max(0, len(citate) // IMMAGINI_DEI_TOOL - 1) * IMMAGINI_DEI_TOOL
    escluse = {pos for pos, _ in citate[:fuori]} - {pos for pos, _ in citate[fuori:]}
    esito: dict[int, list[str]] = {}
    for pos, rif in citate:
        if pos in escluse:
            continue
        immagine = immagini_mod.carica(base, rif)
        if immagine:
            esito.setdefault(pos, []).append(immagine)
    return esito


def build_api_messages(
    ui_messages: Sequence[dict[str, Any]],
    *,
    system_prompt: str,
    env_header: str | None,
    strip_thinking: bool = True,
    compact_old_tools: bool = True,
    images: list[str] | None = None,
    budgets: Budgets | None = None,
    plan_block: str = "",
    preview_block: str = "",
    notes_block: str = "",
    skills_block: str = "",
    progetto_block: str = "",
    wiki_state_block: str = "",
    delega_block: str = "",
    verifiche_block: str = "",
    avanzamento_block: str = "",
    nota_comunicazione: bool = True,
    rendi_pensiero: bool = False,
    immagini_da: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Costruisce l'array da inviare al modello a partire dal log della UI.

    Ordine dei blocchi scelto per massimizzare il riuso del KV cache:
    ``[system statico] [environment] [cronologia append-only]``.
    I primi due blocchi sono byte-identici fra un passo e l'altro, quindi il
    prefisso e' riutilizzabile e il prompt eval si riduce ai soli token nuovi.

    ``images`` (base64, per i modelli multimodali) viene agganciato all'ultimo
    messaggio **visibile** dell'utente: i solleciti che l'harness accoda sono
    nascosti e non devono portarsi dietro le immagini, o l'agente le rivedrebbe
    ad ogni passo come se fossero nuove.

    ``rendi_pensiero`` rimette nel campo ``reasoning_content`` il ragionamento
    dei passi del turno in corso, cioe' dopo l'ultimo messaggio visibile
    dell'utente. Quello dei turni gia' chiusi resta fuori.

    ``immagini_da`` e' il workspace da cui allegare le immagini aperte dai tool
    (vedi ``core/strumenti/immagini.py``); ``None`` se il modello non le vede.
    """
    budgets = budgets or Budgets()
    api: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    if env_header:
        api.append({"role": "system", "content": env_header})
    last_visible_user = -1

    # Se la cronologia e' stata compattata, il modello riparte dall'ultimo
    # riassunto. La UI invece li tiene tutti i messaggi: la compattazione serve
    # a non far pagare al modello ad ogni passo un contesto che non gli serve
    # piu', non a cancellare la conversazione all'utente. ``ui_messages`` resta
    # append-only, che e' il motivo per cui una sessione salvata si puo' ancora
    # rileggere per intero.
    inizio = 0
    for i, msg in enumerate(ui_messages):
        if msg.get("role") == "summary":
            inizio = i
    ui_messages = ui_messages[inizio:]

    # Indice del "recente": gli ultimi N risultati di tool restano integrali.
    # N cresce con la finestra, e non solo per tenere piu' roba: compattare un
    # risultato **riscrive un messaggio in mezzo alla cronologia**, quindi il
    # prefisso diverge da quello del passo precedente e il KV cache va
    # ricalcolato da li' in avanti. Su una finestra stretta il baratto conviene
    # lo stesso; su una larga si pagherebbe un prompt eval per risparmiare
    # token che non mancavano a nessuno.
    tool_positions = [i for i, m in enumerate(ui_messages) if m.get("role") == "tool"]
    if compact_old_tools:
        recent_tools, scatto = zona_integrale(ui_messages, tool_positions, budgets)
        # A7b: le copie superate escono dalla zona integrale nello stesso scatto.
        recent_tools -= copie_superate(ui_messages, recent_tools, scatto)
    else:
        recent_tools = set(tool_positions)

    # Gli id delle chiamate ancora "recenti". La potatura degli argomenti segue
    # la stessa finestra dei risultati, e non e' una comodita': se si potasse
    # l'argomento di una chiamata il cui risultato e' ancora integrale, il
    # modello si troverebbe davanti l'esito completo di un'azione di cui non
    # vede piu' la richiesta -- il modo migliore per fargli rifare il lavoro.
    recent_call_ids = {
        str(ui_messages[i].get("tool_call_id") or "") for i in recent_tools
    }
    successful_call_ids = {
        str(message.get("tool_call_id") or "")
        for message in ui_messages
        if message.get("role") == "tool" and message.get("ok") is not False
        and _esito_del_tool(str(message.get("content") or ""))
        # Uno script finito con exit != 0 non e' "eseguito e chiuso": e' la
        # cosa da correggere, e il modello deve poterlo rileggere intero.
        and not (message.get("name") == "run_command"
                 and '"esito": "FALLITO"' in str(message.get("content") or ""))
    }
    invalid_json_ids: set[str] = set()
    for message in ui_messages:
        if message.get("role") == "tool" and message.get("ok") is False:
            try:
                failure = loads_object(message.get("content", ""))
            except JsonBoundaryError:
                continue
            if failure.get("error_code") == "invalid_json":
                invalid_json_ids.add(str(message.get("tool_call_id") or ""))

    inizio_turno = max(
        (i for i, m in enumerate(ui_messages)
         if m.get("role") == "user" and not m.get("hidden")), default=0,
    )
    da_allegare = _immagini_dei_tool(ui_messages, sorted(recent_tools), immagini_da)

    for idx, msg in enumerate(ui_messages):
        role = msg.get("role")

        if role == "user":
            api.append({"role": "user", "content": msg.get("content", "")})
            if images and not msg.get("hidden"):
                last_visible_user = len(api) - 1

        elif role == "summary":
            # Ruolo 'user' e non 'system': ``to_ollama_messages`` fonde i
            # blocchi di sistema in testa, e un riassunto che finisce nel
            # prefisso lo fa divergere ad ogni compattazione -- proprio la
            # spesa che la compattazione doveva evitare.
            testo = msg.get("content", "")
            if msg.get("evidenze"):
                testo += mostra_registro(msg["evidenze"], ui_messages[idx + 1:])
            api.append({"role": "user", "content": testo})

        elif role == "assistant":
            content = msg.get("content") or ""
            if strip_thinking:
                content = strip_think(content)
            entry: dict[str, Any] = {"role": "assistant", "content": content}
            if msg.get("tool_calls"):
                entry["tool_calls"] = [
                    call
                    if not compact_old_tools
                    or str(call.get("id") or "") in recent_call_ids
                    or str(call.get("id") or "") not in successful_call_ids
                    else _prune_tool_call(call)
                    for call in msg["tool_calls"]
                ]
                # Ollama requires decoded objects even in historical calls.
                # An invalid attempt gets an inert placeholder only in this
                # API view; its exact input and failure remain in the tool result
                # and original UI log. It has never been executed.
                entry["tool_calls"] = [
                    {**call, "function": {**call["function"], "arguments": "{}"}}
                    if str(call.get("id") or "") in invalid_json_ids else call
                    for call in entry["tool_calls"]
                ]
            if rendi_pensiero and strip_thinking and idx > inizio_turno:
                pensiero = estrai_think(msg.get("content") or "")
                if pensiero:
                    entry["reasoning_content"] = pensiero
            # Un assistant senza contenuto ne' tool call non aggiunge nulla.
            # Con il ragionamento reso si': un passo tagliato dal tetto dei
            # token ha solo quello, ed e' il lavoro che andrebbe rifatto.
            if entry["content"] or entry.get("tool_calls") or entry.get("reasoning_content"):
                api.append(entry)

        elif role == "tool":
            contenuto = str(msg.get("content", ""))
            allegate = da_allegare.get(idx, [])
            if not allegate and immagini_mod.ALLEGATA in contenuto and (
                msg.get("name") in immagini_mod.TOOL_CON_IMMAGINI
            ):
                contenuto = contenuto.replace(
                    immagini_mod.ALLEGATA, immagini_mod.NON_ALLEGATA
                )
            api.append(
                {
                    "role": "tool",
                    "tool_call_id": msg.get("tool_call_id", ""),
                    "name": msg.get("name", ""),
                    # Una risposta umana e' un requisito, anche quando viaggia
                    # come risultato di ask_user_question. Non la riduciamo
                    # insieme ai log dei tool quando diventa meno recente.
                    "content": contenuto
                    if msg.get("answered") and msg.get("name") == ASK_USER_TOOL
                    else _compact_tool_result(
                        contenuto,
                        full=idx in recent_tools,
                        budgets=budgets,
                    ),
                    **({"images": allegate} if allegate else {}),
                }
            )

        # 'pending_question' e' un record puramente visuale: esiste finche'
        # l'utente non risponde, poi resume_with_answer lo converte in un
        # normale messaggio 'tool'. Non deve mai raggiungere il modello.

    if images and last_visible_user >= 0:
        api[last_visible_user]["images"] = list(images)

    # Il modello vede gia' il testo prodotto nei passi precedenti, ma in una
    # cronologia agentica e' separato dall'ultima posizione da risultati di
    # tool e solleciti nascosti. Qwen tende allora a trattarlo come materiale
    # da riassumere di nuovo. Questa nota non duplica il contenuto: rende
    # esplicito, nel punto piu' recente del prompt, che quelle risposte sono un
    # registro di comunicazione e non una bozza da parafrasare.
    # ``nota_comunicazione=False`` la toglie a chi non chiede un altro passo di
    # lavoro: la memoria del progetto a fine turno, dove "se chiudi, aggiungi
    # solo i residui nuovi" parlerebbe di un'altra risposta.
    gia_comunicato = False
    for msg in reversed(ui_messages if nota_comunicazione else ()):
        if msg.get("role") == "user" and not msg.get("hidden"):
            break
        if msg.get("role") == "assistant" and strip_think(
            str(msg.get("content") or "")
        ).strip():
            gia_comunicato = True
            break

    # Il piano va **in coda**, dopo tutta la cronologia, e con ruolo 'user'.
    # Le due scelte hanno la stessa ragione: non toccare il prefisso. Il
    # prefisso (system + environment) e' byte-identico fra un passo e l'altro
    # ed e' cio' che rende riusabile il KV cache di Ollama; il piano invece
    # cambia proprio mentre il modello lavora. Con ruolo 'system' finirebbe
    # comunque in testa, perche' ``to_ollama_messages`` fonde tutti i blocchi
    # di sistema in uno solo davanti -- e ogni 'complete' costerebbe un prompt
    # eval completo per aggiornare tre parole.
    coda = [
        blocco
        # La memoria del progetto sta **prima** del foglio della chat: dal piu'
        # vecchio e stabile al piu' fresco, e il piu' fresco resta attaccato
        # al piano, che e' l'ultima cosa che il modello legge prima di agire.
        for blocco in (
            skills_block,
            preview_block,
            # Lo stato della wiki -- indice e coda del log -- sta qui e non nel
            # prompt di sistema: cambia a ogni ingest, e in testa invalidava il
            # prefisso proprio nell'operazione per cui la modalita' wiki
            # esiste. Prima della memoria del progetto perche' e' piu' volatile.
            wiki_state_block,
            progetto_block,
            notes_block,
            # Le verifiche rosse subito prima del piano: e' il cammino critico,
            # e in coda -- l'ultima cosa letta -- non si perde in mezzo alla
            # cronologia ne' dentro un riassunto (vedi ``render_verifiche_aperte``).
            verifiche_block,
            plan_block,
            # Il promemoria di batch dopo il piano: e' un suggerimento sulla
            # forma della prossima mossa, non sullo stato del lavoro.
            avanzamento_block,
            # Ultimo perche' e' l'unico che il figlio della delega ha: per lui
            # e' quello che il piano e' per il padre, cioe' l'ultima cosa che
            # legge prima di muoversi. Sul padre e' sempre vuoto.
            delega_block,
            (
                "<comunicazione_turno>\n"
                "Hai gia' mostrato testo all'utente in questo turno. Le "
                "risposte assistant precedenti sono il registro di cio' che "
                "e' gia' stato detto: non ripeterle e non parafrasarle. Se il "
                "lavoro continua, preferisci la sola tool call; se chiudi, "
                "aggiungi soltanto risultati, verifiche o residui nuovi.\n"
                "</comunicazione_turno>"
                if gia_comunicato else ""
            ),
        )
        if blocco
    ]
    if coda:
        api.append({"role": "user", "content": "\n\n".join(coda)})
    return api

def _esito_del_tool(result: str) -> bool:
    """Il tool e' andato bene? Leggendo la busta, non cercando una parola.

    Prima: ``ok = '"error"' not in result[:200]``. Un ``read_file`` su un
    sorgente che contiene la stringa ``"error"`` nei primi 200 caratteri -- un
    modulo di gestione errori, un JSON di configurazione, un test -- veniva
    marcato fallito: la tendina si colorava di rosso e il modello leggeva un
    esito che non corrispondeva a quello che era successo.

    I risultati dei tool sono tutti JSON con una busta nota (``_ok`` e ``_err``
    in ``tools.py``): l'errore e' una **chiave**, non una sottostringa.
    """
    try:
        payload = json.loads(result)
    except (json.JSONDecodeError, TypeError):
        # Non e' JSON: e' il caso dei risultati gia' troncati o di un tool che
        # ritorna testo. Si ricade sul vecchio criterio, che li' e' l'unico
        # possibile -- ma solo li', non su tutto.
        return '"error"' not in result[:200]
    if not isinstance(payload, dict):
        return True
    return "error" not in payload
