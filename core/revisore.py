"""Il revisore dei casi limite: una seconda lettura prima di chiudere.

Perche' esiste
--------------
Il 15/12/2026 Qwen4 ha scritto ``scheduler.py`` via harness in 4,6 minuti, con
27 test veri che passavano. Restavano due bug ai casi limite (task orfani dopo
un errore, ``except BaseException`` che inghiottiva la cancellazione), e
nessuna rete li poteva vedere: la verifica era verde, la copertura c'era. Il
modello che ha scritto il codice ha scritto anche i test, e i test misurano
quello che lui aveva in mente.

Il revisore e' un sotto-turno che non ha visto la conversazione: riceve la
richiesta, il "fatto quando" del piano e l'elenco dei file e dei simboli
toccati, legge il codice, scrive prove dei casi limite nel banco di prova
(``.analisi/``) e le esegue. Torna al modello solo cio' che ha visto fallire.

Il perimetro
------------
* legge tutto, scrive solo in ``.analisi/`` (lo stesso vincolo delle
  richieste di sola lettura);
* esegue solo verifiche (``profilo.misura_il_progetto``): niente
  installazioni, niente script che cambiano il progetto;
* niente piano, niente domande, niente deleghe, niente ``script``.

Quando parte
------------
Una volta per turno, quando il modello sta per chiudere e il turno ha scritto
codice e ha una verifica verde. Solo nel profilo "capace", con l'interruttore
``revisore`` acceso. Lo decide ``agent._forse_revisione``.
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from typing import Any

NOME = "revisore"
MAX_PASSI_REVISORE = 10
MAX_RILIEVI_CHARS = 2_000
NESSUN_RILIEVO = "NESSUN RILIEVO"
NON_CONCLUSA = "REVISIONE NON CONCLUSA"
MAX_USCITA_PROVA = 1_200
# Le regole stanno anche in fondo alla richiesta. Fino al 24/12/2026 il taglio
# era a 2.000 caratteri: su una specifica di 5.082 il revisore non vedeva le
# regole che il codice violava. Il tetto resta solo per un testo incollato enorme.
MAX_RICHIESTA_CHARS = 40_000

TOOL_REVISORE = ("list_files", "read_file", "read_files", "search_files",
                 "write_file", "edit_file", "run_command")

ESTENSIONI_CODICE = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs",
                     ".java", ".kt", ".cs", ".c", ".cc", ".cpp", ".h", ".hpp", ".rb",
                     ".php", ".swift", ".scala", ".lua", ".sh")

PROMPT_REVISORE = f"""\
Sei un revisore. Un altro agente ha appena scritto del codice e i suoi test \
passano. Il tuo lavoro e' trovare i casi limite che quei test non coprono e \
dimostrare con una prova eseguita che il codice li sbaglia.

Hai al massimo {MAX_PASSI_REVISORE} passi. Puoi leggere tutto il workspace, ma \
scrivere solo dentro .analisi/ e eseguire solo test e lint (per esempio \
`python -m pytest .analisi/test_casi_limite.py -q`).

Come lavorare:
1. Leggi i file indicati e i test esistenti.
2. Pensa ai casi che un autore dimentica: input vuoti o enormi, None, \
duplicati, ordine diverso, errori a meta' (cosa resta aperto o orfano?), \
eccezioni troppo larghe, cancellazione, concorrenza, limiti off-by-one, \
unicode, percorsi, tempo.
3. Scrivi in .analisi/ un file di test con 3-6 casi, eseguilo.
4. Riporta solo i casi che falliscono davvero.

La tua ultima risposta e' l'unica cosa che l'autore vedra'. Se nessuna prova \
fallisce, rispondi esattamente: {NESSUN_RILIEVO}
Altrimenti al massimo 5 righe, una per rilievo:
- file:riga -- il caso -- cosa succede invece di cosa dovrebbe -- \
comando che lo riproduce
Niente suggerimenti di stile, niente rilievi che non hai visto fallire.
"""


PROMPT_CHIUSURA_REVISORE = f"""\
Hai finito i passi e non puoi piu' eseguire niente. Scrivi ORA l'esito della \
revisione, usando solo le prove che hai eseguito qui sopra.

