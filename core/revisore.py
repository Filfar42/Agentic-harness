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

import time
from dataclasses import replace
from typing import Any

NOME = "revisore"
MAX_PASSI_REVISORE = 10
MAX_RILIEVI_CHARS = 2_000
NESSUN_RILIEVO = "NESSUN RILIEVO"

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


def file_di_codice(percorsi: list[str]) -> list[str]:
    return [p for p in percorsi if p.lower().endswith(ESTENSIONI_CODICE)
            and not p.startswith(".analisi/")]


def compito(richiesta: str, fatto_quando: str, file: list[str],
            simboli: list[str], verifiche: list[str]) -> str:
    """Il compito del revisore: cosa e' stato chiesto e cosa e' stato toccato."""
    righe = [f"Richiesta dell'utente:\n{richiesta.strip()[:2000]}"]
    if fatto_quando:
        righe.append(f"Fatto quando (scritto dall'autore):\n{fatto_quando.strip()[:600]}")
    righe.append("File scritti in questo turno:\n" + "\n".join(f"- {f}" for f in file[:30]))
    if simboli:
        righe.append("Simboli nuovi: " + ", ".join(simboli[:40]))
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
    should_stop: Any = None,
) -> dict[str, Any]:
    """Esegue il sotto-turno del revisore. Torna ``{"rilievi": str, "passi": int}``.

    ``rilievi`` vuoto vuol dire nessun rilievo (o nessuna risposta: un revisore
    che non conclude non deve bloccare la chiusura dell'autore).
    """
    from . import delega as delega_mod
    from .agent import StepStarted
    from .ciclo.profilo import CAPACE, comando_di_sola_verifica
    from . import tracce
    from .strumenti import istantanea
    from .textutils import strip_think

    params_figlio = delega_mod.parametri_figlio(params, backend)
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
        filtro_comandi=comando_di_sola_verifica,
        on_delega=None,
        on_wiki_search=None,
        on_lavoratore=None,
    )
    schema = [t for t in tools_schema
              if (t.get("function") or {}).get("name") in TOOL_REVISORE]
    messaggi: list[dict[str, Any]] = [{"role": "user", "content": testo_compito}]
    passi = 0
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

    risposta = ""
    for msg in reversed(messaggi):
        if msg.get("role") == "assistant" and not msg.get("tool_calls"):
            risposta = strip_think(str(msg.get("content") or "")).strip()
            if risposta:
                break
    # Il revisore non deve cambiare il progetto. Se e' successo (le prove che
    # esegue sono codice, e il codice puo' scrivere), l'autore deve saperlo:
    # il 15/12 ha visto le prove verdi e ha concluso che il revisore sbagliava.
    toccati = istantanea.cambiati(prima, istantanea.fotografa(tool_ctx.base))
    if not risposta or NESSUN_RILIEVO in risposta.upper():
        risposta = ""
    if len(risposta) > MAX_RILIEVI_CHARS:
        risposta = risposta[:MAX_RILIEVI_CHARS] + "\n[rilievi troncati]"
    if toccati:
        risposta = (risposta + "\n\n" if risposta else "") + (
            "ATTENZIONE: durante la revisione sono cambiati questi file del progetto, "
            "che il revisore non doveva toccare: " + ", ".join(toccati[:12])
            + ". Rileggili: se le prove ora passano puo' essere per questa modifica, "
            "non per il tuo codice. Decidi tu se tenerla.")
    esito: dict[str, Any] = {"rilievi": risposta, "passi": passi}
    if toccati:
        esito["file_toccati"] = toccati
    tracce.registra_sottoturno(tool_ctx, NOME, testo_compito, messaggi, esito, inizio, passi)
    return esito
