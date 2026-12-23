"""Il lavoratore: un sotto-turno che scrive, dentro un perimetro di file.

Perche' esiste
--------------
L'esploratore (``core/delega.py``) legge e riferisce: il padre risparmia il
contesto delle letture. Ma su un compito largo il contesto del padre si
riempie anche di scritture: dieci ``edit_file`` su un modulo che il padre non
ha bisogno di ricordare riga per riga. Il lavoratore prende un pezzo chiuso
("aggiungi i test di ``coda.py``", "porta ``api/`` alla nuova firma"), lo fa
con il contesto suo, e al padre torna solo il referto: cosa ha cambiato, che
verifica ha eseguito, com'e' andata.

Il perimetro
------------
Il padre dichiara quali file il lavoratore puo' scrivere (percorsi o glob,
es. ``["src/coda.py", "tests/test_coda*.py"]``). E' un dato nel ToolContext
del figlio (``perimetro``), rispettato da write/edit/edit_files e da
``script``: una scrittura fuori torna un errore, non un avviso. I comandi
restano liberi (servono per i test), quindi il perimetro protegge dagli
errori, non da un modello ostile: lo stesso workspace, non una copia.

Una cosa alla volta
-------------------
I lavoratori girano uno dopo l'altro, nel turno del padre: con uno slot solo
sul server due in parallelo si contenderebbero la stessa GPU. Il parallelismo
vero, con Basalt a due slot, e' da misurare prima di prometterlo.

Il padre dopo
-------------
I file cambiati escono dai ``known_files`` del padre: il contenuto che aveva
letto non e' piu' quello sul disco, e ``write_file`` deve rifiutare una
riscrittura alla cieca. I simboli nuovi del figlio passano al padre (la rete
della copertura li deve vedere).
"""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

NOME = "lavoratore"
MAX_PASSI_LAVORATORE = 15
MAX_FILE_PERIMETRO = 20
MAX_REFERTO_CHARS = 3_000

TOOL_LAVORATORE = ("list_files", "read_file", "read_files", "search_files", "simboli",
                   "write_file", "edit_file", "edit_files", "run_command", "script")

PROMPT_LAVORATORE = f"""\
Sei un lavoratore: un altro agente ti affida un compito chiuso su alcuni file \
del suo progetto. Non vedi la sua conversazione: hai il compito, il perimetro \
e il criterio di fine qui sotto.

Puoi leggere tutto il workspace ma scrivere solo nei file del perimetro (e in \
.analisi/ per le prove): una scrittura fuori viene rifiutata. Hai al massimo \
{MAX_PASSI_LAVORATORE} passi.

Prima di chiudere esegui una verifica vera (i test dei file che hai toccato, \
o il lint) e falla passare. La tua ultima risposta e' l'unica cosa che l'altro \
agente vedra': scrivi in 3-8 righe cosa hai cambiato e dove, il comando di \
verifica e il suo esito, e cosa resta aperto. Niente codice nel referto: i \
file sono sul disco.
"""


def normalizza_perimetro(file: Any) -> tuple[str, ...] | str:
    """Il perimetro come tupla di percorsi relativi, o il motivo del rifiuto."""
    if isinstance(file, str):
        file = [file]
    if not isinstance(file, list) or not file:
        return "Serve 'file': l'elenco dei percorsi (o glob) che il lavoratore puo' scrivere."
    voci: list[str] = []
    for f in file:
        v = str(f or "").strip().replace("\\", "/")
        while v.startswith("./"):
            v = v[2:]
        if not v or v.startswith("/") or ".." in v.split("/") or v in ("*", "**", "**/*"):
            return f"Voce del perimetro non valida: '{f}'. Servono percorsi relativi precisi."
        voci.append(v)
    if len(voci) > MAX_FILE_PERIMETRO:
        return f"Al massimo {MAX_FILE_PERIMETRO} voci nel perimetro."
    return tuple(dict.fromkeys(voci))


def compito_completo(compito: str, perimetro: tuple[str, ...], fatto_quando: str) -> str:
    righe = [f"Compito:\n{compito.strip()}",
             "Perimetro (i soli file che puoi scrivere):\n"
             + "\n".join(f"- {p}" for p in perimetro)]
    if fatto_quando.strip():
        righe.append(f"Fatto quando:\n{fatto_quando.strip()}")
    return "\n\n".join(righe)


