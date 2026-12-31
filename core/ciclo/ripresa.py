"""Checkpoint fra i turni, diario degli effetti, riparazione delle chiamate orfane.

Tre pezzi, un'idea sola: **cio' che il turno sa non deve morire con il turno**.

1. **Checkpoint.** A fine turno ``StatoTurno.istantanea`` fotografa i fatti che
   contano per il turno dopo: perche' si e' fermato, le verifiche ancora rosse,
   le chiamate fallite piu' volte, i file scritti. Il server la salva nella
   sessione. Se il turno si era fermato senza finire (passi esauriti, stallo,
   stop) e l'utente scrive "continua", il turno nuovo riparte con quei rossi
   nel registro e con una nota ``<ripresa>`` in coda alla cronologia.

   Perche': il registro delle verifiche nasceva vuoto a ogni turno. Dopo un
   "continua" un test rosso del turno prima non esisteva piu', e il modello
   poteva chiudere con "i test passano" senza rilanciarli -- nessuna rete lo
   vedeva. Nei log di agosto i "continua" sono 54.

2. **Diario degli effetti.** Prima di ogni tool che nel registro ``EFFETTI``
   ha ``diario`` acceso (``write_file``, ``edit_file``, ``run_command``,
   ``sculta``) il ciclo accoda un record ``intento`` (con lo sha del file,
   se e' un file) e il server salva. Se il processo muore durante l'effetto,
   al turno dopo si sa che la chiamata era partita.

3. **Riparazione delle orfane.** Una chiamata senza risultato in cronologia
   rompe i template severi (il 500 di Qwen3.8 del 19/09) e lascia il modello
   senza sapere se l'effetto c'e' stato. ``ripara_orfani`` scrive un risultato
   onesto -- ``esito_sconosciuto``, con lo sha di prima e quello di adesso --
   invece di lasciare che il modello ripeta l'effetto alla cieca.

Riferimenti: i runtime a esecuzione durevole (LangGraph, Temporal, Restate)
scrivono l'intento prima dell'effetto e la ricevuta dopo; il passaggio di
consegne fra sessioni lunghe funziona con stato verificabile a macchina, non
con prosa (Anthropic, *Effective harnesses for long-running agents*).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..verifiche import ROSSA, RegistroVerifiche, Verifica
from .segnali import e_una_prosecuzione

# Motivi di chiusura dopo i quali un "continua" riprende il lavoro.
RIPRENDIBILI = frozenset({
    "max_steps", "stallo", "stopped", "finestra_piena", "reasoning_budget", "error",
})
RUOLO_INTENTO = "intento"


# ---------------------------------------------------------------------------
# Registro degli effetti: cosa fa ogni tool al mondo, detto in un posto solo
# ---------------------------------------------------------------------------
#
# Prima di questo registro la stessa conoscenza stava in quattro punti: una
# frozenset qui, un ``| {"preview"}`` nel server per il git ombra, due rami
# ``if nome in ("write_file", "edit_file")`` in ``intento`` e in
# ``_esito_orfano``. Il bug concreto che ne veniva: ``sculta`` con ``out``
# scrive file nel workspace ma non era in nessuno dei due elenchi, quindi
# niente istantanea ombra dopo l'export e niente intento in diario; e un
# ``pytest`` interrotto a meta' tornava al modello con "controlla il suo
# effetto prima di rilanciarlo", un passo sprecato su un comando che non ha
# effetti da controllare. Un tool nuovo ora deve dichiararsi qui o in
# ``SENZA_EFFETTI``: lo pretende ``tests/test_registro_effetti.py``.


def _filepath(args: dict[str, Any]) -> list[str]:
    percorso = str(args.get("filepath") or "")
    return [percorso] if percorso else []


def _percorsi_edits(args: dict[str, Any]) -> list[str]:
    voci = args.get("edits") if isinstance(args.get("edits"), list) else []
    percorsi = [str(v.get("filepath") or "") for v in voci if isinstance(v, dict)]
    return list(dict.fromkeys(p for p in percorsi if p))[:32]


def _uscite_sculta(args: dict[str, Any]) -> list[str]:
    uscite = args.get("out") or []
    if isinstance(uscite, str):
        uscite = [uscite]
    return [str(u) for u in uscite if u][:20]


def _comando(args: dict[str, Any]) -> dict[str, Any]:
    return {"command": str(args.get("command") or "")[:300]}


def _codice(args: dict[str, Any]) -> dict[str, Any]:
    return {"code": str(args.get("code") or "")[:300]}


def _verifica_ripetibile(args: dict[str, Any]) -> bool:
    # Import pigro: ``core.tools`` importa questo pacchetto.
    from ..tools import looks_like_verification

    return looks_like_verification(str(args.get("command") or ""))


@dataclass(frozen=True)
class Effetto:
    """L'effetto di un tool sul mondo, in forma dichiarativa.

    - ``diario``: prima di eseguirlo si accoda l'``intento`` e il server salva,
      cosi' un crash durante l'effetto lascia la traccia che era partito.
    - ``ombra``: dopo l'esecuzione il server fotografa il workspace nel git
      ombra (un'istantanea senza cambiamenti non produce commit).
    - ``percorsi``: i file che la chiamata puo' scrivere, ricavati dagli
      argomenti. L'intento ne prende lo sha prima; la riparazione di un'orfana
      lo confronta con quello di adesso.
    - ``campi``: cosa copiare dagli argomenti nell'intento (es. il comando).
    - ``ripetibile``: se un'orfana si puo' rilanciare senza controllare niente
      prima (un test, un lint: misurano, non cambiano).
    """

    diario: bool = True
    ombra: bool = True
    percorsi: Callable[[dict[str, Any]], list[str]] | None = None
    campi: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    ripetibile: Callable[[dict[str, Any]], bool] | None = None


EFFETTI: dict[str, Effetto] = {
    "write_file": Effetto(percorsi=_filepath),
    "edit_file": Effetto(percorsi=_filepath),
    "edit_files": Effetto(percorsi=_percorsi_edits),
    # Un comando puo' scrivere ovunque: niente percorsi, ma istantanea ombra.
    "run_command": Effetto(campi=_comando, ripetibile=_verifica_ripetibile),
    # L'anteprima avvia un server che puo' generare file (build, cache).
    # Niente diario: rilanciarla dopo un crash e' innocuo.
    "preview": Effetto(diario=False),
    # Con ``out`` esporta file nel workspace (STL, GLB...).
    "sculta": Effetto(percorsi=_uscite_sculta),
    # Un programma che puo' scrivere ovunque nel workspace, come un comando.
    "script": Effetto(campi=_codice),
    # Un server in background puo' scrivere (cache, database di prova), come
    # l'anteprima. Niente diario: un processo orfano lo ferma il cambio chat.
    "processo": Effetto(diario=False, campi=_comando),
    # Un sotto-turno che scrive nel suo perimetro: istantanea ombra dopo,
    # niente diario (le sue scritture hanno il loro, nel figlio).
    "lavoratore": Effetto(diario=False),
}

# I tool che non toccano il workspace. Stato dell'harness (piano, note,
# memoria globale) o sola lettura: il diario e l'ombra non servono.
SENZA_EFFETTI = frozenset({
    "list_files", "read_file", "read_files", "search_files", "simboli", "web_search", "web_fetch",
    "wiki_search",
    "esplora", "manage_plan", "manage_notes", "manage_memory",
})

# Le viste che usano il ciclo e il server.
CON_DIARIO = frozenset(n for n, e in EFFETTI.items() if e.diario)
CON_OMBRA = frozenset(n for n, e in EFFETTI.items() if e.ombra)


# ---------------------------------------------------------------------------
# Checkpoint e ripresa
# ---------------------------------------------------------------------------


def va_ripreso(checkpoint: Any, richiesta: str) -> bool:
    """Il turno che parte e' la prosecuzione di uno rimasto a meta'?"""
    if not isinstance(checkpoint, dict):
        return False
    return str(checkpoint.get("motivo") or "") in RIPRENDIBILI and e_una_prosecuzione(richiesta)


def ripristina_verifiche(registro: RegistroVerifiche, checkpoint: dict[str, Any]) -> int:
    """Rimette nel registro le verifiche rimaste rosse. Torna quante."""
    rimesse = 0
    for dati in checkpoint.get("verifiche_rosse") or []:
        if not isinstance(dati, dict) or not dati.get("identita"):
            continue
        identita = str(dati["identita"])
        if identita in registro.verifiche:
            continue
        codice = dati.get("returncode")
        verifica = Verifica(
            identita=identita,
            comando=str(dati.get("comando") or identita),
            ambito=str(dati.get("ambito") or "ignoto"),
            stato=ROSSA,
            returncode=codice if isinstance(codice, int) else None,
            tentativi=int(dati.get("tentativi") or 1),
        )
        verifica.vedi(verifica.comando)
        registro.verifiche[identita] = verifica
        rimesse += 1
    return rimesse


# ---------------------------------------------------------------------------
# Diario degli effetti
# ---------------------------------------------------------------------------


def _impronta(workspace: str, filepath: str) -> str | None:
    """Lo sha256 del file com'e' adesso, None se non esiste o non si legge."""
    if not workspace or not filepath:
        return None
    try:
        from ..tools import resolve_path

        percorso = resolve_path(workspace, filepath)
        return hashlib.sha256(Path(percorso).read_bytes()).hexdigest()
    except Exception:  # noqa: BLE001 - un'impronta mancata non deve fermare il turno
        return None


def intento(call_id: str, nome: str, args: dict[str, Any], workspace: str) -> dict[str, Any]:
    """Il record da accodare prima di un effetto. Non arriva mai al modello."""
    record: dict[str, Any] = {
        "role": RUOLO_INTENTO,
        "tool_call_id": call_id,
        "name": nome,
        # Vuoto ma presente: chi scorre la cronologia legge m["content"] su
        # ogni messaggio (UI, test, esportazioni) e non deve inciampare qui.
        "content": "",
        "ts": time.time(),
    }
    effetto = EFFETTI.get(nome)
    if effetto is None:
        return record
    if effetto.campi is not None:
        record.update(effetto.campi(args))
    percorsi = effetto.percorsi(args) if effetto.percorsi is not None else []
    if len(percorsi) == 1:
        # La forma storica a un file: le sessioni salvate la usano gia'.
        record["filepath"] = percorsi[0]
        record["sha_prima"] = _impronta(workspace, percorsi[0])
    elif percorsi:
        record["impronte"] = {p: _impronta(workspace, p) for p in percorsi}
    return record


def _impronte_del_record(record: dict[str, Any]) -> dict[str, str | None]:
    """Le impronte di prima, in entrambe le forme del record."""
    impronte = record.get("impronte")
    if isinstance(impronte, dict):
        return {str(k): v for k, v in impronte.items()}
    if "sha_prima" in record and record.get("filepath"):
        return {str(record["filepath"]): record.get("sha_prima")}
    return {}


def ripara_orfani(ui_messages: list[dict[str, Any]], workspace: str = "") -> int:
    """Scrive un risultato per ogni chiamata rimasta senza. Torna quante.

    Il risultato va subito dopo i risultati gia' presenti della stessa
    chiamata dell'assistente: l'abbinamento chiamata-esito deve restare
    contiguo, o i template lo rifiutano.
    """
    con_esito = {
        str(m.get("tool_call_id") or "")
        for m in ui_messages
        if m.get("role") in ("tool", "pending_question")
    }
    intenti = {
        str(m.get("tool_call_id") or ""): m
        for m in ui_messages
        if m.get("role") == RUOLO_INTENTO
    }
    riparate = 0
    i = 0
    while i < len(ui_messages):
        msg = ui_messages[i]
        if msg.get("role") != "assistant" or not msg.get("tool_calls"):
            i += 1
            continue
        mancanti = [
            c for c in msg["tool_calls"]
            if isinstance(c, dict) and str(c.get("id") or "") not in con_esito
        ]
        if not mancanti:
            i += 1
            continue
        j = i + 1
        while j < len(ui_messages) and ui_messages[j].get("role") in ("tool", RUOLO_INTENTO):
            j += 1
        nuovi = [_esito_orfano(c, intenti.get(str(c.get("id") or "")), workspace) for c in mancanti]
        ui_messages[j:j] = nuovi
        riparate += len(nuovi)
        con_esito.update(str(c.get("id") or "") for c in mancanti)
        i = j + len(nuovi)
    return riparate


def _esito_orfano(call: dict[str, Any], record: dict[str, Any] | None, workspace: str) -> dict[str, Any]:
    fn = call.get("function") or {}
    nome = str(fn.get("name") or call.get("name") or "")
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except (TypeError, ValueError):
        args = {}
    if not isinstance(args, dict):
        args = {}
    if record is None:
        corpo: dict[str, Any] = {
            "error": "Chiamata senza esito: il turno si e' interrotto prima che finisse.",
            "error_code": "esito_sconosciuto",
            "retryable": False,
            "hint": (
                "Non si sa se e' stata eseguita. Se aveva un effetto, controlla lo "
                "stato (read_files, git status) prima di ripeterla."
            ),
        }
    else:
        corpo = {
            "error": (
                "Esito sconosciuto: il processo si e' interrotto mentre la chiamata "
                "era in corso."
            ),
            "error_code": "esito_sconosciuto",
            "retryable": False,
        }
        effetto = EFFETTI.get(nome)
        impronte = _impronte_del_record(record)
        if len(impronte) == 1:
            filepath, prima = next(iter(impronte.items()))
            adesso = _impronta(workspace, filepath)
            corpo["filepath"] = filepath
            corpo["sha_prima"] = prima
            corpo["sha_adesso"] = adesso
            if prima == adesso:
                corpo["effetto"] = "non avvenuto: il file e' identico a prima della chiamata"
                corpo["hint"] = "Il file non e' cambiato: puoi ripetere la chiamata."
            else:
                corpo["effetto"] = "avvenuto: il file e' cambiato dopo la chiamata"
                corpo["hint"] = (
                    "Rileggi il file con read_files prima di rifare la modifica: "
                    "potrebbe essere gia' applicata."
                )
        elif impronte:
            cambiati = sorted(p for p, sha in impronte.items() if _impronta(workspace, p) != sha)
            corpo["file_cambiati"] = cambiati
            if cambiati:
                corpo["effetto"] = "avvenuto in parte o del tutto: alcuni file sono cambiati"
                corpo["hint"] = "Controlla i file cambiati prima di ripetere la chiamata."
            else:
                corpo["effetto"] = "non avvenuto: nessun file e' cambiato"
                corpo["hint"] = "Nessun file e' cambiato: puoi ripetere la chiamata."
        elif effetto is not None and effetto.ripetibile is not None and effetto.ripetibile(args):
            # Un test o un lint interrotto non ha lasciato effetti da
            # controllare: dire "controlla prima" costa un passo per niente.
            corpo["retryable"] = True
            corpo["hint"] = "Era una verifica (test, lint, build): rilanciala."
        else:
            corpo["hint"] = (
                "Il comando era partito: controlla il suo effetto prima di rilanciarlo."
            )
    return {
        "role": "tool",
        "tool_call_id": str(call.get("id") or ""),
        "name": nome,
        "content": json.dumps(corpo, ensure_ascii=False),
        "args": args,
        "duration_s": 0.0,
        "ok": False,
        "riparato": True,
        "ts": time.time(),
    }