Se una prova e' fallita per un difetto del codice, una riga per rilievo (al \
massimo 5): file:riga -- il caso -- cosa succede invece di cosa dovrebbe -- \
comando che lo riproduce.
Se tutte le prove eseguite passano: {NESSUN_RILIEVO}
Se non hai eseguito prove, o non sai se l'errore e' nel codice o nella prova: \
{NON_CONCLUSA}
"""


def prove_rosse(registro: Any, messaggi: list[dict[str, Any]]) -> str:
    """Le prove del revisore ancora rosse alla fine, con la loro uscita.

    E' l'unica cosa del suo lavoro che non dipende da cosa ha scritto: nelle
    sessioni salvate, tre revisioni finite senza una conclusione avevano una
    prova fallita in mano, e all'autore arrivava "nessun rilievo".
    """
    voci = []
    for v in list(getattr(registro, "pendenti", []) or [])[:3]:
        uscita = ""
        for m in reversed(messaggi):
            if m.get("role") != "tool" or m.get("name") != "run_command":
                continue
            if (m.get("args") or {}).get("command") not in v.varianti and v.comando not in str(
                    m.get("content")):
                continue
            try:
                dati = json.loads(str(m.get("content") or ""))
            except ValueError:
                break
            uscita = (str(dati.get("stdout") or "") + str(dati.get("stderr") or "")).strip()
            break
        voci.append(f"`{v.comando}` (exit {v.returncode})"
                    + (f"\n{uscita[-MAX_USCITA_PROVA:]}" if uscita else ""))
    if not voci:
        return ""
    return ("Prove rosse lasciate senza spiegazione: nessuno ha stabilito se "
            "sbaglia il codice o la prova.\n" + "\n".join(voci))


def file_di_codice(percorsi: list[str]) -> list[str]:
    return [p for p in percorsi if p.lower().endswith(ESTENSIONI_CODICE)
            and not p.startswith(".analisi/")]


def _richiesta_per_il_revisore(richiesta: str) -> str:
    """La richiesta intera; oltre il tetto, inizio e fine, e il taglio si dichiara."""
    testo = richiesta.strip()
    tolti = len(testo) - MAX_RICHIESTA_CHARS
    if tolti <= 0:
        return testo
    coda = MAX_RICHIESTA_CHARS // 4
    return (f"{testo[:MAX_RICHIESTA_CHARS - coda]}\n"
            f"[... {tolti} caratteri della richiesta tolti qui: non dare per provato cio' che "
            f"potrebbero chiedere ...]\n{testo[-coda:]}")


def compito(richiesta: str, fatto_quando: str, file: list[str],
            simboli: list[str], verifiche: list[str], riferimento: str = "") -> str:
    """Il compito del revisore: cosa e' stato chiesto e cosa e' stato toccato."""
    righe = [f"Richiesta dell'utente:\n{_richiesta_per_il_revisore(richiesta)}"]
    if fatto_quando:
        righe.append(f"Fatto quando (scritto dall'autore):\n{fatto_quando.strip()[:600]}")
    righe.append("File scritti in questo turno:\n" + "\n".join(f"- {f}" for f in file[:30]))
    if simboli:
        righe.append("Simboli nuovi: " + ", ".join(simboli[:40]))
    if riferimento:
        righe.append(f"La richiesta prende a modello {riferimento}, che qui c'e': ricava da li', "
                     "eseguendolo, ogni valore atteso. Un rilievo basato sulla memoria non vale.")
    if verifiche:
        righe.append("Verifiche gia' verdi:\n" + "\n".join(f"- `{v}`" for v in verifiche[:6]))
    return "\n\n".join(righe)


def esegui(
    testo_compito: str,
    *,
    backend: Any,
    params: Any,
    tools_schema: list[dict[str, Any]],
    tool_ctx: Any,
    env_header: str | None,
    run_turn: Any,
    build_messages: Any = None,
    should_stop: Any = None,
    livello: str = "",
) -> dict[str, Any]:
    """Esegue il sotto-turno del revisore.

    ``livello`` impone il livello di ragionamento; vuoto, resta il pensiero
    spento degli altri sotto-turni.

    Torna ``rilievi``, ``passi`` e ``concluso``. ``rilievi`` vuoto vuol dire
    "nessun rilievo" solo se ``concluso``: un revisore che finisce i passi o
    cade non blocca l'autore, ma non ha approvato niente (``motivo`` dice
    perche').
    """
    from . import delega as delega_mod
    from .agent import AgentError, StepStarted, TurnFinished
    from .ciclo.profilo import CAPACE, comando_di_sola_verifica
    from . import tracce
    from .strumenti import istantanea
    from .textutils import strip_think

    params_figlio = delega_mod.parametri_figlio(params, backend)
    if livello:
        params_figlio = replace(params_figlio, think=livello)
    budgets = delega_mod.budget_stretti(tool_ctx.budgets)
    ctx_figlio = replace(
        tool_ctx,
        plan=type(tool_ctx.plan)(),
        notes=type(tool_ctx.notes)(),
        on_plan_changed=None,
        on_notes_changed=None,
        on_memories_changed=None,
        read_cache={},
        new_symbols={},
        known_files=set(tool_ctx.known_files),
        touched_files=set(),
        step=0,
        # Il registro dei comandi in background e' del padre: un figlio che
        # finisce non deve annullare i suoi comandi, ne' vederli.
        comandi_in_corso={},
        soglia_background_s=0.0,
        budgets=budgets,
        tool_consentiti=frozenset(TOOL_REVISORE),
        readonly_request=True,
        sola_lettura=True,
        filtro_comandi=comando_di_sola_verifica,
        on_delega=None,
        on_wiki_search=None,
        on_lavoratore=None,
    )
    schema = [t for t in tools_schema
              if (t.get("function") or {}).get("name") in TOOL_REVISORE]
    messaggi: list[dict[str, Any]] = [{"role": "user", "content": testo_compito}]
    passi = 0
    fine, errore = "", ""
    inizio = time.time()
    prima = istantanea.fotografa(tool_ctx.base)
    for evento in run_turn(
        backend=backend,
        params=params_figlio,
        tools_schema=schema,
        tool_ctx=ctx_figlio,
        ui_messages=messaggi,
        system_prompt=PROMPT_REVISORE,
        env_header=env_header,
        max_steps=MAX_PASSI_REVISORE,
        budgets=budgets,
        require_summary=False,
        require_plan=False,
        think_watchdog=False,
        auto_preview=False,
        compact_history=False,
        plan_gate=False,
        enable_nudge=False,
        abilita_delega=False,
        libreria_attiva=False,
        initialize_workspace=False,
        memoria_progetto=False,
        profilo=CAPACE,
        revisore=False,
        should_stop=should_stop,
    ):
        if isinstance(evento, StepStarted):
            passi += 1
        elif isinstance(evento, AgentError):
            errore = evento.message
        elif isinstance(evento, TurnFinished):
            fine = evento.reason

    risposta = ""
    for msg in reversed(messaggi):
        if msg.get("role") == "assistant" and not msg.get("tool_calls"):
            risposta = strip_think(str(msg.get("content") or "")).strip()
            if risposta:
                break
    if fine not in ("", "completed"):
        # L'ultimo testo di un turno interrotto e' un errore registrato o una
        # frase a meta', non una conclusione. Se sono solo finiti i passi le
        # prove ci sono gia': si chiede l'esito, come fa ``esplora``.
        risposta = ""
        if fine == "max_steps" and build_messages is not None:
            risposta = delega_mod.referto_di_chiusura(
                messaggi, backend=backend, params=params_figlio, build_messages=build_messages,
                budgets=budgets, should_stop=should_stop, prompt=PROMPT_CHIUSURA_REVISORE,
            ).strip()
    concluso = bool(risposta) and NON_CONCLUSA not in risposta.upper()
    if not concluso:
        risposta = ""
    # Il revisore non deve cambiare il progetto. Se e' successo (le prove che
    # esegue sono codice, e il codice puo' scrivere), l'autore deve saperlo:
    # il 15/12 ha visto le prove verdi e ha concluso che il revisore sbagliava.
    toccati = istantanea.cambiati(prima, istantanea.fotografa(tool_ctx.base))
    if not risposta or NESSUN_RILIEVO in risposta.upper():
        risposta = ""
    if len(risposta) > MAX_RILIEVI_CHARS:
        risposta = risposta[:MAX_RILIEVI_CHARS] + "\n[rilievi troncati]"
    # Una prova rossa che il revisore non spiega non e' un rilievo: si mostra, ma
    # non riapre il lavoro. Il 22/12/2026, passate all'autore in 10 turni reali,
    # per l'autore erano sbagliate le prove o gia' risolte in 9, e nel decimo ha
    # cambiato codice che passava i test nascosti. "NESSUN RILIEVO" con una prova
    # rossa in mano, pero', non e' un si'.
    prove = "" if risposta else prove_rosse(getattr(ctx_figlio, "verification", None), messaggi)
    if prove and concluso:
        concluso, errore = False, "ha lasciato prove rosse senza spiegarle"
    if toccati:
        risposta = (risposta + "\n\n" if risposta else "") + (
            "ATTENZIONE: durante la revisione sono cambiati questi file del progetto, "
            "che il revisore non doveva toccare: " + ", ".join(toccati[:12])
            + ". Rileggili: se le prove ora passano puo' essere per questa modifica, "
            "non per il tuo codice. Decidi tu se tenerla.")
    esito: dict[str, Any] = {"rilievi": risposta, "passi": passi, "concluso": concluso}
    if prove:
        esito["prove"] = prove
    if not concluso:
        esito["motivo"] = errore or (
            f"ha usato tutti i {MAX_PASSI_REVISORE} passi" if fine == "max_steps"
            else fine or "nessuna risposta")
    if toccati:
        esito["file_toccati"] = toccati
    tracce.registra_sottoturno(tool_ctx, NOME, testo_compito, messaggi, esito, inizio, passi)
    return esito