def esegui(
    compito: str,
    perimetro: tuple[str, ...],
    fatto_quando: str,
    *,
    backend: Any,
    params: Any,
    tools_schema: list[dict[str, Any]],
    tool_ctx: Any,
    env_header: str | None,
    run_turn: Any,
    profilo: str,
    should_stop: Any = None,
) -> dict[str, Any]:
    from . import delega as delega_mod
    from .agent import AgentError, StepStarted, TurnFinished
    from . import tracce
    from .strumenti import attesa as attesa_mod, istantanea
    from .textutils import strip_think
    from .tools import fuori_perimetro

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
        # Copie: quello che il figlio legge o tocca non deve passare al padre
        # per riferimento, lo si travasa sotto, con le regole del padre.
        known_files=set(),
        touched_files=set(),
        authored_tests=set(tool_ctx.authored_tests),
        step=0,
        # Il registro dei comandi in background e' del padre: un figlio che
        # finisce non deve annullare i suoi comandi, ne' vederli.
        comandi_in_corso={},
        soglia_background_s=0.0,
        budgets=budgets,
        tool_consentiti=frozenset(TOOL_LAVORATORE),
        perimetro=perimetro,
        on_delega=None,
        on_wiki_search=None,
        on_lavoratore=None,
    )
    schema = [t for t in tools_schema
              if (t.get("function") or {}).get("name") in TOOL_LAVORATORE]
    messaggi: list[dict[str, Any]] = [
        {"role": "user", "content": compito_completo(compito, perimetro, fatto_quando)}]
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
        system_prompt=PROMPT_LAVORATORE,
        env_header=env_header,
        max_steps=MAX_PASSI_LAVORATORE,
        budgets=budgets,
        require_summary=False,
        require_plan=False,
        auto_preview=False,
        compact_history=False,
        plan_gate=False,
        abilita_delega=False,
        libreria_attiva=False,
        initialize_workspace=False,
        memoria_progetto=False,
        profilo=profilo,
        revisore=False,
        should_stop=should_stop,
    ):
        if isinstance(evento, StepStarted):
            passi += 1
        elif isinstance(evento, AgentError):
            errore = evento.message
        elif isinstance(evento, TurnFinished):
            fine = evento.reason

    referto = ""
    for msg in reversed(messaggi):
        if msg.get("role") == "assistant" and not msg.get("tool_calls"):
            referto = strip_think(str(msg.get("content") or "")).strip()
            if referto:
                break
    if len(referto) > MAX_REFERTO_CHARS:
        referto = referto[:MAX_REFERTO_CHARS] + "\n[referto troncato]"

    # Il disco prima e dopo, non ``touched_files``: quello conta anche le
    # riletture, e il 15/12 dichiarava "cambiati" tre file solo letti.
    cambiati = istantanea.cambiati(prima, istantanea.fotografa(tool_ctx.base))
    fuori = [f for f in cambiati if fuori_perimetro(perimetro, f)]
    # Il padre: i file cambiati non sono piu' quelli che aveva letto.
    for f in cambiati:
        tool_ctx.known_files.discard(f)
        tool_ctx.touched_files.add(f)
    tool_ctx.new_symbols.update(ctx_figlio.new_symbols)
    # Un comando del padre in background ha girato su questi file.
    attesa_mod.annota_scritture(tool_ctx, cambiati)
    tool_ctx.authored_tests |= ctx_figlio.authored_tests

    verifica = getattr(ctx_figlio, "verification", None)
    stato = verifica.stato() if verifica is not None and hasattr(verifica, "stato") else "non_verificato"
    esito: dict[str, Any] = {
        "referto": referto or "(il lavoratore non ha scritto un referto)",
        "file_cambiati": cambiati,
        "verifica": stato,
        "passi": passi,
    }
    if passi >= MAX_PASSI_LAVORATORE:
        esito["esaurito"] = f"ha usato tutti i {MAX_PASSI_LAVORATORE} passi"
    if fine not in ("", "completed", "max_steps"):
        # Senza questo il padre leggeva un referto vuoto con ``verifica: verde``
        # su un lavoro fermato a meta' da una connessione caduta.
        esito["interrotto"] = f"{fine}: {errore}" if errore else fine
        esito["nota"] = ("Il lavoratore si e' fermato prima di finire: il compito e' "
                         "incompleto. Guarda file_cambiati e decidi se riaffidarlo.")
    elif stato != "verde":
        esito["nota"] = ("Il lavoratore non chiude con una verifica verde: controlla tu "
                         "prima di considerare il compito fatto.")
    if fuori:
        esito["fuori_perimetro"] = fuori
        esito["nota_perimetro"] = ("Questi file fuori dal perimetro sono cambiati mentre "
                                   "lavorava (con un comando): controllali.")
    if cambiati:
        esito["nota_file"] = "Rileggi questi file prima di modificarli: sono cambiati."
    tracce.registra_sottoturno(tool_ctx, NOME, messaggi[0]["content"], messaggi, esito, inizio, passi)
    return esito
