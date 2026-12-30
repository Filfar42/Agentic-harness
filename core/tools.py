"""Tool dell'agente, sandbox del workspace e dispatcher.

Gli schemi di function calling, il guard-rail dei comandi, l'anteprima e la
ricerca online stanno in ``core/strumenti/`` e si ri-esportano da qui.

Nessuno stato globale: workspace, file toccati, memorie e piano viaggiano in
un :class:`ToolContext`, cosi' i tool sono testabili a se stanti e due turni
concorrenti non si pestano i piedi.

Principi di design degli schemi, tutti pagati con dei bug veri:
  * ogni ``description`` dice **quando** usare il tool, non solo cosa fa;
  * i nomi dei parametri sono espliciti e i default documentati;
  * gli errori tornano al modello in forma azionabile ("il file non esiste,
    usa list_files"), perche' un errore muto e' la causa piu' comune di loop.
"""

from __future__ import annotations

from .process import run_bounded, OutputLimitExceeded, ComandoAnnullato

import fnmatch
import hashlib
import json
import logging
import os
import platform
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import time
import threading
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from collections.abc import Callable

from . import sandbox as sandbox_mod
from . import esito_shell
from . import atomic
from . import aggancio, sintassi
from . import progetto as progetto_mod
from . import sculta as sculta_mod
from .config import Budgets
from .memory import add_memory, remove_memory
from .notes import NoteError, Notes
from . import deposito as deposito_mod
from .plan import DONE, SKIPPED, Plan, PlanError, contratto_da, mancanti_contratto
from .context import lettura_nel_budget
from .numeri_riga import senza_numeri
from .textutils import smart_truncate, truncate_lines
from .tool_validation import validate_arguments

# Pezzi che stanno in ``core/strumenti/`` (punto 10 della review del
# 07/12/2026). Si ri-esportano con gli stessi nomi: server, test e script li
# importano da ``core.tools``.
from .strumenti import script as script_mod
from .strumenti import diagnostica as diagnostica_mod
from .strumenti import processi as processi_mod
from .strumenti import simboli as simboli_mod
from .strumenti import istantanea as istantanea_mod
from .strumenti import attesa as attesa_mod
from .strumenti.script import SCRIPT_TOOL
from .strumenti.base import (
    WorkspaceError as WorkspaceError,
    resolve_path as resolve_path,
    _ok as _ok,
    _err as _err,
)
from .strumenti.nomi import (
    PREVIEW_TOOL as PREVIEW_TOOL,
    PLAN_TOOL as PLAN_TOOL,
    DELEGA_TOOL as DELEGA_TOOL,
    WIKI_SEARCH_TOOL as WIKI_SEARCH_TOOL,
    NOTES_TOOL as NOTES_TOOL,
    WEB_FETCH_TOOL as WEB_FETCH_TOOL,
    WEB_SEARCH_TOOL as WEB_SEARCH_TOOL,
    ASK_USER_TOOL as ASK_USER_TOOL,
    SCULTA_TOOL as SCULTA_TOOL,
)
from .strumenti.guardia import (
    DANGEROUS_PATTERNS as DANGEROUS_PATTERNS,
    IRREPARABILI as IRREPARABILI,
    VERBI_DISTRUTTIVI as VERBI_DISTRUTTIVI,
    _SEPARATORI as _SEPARATORI,
    _bersagli_di as _bersagli_di,
    _fuori_dal_recinto as _fuori_dal_recinto,
    motivo_del_blocco as motivo_del_blocco,
)
from .strumenti.anteprima import (
    PREVIEW_RENDERABLE as PREVIEW_RENDERABLE,
    PREVIEW_TEXTUAL as PREVIEW_TEXTUAL,
    _SERVER_PATTERNS as _SERVER_PATTERNS,
    _SERVER_PAROLE as _SERVER_PAROLE,
    looks_like_server as looks_like_server,
    preview_kind as preview_kind,
    _stato_porta as _stato_porta,
    _attendi_stato as _attendi_stato,
    _ROOT_MARKERS as _ROOT_MARKERS,
    _rel_dir as _rel_dir,
    preview_root as preview_root,
    _BACKEND_FILES as _BACKEND_FILES,
    _RE_FASTAPI as _RE_FASTAPI,
    _RE_FLASK as _RE_FLASK,
    _leggi_un_po as _leggi_un_po,
    preview_backend as preview_backend,
    _libera_la_porta as _libera_la_porta,
    _avvia_sulla_porta as _avvia_sulla_porta,
    _diagnosi_porta as _diagnosi_porta,
    _anteprima_statica as _anteprima_statica,
    _prova_il_backend as _prova_il_backend,
    tool_preview as tool_preview,
)
from .strumenti import immagini as immagini_mod
from .strumenti.argomenti import normalizza_argomenti as normalizza_argomenti
from .strumenti.pagina_web import tool_web_fetch as tool_web_fetch
from .strumenti.ricerca_web import (
    _DDG_ENDPOINT as _DDG_ENDPOINT,
    _DDG_UA as _DDG_UA,
    _MAX_WEB_RESULTS as _MAX_WEB_RESULTS,
    _RE_LINK as _RE_LINK,
    _RE_SNIPPET as _RE_SNIPPET,
    _RE_TAG as _RE_TAG,
    _ddg_decode_url as _ddg_decode_url,
    _strip_tags as _strip_tags,
    _DDG_RIFIUTO as _DDG_RIFIUTO,
    _ddg_rifiuta as _ddg_rifiuta,
    tool_web_search as tool_web_search,
)
from .strumenti.schemi import (
    TOOLS_SCHEMA as TOOLS_SCHEMA,
    SINGOLARI as SINGOLARI,
    SINGOLARI_TOOLS as SINGOLARI_TOOLS,
    WEB_SEARCH_TOOLS as WEB_SEARCH_TOOLS,
    SCULTA_TOOLS as SCULTA_TOOLS,
    _TOOL_PARAMETER_SCHEMAS as _TOOL_PARAMETER_SCHEMAS,
    TOOL_NAMES as TOOL_NAMES,
    LEAN_TOOL_DESCRIPTIONS as LEAN_TOOL_DESCRIPTIONS,
    lean_tools_schema as lean_tools_schema,
    TOOLS_SCHEMA_LEAN as TOOLS_SCHEMA_LEAN,
    con_immagini as con_immagini,
    WEB_SEARCH_TOOLS_LEAN as WEB_SEARCH_TOOLS_LEAN,
    SCULTA_TOOLS_LEAN as SCULTA_TOOLS_LEAN,
    SCRIPT_TOOLS as SCRIPT_TOOLS,
    SCRIPT_TOOLS_LEAN as SCRIPT_TOOLS_LEAN,
    RICCHI_TOOLS as RICCHI_TOOLS,
    RICCHI_TOOLS_LEAN as RICCHI_TOOLS_LEAN,
    LAVORATORE_TOOLS as LAVORATORE_TOOLS,
    LAVORATORE_TOOLS_LEAN as LAVORATORE_TOOLS_LEAN,
)

logger = logging.getLogger(__name__)
# Bounded striped locks serialize file read/modify/write transactions made by
# concurrent turns. They do not claim to synchronize unrelated host processes.
_FILE_LOCKS = tuple(threading.RLock() for _ in range(64))
MAX_TEXT_FILE_BYTES = 8 * 1024 * 1024

# Cartelle che non hanno mai valore informativo per l'agente e che, se listate,
# saturano il contesto in un colpo solo.
IGNORED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env", "node_modules",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea", ".vscode", "dist",
    "build", ".next", ".turbo", "target", ".tox", "site-packages", ".streamlit",
}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".pdf", ".zip",
    ".gz", ".tar", ".7z", ".rar", ".exe", ".dll", ".so", ".dylib", ".pyc",
    ".woff", ".woff2", ".ttf", ".mp3", ".mp4", ".mov", ".sqlite", ".db",
}

@dataclass
class ToolContext:
    """Stato condiviso fra i tool per un singolo turno."""

    workspace: str
    timeout_s: int = 120
    # Quanto puo' essere lungo il risultato di un tool. Non e' una costante
    # perche' dipende dalla finestra del modello in uso: il default e' la
    # taratura per 16k, il ciclo agentico lo sostituisce con quella vera
    # (``budgets_for(num_ctx)``) all'inizio del turno.
    budgets: Budgets = field(default_factory=Budgets)
    memories: list[dict[str, str]] = field(default_factory=list)
    touched_files: set[str] = field(default_factory=set)
    # File di cui l'agente conosce il contenuto in questa conversazione:
    # letti con read_file, oppure scritti da lui (nel qual caso sa cosa
    # contengono). Serve al guard-rail di ``write_file``.
    known_files: set[str] = field(default_factory=set)
    # Piano di lavoro della conversazione. Vive qui e non nel ciclo agentico
    # perche' deve sopravvivere ai turni: un compito in cinque punti non si
    # esaurisce in un turno, e ricominciare il piano ad ogni messaggio
    # dell'utente sarebbe come non averlo.
    plan: Plan = field(default_factory=Plan)
    # Foglio di note del compito in corso. Come il piano vive nel contesto e
    # non nel ciclo agentico, ma per una ragione in piu': e' cio' che deve
    # restare quando la cronologia viene compattata.
    notes: Notes = field(default_factory=Notes)
    # Torna False se il salvataggio e' fallito: vedi ``memories_changed``.
    on_memories_changed: Callable[[list[dict[str, str]]], bool | None] | None = None
    on_plan_changed: Callable[[Plan], None] | None = None
    on_notes_changed: Callable[[Notes], None] | None = None
    # Come si esegue una delega. Lo inietta il ciclo agentico, che ha in mano
    # backend e parametri: tenerli qui vorrebbe dire far conoscere il modello a
    # un modulo che si occupa di file.
    on_delega: Callable[[str], dict[str, Any]] | None = None
    # Come si interroga la wiki di un progetto senza aprirlo. La monta il
    # ciclo agentico, come per ``on_delega``: anche qui servono backend e
    # parametri del turno per far girare il sotto-turno del cercatore.
    on_wiki_search: Callable[..., dict[str, Any]] | None = None
    # Come si esegue un lavoratore (``core/lavoratore.py``): montato dal ciclo
    # come la delega. Argomenti: compito, perimetro, fatto_quando.
    on_lavoratore: Callable[[str, tuple[str, ...], str], dict[str, Any]] | None = None
    # I progetti noti (la chiave "progetti" delle impostazioni): servono al
    # sotto-turno di wiki_search per risolvere il nome in percorso.
    registri_progetti: list[dict[str, Any]] = field(default_factory=list)
    # Il progetto in cui si sta lavorando, se il workspace ne e' uno. Vuoto
    # altrove: e' quello che rende ``manage_notes ambito='progetto'`` possibile
    # qui e un errore pulito altrove.
    progetto_dir: str = ""
    # Il nome del progetto, per il blocco in coda (``<memoria_del_progetto
    # nome=...>``): e' quello scelto dall'utente, non quello della cartella.
    progetto_nome: str = ""
    # La memoria del progetto, caricata all'inizio del turno. Sta nel contesto
    # e non si rilegge da disco ad ogni passo: cambia quando la cambia il
    # modello (il tool la riscrive qui) o l'harness a fine turno.
    progetto_memoria: tuple[Any, ...] = ()
    on_progetto_memoria_changed: Callable[[tuple[Any, ...]], None] | None = None
    # La conversazione in cui gira il turno: id e titolo. Servono a dire da
    # dove viene una voce della memoria del progetto.
    chat_id: str = ""
    chat_titolo: str = ""
    allow_dangerous_commands: bool = False
    # "docker" = i comandi girano in un container che monta solo il workspace.
    # "host" = esecuzione diretta sulla macchina, come prima: l'agente vede
    # tutto il disco, perche' la working directory non e' un recinto.
    sandbox: str = "docker"
    docker_image: str = sandbox_mod.DEFAULT_IMAGE
    sandbox_network: bool = True
    # Intervallo di porte pubblicate dal container verso 127.0.0.1, per far
    # vedere nel browser quello che l'agente avvia. None = anteprime di
    # applicazioni disattivate; i file si vedono lo stesso.
    preview_ports: tuple[int, int] | None = None
    # Se una pagina appartiene a un progetto con un backend riconoscibile,
    # l'harness lo avvia da solo prima di mostrarla. Si puo' spegnere: e' un
    # processo che parte senza che nessuno l'abbia chiesto esplicitamente.
    preview_autostart_backend: bool = True
    # Cosa l'utente sta gia' guardando nel pannello di anteprima. Serve al
    # contesto, non ai tool: senza, il modello non ha modo di sapere che
    # l'anteprima e' gia' aperta e prova a riaprirla.
    preview: dict[str, Any] | None = None
    # Impronta dell'ultima lettura di ogni file, con il passo in cui e'
    # avvenuta: serve a rispondere "invariato" invece di rimandare lo stesso
    # contenuto. Il passo conta perche' i risultati vecchi vengono compattati
    # fuori dal contesto, e a quel punto "usa quello di prima" sarebbe falso.
    read_cache: dict[str, tuple[str, int]] = field(default_factory=dict)
    step: int = 0
    # Comando di verifica ancora rosso, se ce n'e' uno. Lo aggiorna il ciclo
    # agentico dopo ogni run_command: serve al guard sui file di test.
    red_command: str | None = None
    # File di test creati dall'agente in questa sessione. Non sono la specifica
    # dell'utente: sono ipotesi che l'agente si e' scritto da solo, spesso
    # perche' la richiesta non diceva abbastanza. Devono restare correggibili,
    # altrimenti un modello che si e' contraddetto da solo entra in stallo.
    authored_tests: set[str] = field(default_factory=set)
    # Fallimenti consecutivi per comando. Serve a riconoscere il ciclo che
    # costa piu' caro di tutti: lo stesso comando rilanciato all'infinito
    # perche' il modello cerca il bug dove non c'e'. Osservato dal vivo:
    # diciassette passi su trenta contro un'asserzione impossibile.
    comandi_falliti: dict[str, int] = field(default_factory=dict)
    # Quante volte la guardia ha respinto una modifica, per file: dopo il
    # secondo tentativo il messaggio cambia tono e indica l'uscita.
    test_guard_refusals: dict[str, int] = field(default_factory=dict)
    # Scritture gia' respinte una volta dalla guardia di sintassi in questo
    # turno (impronte di percorso + contenuto): la stessa, ripetuta identica,
    # passa. Vedi ``core/sintassi.py``.
    sintassi_insistite: set[str] = field(default_factory=set)
    # Ricalcolato a ogni turno dal testo della richiesta. ``sola_lettura`` invece
    # lo decide chi crea il contesto e vale sempre.
    readonly_request: bool = False
    sola_lettura: bool = False
    # Il perimetro di un lavoratore (``core/lavoratore.py``): glob relativi al
    # workspace fuori dai quali le scritture vengono rifiutate. ``None`` = tutto.
    perimetro: tuple[str, ...] | None = None
    # Il revisore (``core/revisore.py``) esegue solo i comandi che passano questo
    # filtro: test e lint, non installazioni o script che scrivono.
    filtro_comandi: Callable[[str], bool] | None = None
    # Dopo ogni scrittura riuscita di un .py, ruff sulle sole regole dei
    # difetti certi (``core/strumenti/diagnostica.py``). Lo accende il server.
    diagnostica: bool = False
    # Comandi in background (``core/strumenti/attesa.py``): oltre questi
    # secondi ``run_command`` smette di aspettare e l'esito arriva come
    # notifica. 0 = spento, come prima. ``ferma_attesa`` e' lo stop del turno.
    soglia_background_s: float = 0.0
    comandi_in_corso: dict[str, Any] = field(default_factory=dict)
    contatore_comandi: int = 0
    ferma_attesa: Callable[[], bool] | None = None
    correzioni_in_attesa: Callable[[], bool] | None = None
    # La goccia "Ricerca online" era accesa quando il turno e' partito. Senza
    # questo flag un modello che ricorda il tool da un turno precedente
    # potrebbe scavalcare l'interruttore: qui, non nello schema, sta la
    # garanzia che spento vuol dire anche non usabile.
    web_search_enabled: bool = False
    # Il modello in uso legge le immagini (rilevato dal server, non configurato):
    # allora ``read_file`` apre anche quelle e ``preview`` sa fare schermate.
    vede_immagini: bool = False
    # Il comando con cui lanciare la CLI di Sculta, risolto dal server
    # all'inizio del turno (``core/sculta.comando``). ``None`` = Sculta non
    # c'e' o e' spenta: lo schema non lo mostra e il tool rifiuta.
    sculta_cmd: list[str] | None = None
    # Simboli pubblici comparsi in questo turno: nome -> file che li definisce.
    # Servono a distinguere una verifica verde che misura il codice nuovo da
    # una che misura tutt'altro.
    new_symbols: dict[str, str] = field(default_factory=dict)
    # Verifiche rosse chiuse dichiarandole non pertinenti (``ignore_red``):
    # comando, punto del piano e motivo scritto dal modello. Sono l'uscita di
    # sicurezza del guard-rail, quindi vanno **contate**: un turno che ne usa
    # tre non e' un turno andato bene, e senza questo elenco la differenza fra
    # "tutto verde" e "tre rossi archiviati" non si vedrebbe da nessuna parte.
    rossi_ignorati: list[dict[str, str]] = field(default_factory=list)
    # Punti di piano chiusi in questo passo, in attesa che ``agent`` ne
    # distilli il ragionamento. E' una **casella postale, non una callback**:
    # l'estrazione e' una chiamata al modello, e il modello qui dentro non si
    # conosce (stessa ragione per cui ``on_delega`` e ``on_wiki_search``
    # esistono). Farla dentro il tool bloccherebbe il passo a meta' e non
    # comparirebbe in nessun evento; ``agent`` la svuota a tool finiti, quando
    # ha backend, parametri e cronologia sotto mano.
    punti_chiusi: list[dict[str, Any]] = field(default_factory=list)
    # Il primo manage_plan del turno che apre lavoro (``set``, o ``add`` su un
    # piano senza punti aperti) pretende il compito riscritto: obiettivo e
    # fatto_quando. Spento di default -- lo accende il server per il turno
    # dell'utente -- cosi' i test e i sotto-agenti non lo vedono.
    riformula_compito: bool = False
    contratto_del_turno: bool = False
    # Il testo intero dei risultati troppo lunghi finisce su disco prima di
    # essere troncato, e il risultato ne porta il percorso. Non cambia di un
    # token quello che entra in contesto: cambia che la coda tagliata smette di
    # essere perduta. Vedi ``core/deposito.py``.
    deposito_max_mb: int = deposito_mod.MAX_MB_DEFAULT
    # Tracker per le verifiche rosse, impostato da agent.py per permetterne
    # l'azzeramento automatico o manuale quando un comando non e' pertinente.
    verification: Any = None
    # I tool che questo turno puo' eseguire. ``None`` = tutti (il turno
    # normale); un insieme = solo quelli, ed e' cosi' che i sotto-turni --
    # l'esploratore della delega e il cercatore della wiki -- restano di sola
    # lettura.
    #
    # Prima il perimetro esisteva solo nello **schema** passato al modello, e
    # lo schema non e' un permesso: ``parse_text_tool_calls`` recupera le
    # chiamate scritte come testo accettando ogni nome di ``TOOL_NAMES`` --
    # che e' per scelta dichiarata il vocabolario dell'harness, non cio' che
    # questo turno puo' fare -- e ``dispatch`` guardava solo ``TOOL_IMPLS``.
    # Un figlio che scriveva ``{"name": "run_command", ...}`` come testo
    # eseguiva comandi. Il percorso non e' teorico: e' quello che l'harness
    # supporta apposta per i modelli che non fanno function calling nativo, e
    # su qwen2.5-coder:7b e' l'unico che si osservi.
    tool_consentiti: frozenset[str] | None = None

    def puo_usare(self, name: str) -> bool:
        """Questo turno ha il permesso di eseguire ``name``?"""
        return self.tool_consentiti is None or name in self.tool_consentiti

    def clear_red_command(self) -> None:
        """Azzera l'intero registro delle verifiche.

        **Le operazioni sul piano non la chiamano piu'.** La chiamavano
        ``complete`` con ``ignore_red`` e ``skip``, e siccome il vecchio
        ``clear()`` svuotava tutto, dichiarare non pertinente *una* verifica ne
        cancellava anche altre: in prova, ignorarne una ne faceva sparire due.
        Resta come reset esplicito -- un turno nuovo, un workspace cambiato --
        dove buttare via tutto e' proprio quello che si vuole.
        """
        self.red_command = None
        if self.verification is not None and hasattr(self.verification, "clear"):
            self.verification.clear()

    def quality_summary(self) -> dict[str, Any]:
        """Stato delle verifiche, indipendente dall'avanzamento del piano.

        E' la lettura che il piano fa del registro: solo lettura. Chiudere un
        punto non cambia com'e' andato un test, e questo metodo e' il posto dove
        quella separazione si vede -- il piano guarda, non tocca.

        Senza registro (sotto-turni, test che costruiscono un ``ToolContext`` a
        mano) resta la vista minima ricavabile da ``red_command``: dice meno, ma
        non mente.
        """
        registro = self.verification
        if registro is not None and hasattr(registro, "riepilogo"):
            return registro.riepilogo()
        pendenti = ([{"comando": self.red_command, "identita": self.red_command,
                      "stato": "rossa", "ambito": "ignoto", "returncode": None,
                      "tentativi": 0}]
                    if self.red_command else [])
        return {
            "stato": "rossa" if pendenti else "non_verificato",
            "pendenti": pendenti,
            "verdi": [], "giustificate": [], "sbagliate": [],
            "suite_rossa": False,
        }

    def verifiche_pendenti(self) -> list[dict[str, Any]]:
        """Le verifiche ancora rosse, come dizionari."""
        return list(self.quality_summary().get("pendenti") or [])

    def giustifica_verifica(self, motivo: str, via: str = "") -> dict[str, Any] | None:
        """Attacca un motivo scritto alla verifica rossa piu' insistente.

        **Una sola.** E' la differenza con il vecchio ``clear_red_command``: li'
        una frase archiviava tutto il registro, qui archivia la verifica che i
        messaggi hanno nominato, e le altre restano dove sono a farsi vedere.
        """
        registro = self.verification
        if registro is None or not hasattr(registro, "giustifica"):
            # Senza registro l'unica cosa che c'e' e' ``red_command``: si spegne
            # quella, che e' quanto il vecchio codice faceva comunque.
            spento = self.red_command
            self.red_command = None
            return {"comando": spento, "identita": spento, "motivo": motivo,
                    "via": via} if spento else None
        verifica = registro.giustifica(None, motivo, via)
        if verifica is None:
            return None
        pendenti = registro.pendenti
        self.red_command = pendenti[0].comando if pendenti else None
        return verifica.to_dict()

    @property
    def base(self) -> Path:
        return Path(self.workspace).resolve()

    def touch(self, path: Path) -> str:
        try:
            rel = path.resolve().relative_to(self.base).as_posix()
        except ValueError:
            rel = str(path)
        # Il banco di prova non e' il progetto: elencarlo fra i file toccati
        # farebbe sembrare modificato del lavoro che nessuno ha chiesto.
        if not is_scratch_path(rel):
            self.touched_files.add(rel)
        return rel

    def memories_changed(self) -> bool:
        """True se il cambiamento e' arrivato dove doveva.

        Il gancio puo' non esserci (sotto-turni, test) e allora non c'e' niente
        da salvare: e' un successo. Se c'e' e torna ``False``, il salvataggio e'
        fallito e chi ha chiamato deve dirlo invece di rispondere "ok".
        """
        if not self.on_memories_changed:
            return True
        return self.on_memories_changed(self.memories) is not False

    def plan_changed(self) -> None:
        if self.on_plan_changed:
            self.on_plan_changed(self.plan)

    def notes_changed(self) -> None:
        if self.on_notes_changed:
            self.on_notes_changed(self.notes)

    def progetto_memoria_changed(self) -> None:
        if self.on_progetto_memoria_changed:
            self.on_progetto_memoria_changed(self.progetto_memoria)


# ---------------------------------------------------------------------------
# Sandbox
# ---------------------------------------------------------------------------


# --- allegati ---------------------------------------------------------------
# I file che l'utente allega alla chat finiscono in una sottocartella del
# workspace: cosi' l'agente li raggiunge con i tool che ha gia' (read_file,
# search_files) senza allargare il sandbox, e restano visibili in Esplora
# risorse anche a chat chiusa.
ATTACHMENTS_DIR = "allegati"
ATTACHMENT_MAX_BYTES = 25 * 1024 * 1024
_UNSAFE_NAME = re.compile(r"[^\w.\- ]", re.UNICODE)


def safe_attachment_name(filename: str) -> str:
    """Nome di file innocuo: niente cartelle, niente caratteri di controllo.

    Il nome arriva dal browser, quindi e' input non fidato: ``../../.bashrc``
    o un nome con separatori di percorso non deve poter uscire dalla cartella
    degli allegati.
    """
    base = Path(str(filename or "").replace("\\", "/")).name
    cleaned = _UNSAFE_NAME.sub("_", base).strip(" .")
    return (cleaned or "allegato")[:120]


def store_attachment(workspace: str | Path, filename: str, data: bytes) -> dict[str, Any]:
    """Salva un allegato, senza mai sovrascrivere un file gia' presente."""
    if len(data) > ATTACHMENT_MAX_BYTES:
        raise WorkspaceError(
            f"'{filename}' supera il limite di "
            f"{ATTACHMENT_MAX_BYTES // (1024 * 1024)} MB per allegato."
        )
    folder = resolve_path(workspace, ATTACHMENTS_DIR)
    folder.mkdir(parents=True, exist_ok=True)

    name = safe_attachment_name(filename)
    stem, suffix = Path(name).stem, Path(name).suffix
    # Exclusive creation is both the collision check and the write boundary.
    # exists()+write_bytes() overwrote concurrent uploads and followed dangling
    # symlinks planted at a candidate filename.
    for counter in range(10_000):
        target = folder / (name if counter == 0 else f"{stem}-{counter}{suffix}")
        try:
            with target.open("xb") as stream:
                stream.write(data)
            break
        except FileExistsError:
            continue
    else:
        raise WorkspaceError("Troppi allegati con lo stesso nome: usa un altro nome.")
    return {
        "name": target.name,
        "path": f"{ATTACHMENTS_DIR}/{target.name}",
        "size": len(data),
        "added_at": time.time(),
    }


# --- il test e' la specifica -------------------------------------------------
# Osservato con qwen3.5: davanti a una verifica rossa il modello ragiona
# "devo correggere il test o la funzione" e sceglie il test, riscrivendolo in
# una tautologia (`assert len(scarta([1,2,3,4,5], k=0.5)) <= 5` su una lista di
# 5 elementi). Il comando torna verde e non misura piu' niente.
#
# La prima versione di questa guardia bloccava l'intero file finche' c'era una
# verifica rossa. Troppo grossolana, e due sessioni lo hanno dimostrato:
#   - cinque rifiuti di fila per aggiungere un `import` mancante, che non
#     indebolisce nessuna specifica (e la guardia stessa, non lasciando altra
#     strada, spingeva il modello verso l'indebolimento di un'asserzione);
#   - quattro rifiuti su un file di test che l'agente aveva scritto lui stesso
#     cinque messaggi prima, su una specifica che l'utente non aveva dato: li'
#     non c'era nessuna specifica dell'utente da proteggere.
#
# Quindi la guardia oggi lavora a due livelli:
#   1. Esenzione per autore: i file di test creati dall'agente in questa
#      sessione non sono la specifica dell'utente, e restano suoi da correggere.
#   2. Livello asserzione: passa tutto cio' che aggiunge (import, fixture,
#      nuovi test, rinomine), si blocca solo cio' che toglie o cambia
#      un'asserzione gia' presente, o che marca un test come skip/xfail.
#
# L'uscita di sicurezza resta quella giusta: se il test e' davvero sbagliato,
# la decisione e' dell'utente, non dell'agente.
_TEST_FILE_RE = re.compile(r"(^|/)(test_[^/]+\.py|[^/]+_test\.py|conftest\.py)$", re.I)

# Cosa consideriamo "asserzione": l'assert nudo, gli helper di unittest e i
# blocchi pytest.raises/warns, che sono asserzioni a tutti gli effetti (togliere
# un `with pytest.raises(ValueError)` cambia la specifica esattamente come
# togliere un assert).
_ASSERT_RE = re.compile(
    r"^(assert\b|self\.assert[A-Za-z]*\s*\(|"
    r"(with\s+)?pytest\.(raises|warns|deprecated_call)\b|"
    r"(with\s+)?self\.assertRaises\b)"
)
_SKIP_MARKER_RE = re.compile(r"@\s*pytest\.mark\.(skip|skipif|xfail)\b")


# --- richieste di sola lettura ----------------------------------------------
# Osservato: "Analizza la complessita' di X, individua i problemi di precisione,
# suggerisci come ottimizzarla" -- tre verbi, tutti di sola lettura. Il modello
# ha scritto l'analisi e poi, nello stesso messaggio, "Implemento una versione
# ottimizzata", lasciando sul disco una funzione nuova e rotta che nessuno
# aveva chiesto. Il deliverable di una domanda e' una risposta.
#
# L'euristica sbaglia volentieri in una sola direzione: se c'e' anche solo il
# sospetto che l'utente voglia una modifica, non si blocca niente. Un falso
# negativo e' lo status quo; un falso positivo interrompe del lavoro legittimo.
_ANALYTIC_RE = re.compile(
    r"\b(analizza|analizzami|spiega|spiegami|spiegare|valuta|valutami|descrivi|"
    r"confronta|individua|suggerisci|consigli|illustra|riassumi|riassumimi|"
    r"commenta|esamina|revisiona|critica|"
    r"cosa\s+fa|come\s+funziona|quali\s+sono|che\s+differenza|perche'|perché|"
    r"analy[sz]e|explain|describe|compare|summari[sz]e|review|what\s+does)\b",
    re.I,
)

# Solo forme *imperative*: e' la distinzione che salva il caso reale. In
# "suggerisci come ottimizzarla" il verbo di modifica e' all'infinito, ed e'
# l'oggetto del suggerimento, non un ordine. "ottimizzala" invece lo e'.
_MUTATING_RE = re.compile(
    r"\b(crea|crealo|creala|scrivi|scrivimi|aggiungi|aggiungici|modifica|modificalo|"
    r"modificala|correggi|correggilo|correggila|sistemalo|sistemala|rinomina|"
    r"implementa|implementalo|implementala|rifattorizza|refactor|cancella|elimina|"
    r"rimuovi|sostituisci|ottimizza|ottimizzalo|ottimizzala|applica|aggiorna|"
    r"estendi|completa|genera|installa|rendi|trasforma|converti|migra|"
    r"fai\s+passare|falli\s+passare|fallo\s+passare|"
    r"create|write|add|fix|implement|refactor|rename|remove|delete|optimi[sz]e)\b",
    re.I,
)


def looks_like_readonly_request(text: str) -> bool:
    """La richiesta chiede di capire, non di cambiare?"""
    body = str(text or "")
    if not body.strip():
        return False
    return bool(_ANALYTIC_RE.search(body)) and not _MUTATING_RE.search(body)


# --- il banco di prova --------------------------------------------------------
# Vietare la scrittura durante un'analisi impedisce il danno, non l'errore.
# Misurato: bloccato dal divieto, il modello ha risposto a parole -- giusto -- ma
# nella risposta ha proposto una funzione che reintroduceva, in un blocco di
# codice, esattamente il bug che aveva appena passato quindici messaggi a
# correggere. Nessuno l'aveva eseguita, quindi nessuno se n'era accorto.
#
# Il codice dentro una risposta non e' verificato da niente. Qui gli si da' un
# posto dove provarlo: una cartella sua, dentro il workspace perche' il
# container monta solo quello, ma con il punto davanti -- e quindi gia' invisibile
# a list_files, search_files e all'albero nell'intestazione -- e svuotata
# all'inizio di ogni analisi. Cosi' il modello puo' proporre solo codice che ha
# visto girare, senza che il progetto dell'utente si sporchi.
SCRATCH_DIR = ".analisi"
# `*` dentro un .gitignore della cartella stessa: git la ignora per intero senza
# che si debba toccare il .gitignore del progetto, che e' roba dell'utente.
_SCRATCH_GITIGNORE = "*\n"


def normalise_rel(relative_path: str) -> str:
    """Percorso in forma canonica: separatori posix, senza './' iniziali.

    Non si usa ``lstrip("./")``: lstrip toglie *caratteri*, non un prefisso, e
    su '.analisi/prova.py' mangerebbe anche il punto della cartella.
    """
    path = str(relative_path or "").replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    path = path.lstrip("/")
    # '.analisi/../m.py' e' m.py, non un file del banco di prova.
    return posixpath.normpath(path) if path else ""


def is_scratch_path(relative_path: str) -> bool:
    return normalise_rel(relative_path).split("/")[0] == SCRATCH_DIR


def ensure_scratch(ctx: ToolContext) -> Path:
    """Crea il banco di prova se non c'e' ancora. Idempotente."""
    folder = ctx.base / SCRATCH_DIR
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / ".gitignore"
    if not marker.exists():
        try:
            marker.write_text(_SCRATCH_GITIGNORE, encoding="utf-8")
        except OSError:
            pass
    return folder


def reset_scratch(ctx: ToolContext) -> None:
    """Svuota il banco di prova. Chiamato all'inizio di ogni analisi.

    Il controllo sul nome non e' pedanteria: qui si cancella ricorsivamente, e
    l'unico modo per cui possa essere sicuro e' che il percorso sia davvero
    ``<workspace>/.analisi`` e non un simbolico che punta altrove.
    """
    folder = ctx.base / SCRATCH_DIR
    try:
        resolved = folder.resolve()
        if resolved.name != SCRATCH_DIR or resolved.parent != ctx.base.resolve():
            return
        if resolved.is_dir():
            shutil.rmtree(resolved)
    except OSError:
        pass


def fuori_perimetro(perimetro: tuple[str, ...] | None, filepath: str) -> bool:
    """Il percorso esce dal perimetro di un lavoratore? Il banco di prova no, mai."""
    if perimetro is None or is_scratch_path(filepath):
        return False
    rel = posixpath.normpath(str(filepath or "").replace("\\", "/"))
    return not any(fnmatch.fnmatchcase(rel, g) or rel == g.rstrip("/")
                   or rel.startswith(g.rstrip("/*") + "/") for g in perimetro)


def _refuse_readonly_write(ctx: ToolContext, filepath: str) -> str | None:
    """Errore da restituire se si scrive il disco durante una richiesta di analisi
    o fuori dal perimetro di un lavoratore."""
    if fuori_perimetro(ctx.perimetro, filepath):
        return _err(
            f"'{filepath}' e' fuori dal tuo perimetro: puoi scrivere solo in "
            + ", ".join(ctx.perimetro or ()) + ".",
            hint="Se serve davvero cambiarlo, dillo nel referto: lo fara' chi ti ha chiamato.",
        )
    if not ctx.readonly_request or is_scratch_path(filepath):
        return None
    return _err(
        f"La richiesta era di analizzare, non di cambiare: scrivere "
        f"'{filepath}' non e' quello che ti e' stato chiesto. Il risultato di "
        "una domanda e' una risposta.",
        hint=(
            f"Se vuoi provare un'idea prima di proporla, scrivila sotto "
            f"'{SCRATCH_DIR}/' ed eseguila: quella cartella e' tua, non fa parte "
            "del progetto e viene svuotata ad ogni analisi. Il codice che metti "
            "nella risposta e' meglio che tu l'abbia visto girare. Poi rispondi "
            "a parole: le modifiche al progetto le proponi nella riga 'Poi:', "
            "oppure le chiedi con ask_user_question."
        ),
    )


# --- copertura del codice nuovo ----------------------------------------------
# Osservato: il modello aggiunge `media_mobile_pesata_stream`, non le scrive
# nemmeno un test, lancia `pytest test_media_mobile.py` (che esercita tutt'altra
# funzione), ottiene 10 passed e dichiara "lavoro completato". La barra verde
# non misurava una riga del codice nuovo.
#
# E' la stessa frode dell'asserzione indebolita, per una strada che nessuna
# guardia copriva: non ha toccato nessun test, quindi non c'era niente da
# bloccare. Qui non si blocca: si nega la chiusura in silenzio.
_DEF_RE = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_]\w*)", re.M)


def public_symbols(source: str) -> set[str]:
    """Nomi di funzioni e classi pubbliche definite in un sorgente."""
    return {n for n in _DEF_RE.findall(source or "") if not n.startswith("_")}


def record_new_symbols(ctx: ToolContext, relative_path: str, before: str, after: str) -> None:
    """Annota i simboli pubblici comparsi in un file di codice in questo turno."""
    if (
        looks_like_test_file(relative_path)
        or is_scratch_path(relative_path)
        or not relative_path.endswith(".py")
    ):
        return
    for name in public_symbols(after) - public_symbols(before):
        ctx.new_symbols[name] = relative_path


def uncovered_symbols(ctx: ToolContext) -> list[tuple[str, str]]:
    """(simbolo, file) aggiunti in questo turno che nessun test nomina.

    Cerca il nome per sottostringa nei file di test del workspace: grossolano,
    ma il falso positivo qui costa solo un sollecito in meno, mai uno di troppo.
    """
    if not ctx.new_symbols:
        return []
    testo = []
    try:
        for path in ctx.base.rglob("*.py"):
            try:
                rel = path.relative_to(ctx.base).as_posix()
            except ValueError:
                continue
            # Un test buttato giu' nel banco di prova non copre il progetto.
            if looks_like_test_file(rel) and not is_scratch_path(rel):
                try:
                    testo.append(path.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    continue
    except OSError:
        return []
    tutti_i_test = "\n".join(testo)
    return [(n, f) for n, f in sorted(ctx.new_symbols.items()) if n not in tutti_i_test]


# Comandi che *misurano* il progetto, distinti da quelli che lo ispezionano.
# `ls`, `cat`, `grep` tornano 0 anche quando non hanno verificato niente:
# trattarli come verifiche verdi farebbe chiudere il turno a meta' lavoro.
_VERIFICATION_RE = re.compile(
    r"\b("
    r"pytest|py_compile|unittest|nose2|tox|"
    r"ruff|flake8|pylint|mypy|pyright|black\s+--check|"
    r"npm\s+(run\s+)?(test|lint|build)|yarn\s+(test|lint|build)|pnpm\s+(test|lint|build)|"
    r"jest|vitest|eslint|tsc|"
    r"cargo\s+(test|check|clippy|build)|go\s+(test|vet|build)|"
    r"make\s+(test|check|lint|build)|gradle\s+test|mvn\s+test|dotnet\s+test"
    r")\b",
    re.I,
)


def looks_like_verification(command: str) -> bool:
    """Il comando misura il progetto (test, lint, type-check, build)?"""
    return bool(_VERIFICATION_RE.search(str(command or "")))


def looks_like_test_file(relative_path: str) -> bool:
    path = str(relative_path or "").replace("\\", "/")
    if _TEST_FILE_RE.search(path):
        return True
    # Anche un file qualunque dentro tests/ e' materiale di specifica.
    return any(part in {"tests", "test"} for part in path.split("/")[:-1])


def _logical_lines(source: str) -> list[str]:
    """Righe con le continuazioni ricongiunte, cosi' un assert su piu' righe
    resta una cosa sola.

    Non e' un parser: ``old_string`` e' un frammento, spesso non compilabile da
    solo, quindi ``ast`` non e' un'opzione. Bilanciare le parentesi e' pero'
    sufficiente per il caso che conta.
    """
    out: list[str] = []
    buffer = ""
    depth = 0
    for raw in (source or "").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            if depth == 0:
                continue
        buffer = f"{buffer} {stripped}".strip() if buffer else stripped
        depth += stripped.count("(") + stripped.count("[") + stripped.count("{")
        depth -= stripped.count(")") + stripped.count("]") + stripped.count("}")
        if depth <= 0 and not stripped.endswith("\\"):
            out.append(re.sub(r"\s+", " ", buffer))
            buffer, depth = "", 0
    if buffer:
        out.append(re.sub(r"\s+", " ", buffer))
    return out


def assertion_signatures(source: str) -> Counter[str]:
    """Multinsieme delle asserzioni presenti in un pezzo di codice.

    Il confronto e' testuale di proposito: cambiare il valore atteso di un
    assert *e'* cambiare la specifica, ed e' esattamente la mossa che vogliamo
    intercettare. Riformattare un assert conta come cambiarlo: e' un falso
    positivo raro, e il messaggio di rifiuto spiega come uscirne.
    """
    found: Counter[str] = Counter()
    for line in _logical_lines(source):
        if _ASSERT_RE.match(line):
            found[line] += 1
    return found


def _skip_markers(source: str) -> int:
    return len(_SKIP_MARKER_RE.findall(source or ""))


def _weakening(before: str, after: str) -> tuple[list[str], bool]:
    """(asserzioni perse, e' stato aggiunto uno skip/xfail)."""
    lost = assertion_signatures(before) - assertion_signatures(after)
    return list(lost.elements()), _skip_markers(after) > _skip_markers(before)


def _refuse_test_edit(
    ctx: ToolContext, filepath: str, before: str = "", after: str = ""
) -> str | None:
    """Errore da restituire se la modifica indebolisce un test dell'utente.

    ``before``/``after`` sono i due lati del confronto: per ``edit_file`` sono
    ``old_string``/``new_string``, per ``write_file`` il contenuto attuale del
    file e quello nuovo.
    """
    if not ctx.red_command or not looks_like_test_file(filepath):
        return None

    # Stessa chiave usata da ctx.touch, altrimenti './test_x.py' e 'test_x.py'
    # sembrerebbero due file diversi e l'esenzione non scatterebbe.
    try:
        rel = resolve_path(ctx.workspace, filepath).resolve().relative_to(ctx.base).as_posix()
    except (WorkspaceError, ValueError, OSError):
        rel = normalise_rel(filepath)

    if rel in ctx.authored_tests:
        # Test scritto dall'agente in questa sessione: non e' la specifica
        # dell'utente, e' materiale suo. Se si e' contraddetto da solo deve
        # poterlo sistemare, non restare in stallo.
        return None

    lost, skipped = _weakening(before, after)
    if not lost and not skipped:
        return None

    ctx.test_guard_refusals[rel] = ctx.test_guard_refusals.get(rel, 0) + 1
    tentativi = ctx.test_guard_refusals[rel]

    if skipped and not lost:
        motivo = (
            f"la modifica marca un test di '{filepath}' come skip/xfail mentre "
            f"la verifica `{ctx.red_command}` e' ancora rossa: spegnere un test "
            "non e' farlo passare."
        )
    else:
        elenco = "\n".join(f"  - {a[:160]}" for a in lost[:4])
        extra = f"\n  ... e altre {len(lost) - 4}" if len(lost) > 4 else ""
        motivo = (
            f"la modifica toglie o cambia {len(lost)} asserzione/i di "
            f"'{filepath}' mentre la verifica `{ctx.red_command}` e' ancora "
            f"rossa:\n{elenco}{extra}\n"
            "Cambiare cio' che il test si aspetta significa cambiare la "
            "specifica per farla combaciare con il codice."
        )

    if tentativi >= 2:
        hint = (
            f"E' la {tentativi}a volta che provi a indebolire questo test: "
            "quello che stai facendo non funzionera' al prossimo tentativo. "
            "Fermati adesso e usa ask_user_question, spiegando quale "
            "asserzione ritieni sbagliata e perche'. Non e' una decisione tua."
        )
    else:
        hint = (
            "Correggi il codice, non il test, poi riesegui lo stesso comando. "
            "Puoi comunque modificare questo file per aggiungere import, "
            "fixture o nuovi test: e' bloccato solo cio' che toglie o cambia "
            "un'asserzione esistente. Se sei convinto che sia il test a essere "
            "sbagliato, fermati e chiedilo all'utente con ask_user_question."
        )
    return _err(motivo, hint=hint)


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
# Tetti volutamente stretti: un'immagine costa molto piu' contesto del suo peso
# in byte, e su una scheda da 8 GB la finestra e' la risorsa scarsa.
MAX_IMAGES_IN_CONTEXT = 4
MAX_IMAGE_BYTES = 4 * 1024 * 1024


def is_image(name: str) -> bool:
    return Path(str(name or "")).suffix.lower() in IMAGE_SUFFIXES


def load_images_b64(
    workspace: str | Path,
    entries: list[dict[str, Any]],
    *,
    limit: int = MAX_IMAGES_IN_CONTEXT,
) -> tuple[list[str], list[str]]:
    """Allegati immagine pronti per il campo ``images`` di Ollama.

    Restituisce ``(immagini_base64, scartate)``. Si scartano silenziosamente
    solo i file illeggibili; quelle escluse per numero o dimensione tornano
    nella seconda lista, perche' l'utente deve sapere che non sono in contesto.
    """
    import base64

    taken: list[str] = []
    skipped: list[str] = []
    for entry in entries:
        name = str(entry.get("name") or "")
        if not is_image(name):
            continue
        if len(taken) >= limit:
            skipped.append(name)
            continue
        try:
            path = resolve_path(workspace, str(entry.get("path") or ""))
            with path.open("rb") as stream:
                data = stream.read(MAX_IMAGE_BYTES + 1)
        except (WorkspaceError, OSError):
            skipped.append(name)
            continue
        if len(data) > MAX_IMAGE_BYTES:
            skipped.append(name)
            continue
        taken.append(base64.b64encode(data).decode("ascii"))
    return taken, skipped


def _read_text_bounded(path: Path, *, errors: str = "replace") -> str:
    """Read only regular, bounded files; growth during the read remains bounded."""
    metadata = path.stat()
    if not stat.S_ISREG(metadata.st_mode):
        raise WorkspaceError("Il percorso non e' un file regolare.")
    if metadata.st_size > MAX_TEXT_FILE_BYTES:
        raise WorkspaceError(
            f"Il file supera il limite di {MAX_TEXT_FILE_BYTES // (1024 * 1024)} MiB.",
            hint="Usa un comando mirato per estrarre una porzione in un file piu' piccolo.",
        )
    with path.open("rb") as stream:
        data = stream.read(MAX_TEXT_FILE_BYTES + 1)
    if len(data) > MAX_TEXT_FILE_BYTES:
        raise WorkspaceError("Il file e' cresciuto oltre il limite durante la lettura.")
    return data.decode("utf-8", errors=errors).replace("\r\n", "\n").replace("\r", "\n")


def _stile_a_capo(path: Path) -> str:
    """CRLF se ogni a capo del file e' CRLF, altrimenti LF."""
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_TEXT_FILE_BYTES + 1)
    except OSError:
        return "\n"
    crlf = data.count(b"\r\n")
    return "\r\n" if crlf and crlf == data.count(b"\n") else "\n"


def _con_a_capo(testo: str, a_capo: str) -> str:
    return testo.replace("\n", a_capo) if a_capo != "\n" else testo


def _is_probably_binary(path: Path) -> bool:
    if path.suffix.lower() in BINARY_SUFFIXES:
        return True
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return True
        with open(path, "rb") as fh:
            return b"\0" in fh.read(2048)
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Implementazioni
# ---------------------------------------------------------------------------


def _da_saltare(nome: str) -> bool:
    """Voci che nessun walk dell'harness mostra al modello.

    Vale per ``list_files``, ``find``, ``grep_files`` e l'header d'ambiente. I
    quattro seguivano tre politiche diverse: ``list_files`` aveva
    ``nome in IGNORED_DIRS or nome.startswith(".") and entry.is_dir()``, che per
    la precedenza di ``and`` su ``or`` significa "salta i dot-file solo se sono
    anche cartelle" -- cioe' mai. I ``.env`` e i ``.progetto.json`` finivano
    nell'elenco mentre l'header d'ambiente li nascondeva: due risposte diverse
    alla stessa domanda, date allo stesso modello nello stesso turno.
    """
    return nome in IGNORED_DIRS or nome.startswith(".")


def _glob_combacia(rel: str, nome: str, glob: str) -> bool:
    """Il file passa il filtro ``glob`` di ``search_files``?

    Un glob senza ``/`` vale sul nome, a qualunque profondita' (com'era). Uno
    con la ``/`` vale sul percorso relativo alla cartella cercata: prima si
    confrontava anche quello col solo nome, e ``scadenze/*.py`` non combaciava
    mai. Nel bench del 17/12/2026 il modello ha avuto quattro "nessuna
    corrispondenza" su file che esistevano, e ha concluso che le classi
    segnalate dalla copertura non c'erano.
    """
    g = (glob or "*").strip()
    if g.startswith("./"):
        g = g[2:]
    g = g or "*"
    if "/" not in g:
        return fnmatch.fnmatch(nome, g)
    return fnmatch.fnmatch(rel, g) or (g.startswith("**/") and fnmatch.fnmatch(rel, g[3:]))


def _cerca_per_nome(ctx: ToolContext, root: Path, subfolder: str, pattern: str) -> str:
    """Percorsi che corrispondono a un modello di nome, a qualunque profondita'.

    Ordinati per data di modifica, i piu' recenti prima: su un progetto vero
    "l'ultimo file che ho toccato" e' quasi sempre quello che interessa, e
    metterlo in cima significa che il troncamento taglia via il resto.
    """
    trovati: list[tuple[float, str]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _da_saltare(d)]
        for name in filenames:
            if _da_saltare(name) or not fnmatch.fnmatch(name, pattern):
                continue
            fpath = Path(dirpath) / name
            try:
                mtime = fpath.stat().st_mtime
            except OSError:
                mtime = 0.0
            trovati.append((mtime, fpath.relative_to(root).as_posix()))
    trovati.sort(reverse=True)
    tetto = ctx.budgets.list_files_max_entries
    percorsi = [rel for _, rel in trovati[:tetto]]
    return _ok(
        {
            "subfolder": subfolder,
            "pattern": pattern,
            "match_count": len(trovati),
            "truncated": len(trovati) > tetto,
            "files": percorsi or ["(nessun file corrisponde)"],
        }
    )


def tool_list_files(
    ctx: ToolContext, subfolder: str = ".", depth: int = 2, pattern: str = ""
) -> str:
    """Albero compatto della cartella, ignorando rumore e binari.

    Con ``pattern`` cambia mestiere: invece dell'albero restituisce i percorsi
    che corrispondono a quel modello di nome, cercati a **qualunque
    profondita'**. E' la domanda "dove sono i test?" o "quali file .csv ci sono
    qui dentro", che senza questa strada si risponde solo camminando l'albero a
    mano e indovinando -- cioe' con piu' chiamate e piu' contesto speso per
    scartare quello che non interessa.
    """
    try:
        root = resolve_path(ctx.workspace, subfolder)
    except WorkspaceError as exc:
        return _err(str(exc))
    if not root.exists():
        return _err(
            f"La cartella '{subfolder}' non esiste.",
            hint="Chiama list_files con subfolder='.' per vedere la radice.",
        )
    if root.is_file():
        return _err(
            f"'{subfolder}' e' un file, non una cartella.",
            hint="Usa read_files per leggerne il contenuto.",
        )

    if pattern:
        return _cerca_per_nome(ctx, root, subfolder, pattern)

    depth = max(1, min(int(depth or 1), 4))
    lines: list[str] = []
    n_entries = 0
    truncated = False

    def walk(directory: Path, prefix: str, level: int) -> None:
        nonlocal n_entries, truncated
        if level > depth or truncated:
            return
        try:
            entries = sorted(
                directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower())
            )
        except OSError:
            return
        for entry in entries:
            if n_entries >= ctx.budgets.list_files_max_entries:
                truncated = True
                return
            if _da_saltare(entry.name):
                continue
            n_entries += 1
            if entry.is_dir():
                lines.append(f"{prefix}{entry.name}/")
                walk(entry, prefix + "  ", level + 1)
            else:
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                lines.append(f"{prefix}{entry.name}  ({size:,} B)")

    walk(root, "", 1)
    tree = "\n".join(lines) if lines else "(cartella vuota)"
    return _ok(
        {
            "folder": subfolder,
            "depth": depth,
            "entries": n_entries,
            "truncated": truncated,
            "tree": truncate_lines(tree, ctx.budgets.list_files_max_entries, label="albero file"),
        }
    )


def tool_read_file(
    ctx: ToolContext,
    filepath: str,
    start_line: int | None = None,
    end_line: int | None = None,
) -> str:
    """Legge un file, opzionalmente un intervallo di righe (risparmia contesto)."""
    try:
        path = resolve_path(ctx.workspace, filepath)
    except WorkspaceError as exc:
        return _err(str(exc))
    if not path.exists():
        return _err(
            f"Il file '{filepath}' non esiste.",
            hint="Chiama list_files per verificare il nome esatto prima di riprovare.",
        )
    if path.is_dir():
        return _err(f"'{filepath}' e' una cartella.", hint="Usa list_files.")
    if is_image(filepath) and ctx.vede_immagini:
        return immagini_mod.leggi_immagine(ctx, path, filepath)
    if _is_probably_binary(path):
        return _err(
            f"'{filepath}' sembra un file binario e non e' leggibile come testo.",
            hint="Il modello in uso non legge le immagini." if is_image(filepath) else "",
        )

    try:
        text = _read_text_bounded(path)
    except (OSError, WorkspaceError) as exc:
        return _err(f"Impossibile leggere '{filepath}': {exc}")

    # Rilettura di un file non toccato: e' il caso piu' frequente del ciclo
    # leggi -> modifica -> verifica -> rileggi, e rimandare 6.000 caratteri
    # identici a quelli di tre passi fa e' il singolo spreco piu' grosso che
    # resta. Trenta token bastano a dire "e' quello di prima".
    #
    # Si risponde cosi' solo per una lettura **intera** e solo se il contenuto
    # e' ancora nel contesto: con start_line/end_line il modello sta chiedendo
    # una porzione diversa, e dopo una compattazione il testo non c'e' piu'.
    digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]
    rel_key = path.resolve().as_posix()
    seen = ctx.read_cache.get(rel_key)
    still_in_context = (
        seen is not None
        and seen[0] == digest
        and ctx.step - seen[1] < ctx.budgets.tool_result_full_window
    )
    if not (start_line or end_line) and still_in_context:
        ctx.touch(path)
        return _ok(
            {
                "filepath": filepath,
                "status": "invariato",
                "note": (
                    "Contenuto identico alla lettura precedente in questa "
                    "conversazione: usa quello, e' ancora valido."
                ),
            }
        )

    # ``splitlines`` e non ``count("\n") + 1``: quest'ultimo conta una riga in
    # piu' per ogni file che finisce con un a capo -- cioe' per quasi tutti. E'
    # il numero su cui il modello calcola ``start_line``/``end_line`` per la
    # lettura successiva, quindi sbagliarlo di uno significa chiedere una riga
    # che non esiste e ricevere un intervallo vuoto.
    total_lines = len(text.splitlines())
    sliced = False
    if start_line or end_line:
        all_lines = text.splitlines()
        lo = max(int(start_line or 1), 1) - 1
        hi = min(int(end_line or len(all_lines)), len(all_lines))
        text = "\n".join(all_lines[lo:hi])
        sliced = True

    truncated_text = smart_truncate(
        text, ctx.budgets.read_file_max_chars, label=f"contenuto di {filepath}"
    )
    if not sliced and truncated_text == text:
        ctx.read_cache[rel_key] = (digest, ctx.step)
    rel = ctx.touch(path)
    ctx.known_files.add(rel)
    return _ok(
        {
            "filepath": filepath,
            "total_lines": total_lines,
            "range": f"{start_line or 1}-{end_line or total_lines}" if sliced else "intero file",
            "truncated": len(truncated_text) != len(text),
            "content": truncated_text,
        }
    )


def tool_write_file(ctx: ToolContext, filepath: str, content: str = "") -> str:
    """Crea o sovrascrive integralmente un file."""
    refusal = _refuse_readonly_write(ctx, filepath)
    if refusal:
        return refusal
    if not filepath or not str(filepath).strip():
        return _err(
            "Parametro 'filepath' mancante.",
            hint="write_file richiede sia 'filepath' sia 'content'.",
        )
    try:
        path = resolve_path(ctx.workspace, filepath)
    except WorkspaceError as exc:
        return _err(str(exc))

    existed = path.exists()
    if existed:
        try:
            rel_existing = path.resolve().relative_to(ctx.base).as_posix()
        except ValueError:
            rel_existing = str(path)
        if rel_existing not in ctx.known_files:
            # "Guarda prima di agire", reso obbligatorio invece che consigliato.
            # Sovrascrivere un file mai letto e' l'unico modo in cui l'agente
            # puo' distruggere lavoro esistente in un colpo solo, ed e' proprio
            # cio' che un modello piccolo fa quando ha fretta.
            return _err(
                f"'{filepath}' esiste gia' e non l'hai ancora letto in questa "
                "conversazione: sovrascriverlo ne cancellerebbe il contenuto.",
                hint=(
                    f"Chiama prima read_files su '{filepath}'. Se ti serve solo "
                    "cambiare una parte, usa edit_files: e' piu' sicuro e costa "
                    "molti meno token."
                ),
            )

    # Il confronto e' fra le asserzioni gia' sul disco e quelle nel contenuto
    # nuovo: riscrivere un file di test perdendone dei pezzi e' la variante
    # piu' distruttiva della mossa che vogliamo impedire.
    previous_text = ""
    if existed:
        try:
            # ``errors="replace"``: il ``except OSError`` qui attorno non
            # copre ``UnicodeDecodeError``, che e' una ValueError. Un file
            # salvato in latin-1 faceva uscire l'eccezione dal tool e arrivare
            # al dispatch come "errore interno".
            previous_text = _read_text_bounded(path)
        except (OSError, WorkspaceError) as exc:
            return _err(f"Impossibile verificare il contenuto prima di scrivere '{filepath}': {exc}")
    refusal = _refuse_test_edit(ctx, filepath, previous_text, content or "")
    if refusal:
        return refusal
    verdetto = sintassi.valuta(
        filepath, previous_text if existed else None, content or "", ctx.sintassi_insistite
    )
    if verdetto.rifiuta and verdetto.errore is not None:
        return sintassi.rifiuto(filepath, verdetto.errore)

    try:
        previous_size = path.stat().st_size if existed else 0
        if is_scratch_path(filepath):
            # Crea la cartella con il suo .gitignore: il banco di prova non deve
            # mai comparire in `git status` del progetto dell'utente.
            ensure_scratch(ctx)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, content or "")
    except OSError as exc:
        return _err(f"Scrittura fallita su '{filepath}': {exc}")

    rel = ctx.touch(path)
    ctx.known_files.add(rel)
    record_new_symbols(ctx, rel, previous_text, content or "")
    if not existed and looks_like_test_file(rel):
        # Da qui in poi questo test e' roba sua: puo' correggerlo.
        ctx.authored_tests.add(rel)
    esito: dict[str, Any] = {
        "status": "ok",
        "action": "sovrascritto" if existed else "creato",
        "filepath": rel,
        "bytes_before": previous_size,
        "bytes_after": len((content or "").encode("utf-8")),
        "sha256": hashlib.sha256((content or "").encode("utf-8")).hexdigest(),
        "lines": (content or "").count("\n") + 1,
    }
    if verdetto.errore is not None:
        # Scritto lo stesso (file nuovo, gia' rotto, o insistenza): il modello
        # deve saperlo adesso, non dal traceback di un test fra tre passi.
        esito["avviso_sintassi"] = verdetto.errore.come_dict()
    return _ok(esito)


@dataclass
class _Sostituzione:
    """Il risultato di una sostituzione calcolata in memoria, non ancora scritta."""

    nuovo_testo: str
    inizio: int
    sostituto: str
    quante: int
    tollerante: aggancio.Aggancio | None = None


def _calcola_sostituzione(
    filepath: str, text: str, old_string: str, new_string: str, replace_all: bool,
) -> _Sostituzione | str:
    """Dove e come ``old_string`` diventa ``new_string`` in ``text``, o il rifiuto.

    Separata da ``tool_edit_file`` perche' ``edit_files`` applica piu'
    sostituzioni allo stesso testo in memoria prima di scrivere: le regole di
    aggancio, ambiguita' e rientro devono essere le stesse, in una copia sola.
    """
    occurrences = text.count(old_string)
    if not occurrences and (puliti := senza_numeri(old_string, new_string or "")):
        # Copiato dalla lettura con i numeri di riga davanti.
        old_string, new_string = puliti
        occurrences = text.count(old_string)
    # Aggancio tollerante (``core/aggancio.py``): solo spazi, solo tratto unico.
    tollerante: aggancio.Aggancio | None = None
    if occurrences and not replace_all and aggancio.dentro_il_rientro(text, old_string):
        # Trovato, ma a meta' degli spazi iniziali: e' un rientro sbagliato, non
        # un frammento voluto. Se l'aggancio a righe intere e' unico vale quello;
        # se no, niente modifica: la sostituzione come sottostringa lascerebbe
        # davanti gli spazi non coperti e sbaglierebbe il rientro della riga
        # (sui file non Python nessuna guardia di sintassi lo vedrebbe).
        agganci, modo = aggancio.cerca(text, old_string, new_string or "")
        if len(agganci) == 1 and modo == "rientro":
            tollerante = agganci[0]
            occurrences = 1
        else:
            return _err(
                f"'old_string' in '{filepath}' comincia a meta' del rientro di una riga: "
                "sostituirlo cosi' sbaglierebbe l'indentazione, e il rientro di new_string "
                "non e' coerente ne' con old_string ne' con il file.",
                hint=(
                    "Copia le righe intere con il loro rientro, e rientra new_string come "
                    "il file."
                ),
                righe=aggancio.righe_occorrenze(text, old_string),
            )
    if occurrences == 0:
        agganci, _modo = aggancio.cerca(text, old_string, new_string or "")
        if len(agganci) > 1:
            return _err(
                f"'old_string' non c'e' alla lettera in '{filepath}', e a meno degli "
                f"spazi compare {len(agganci)} volte: la modifica sarebbe ambigua.",
                hint="Copia il testo esatto da uno dei punti indicati, con una riga di contesto in piu'.",
                righe=[a.riga for a in agganci[:10]],
            )
        if not agganci:
            vicino = aggancio.piu_vicino(text, old_string)
            return _err(
                f"'old_string' non trovato in '{filepath}'.",
                hint=(
                    "Il tratto piu' simile e' in 'piu_vicino': se e' quello giusto, copia "
                    "old_string da li' ('-' e' il file, '+' e' il tuo testo), senza "
                    "rileggere il file."
                    if vicino else
                    "Rileggi il file con read_files e copia il testo esatto, "
                    "inclusi indentazione e a capo."
                ),
                piu_vicino=vicino,
            )
        tollerante = agganci[0]
    if occurrences > 1 and not replace_all:
        return _err(
            f"'old_string' compare {occurrences} volte in '{filepath}': la modifica "
            "sarebbe ambigua.",
            hint=(
                "Allarga old_string con righe di contesto per renderlo unico, "
                "oppure passa replace_all=true se le volevi cambiare tutte."
            ),
            righe=aggancio.righe_occorrenze(text, old_string),
        )

    # Il confronto e' fra il file prima e il file dopo, non fra i due frammenti:
    # una edit chirurgica come old_string="== 3" / new_string="is not None"
    # indebolisce un assert senza che nessuno dei due frammenti *sia* un assert.
    if tollerante is not None:
        return _Sostituzione(
            nuovo_testo=text[:tollerante.inizio] + tollerante.sostituto + text[tollerante.fine:],
            inizio=tollerante.inizio, sostituto=tollerante.sostituto, quante=1,
            tollerante=tollerante,
        )
    quante = occurrences if replace_all else 1
    return _Sostituzione(
        nuovo_testo=text.replace(old_string, new_string or "", quante),
        inizio=text.find(old_string), sostituto=new_string or "", quante=quante,
    )


def _modifica_a_vuoto() -> str:
    """Una modifica che lascia tutto com'era non e' andata bene: "ok" farebbe
    credere al modello di aver corretto (prova del 30/12/2026, compito formati)."""
    return _err(
        "La modifica non cambia niente: il testo nuovo e' uguale a quello vecchio.",
        hint="Metti in new_string il testo corretto. Se il file va gia' bene, prosegui.",
        nessuna_scrittura=True,
    )


def tool_edit_file(
    ctx: ToolContext,
    filepath: str,
    old_string: str,
    new_string: str = "",
    replace_all: bool = False,
) -> str:
    """Sostituzione mirata: molto piu' economica di riscrivere il file intero.

    Senza ``replace_all`` la sostituzione deve essere univoca, ed e' la
    guardia giusta per una modifica chirurgica: due occorrenze vogliono dire
    che il frammento non identifica il punto. Ma per una rinomina la stessa
    guardia costa un round-trip per ogni occorrenza -- otto chiamate per un
    simbolo che compare otto volte -- e allargare il frammento per renderlo
    unico e' lavoro inutile per un'operazione che voleva colpire tutte.
    """
    refusal = _refuse_readonly_write(ctx, filepath)
    if refusal:
        return refusal
    try:
        path = resolve_path(ctx.workspace, filepath)
    except WorkspaceError as exc:
        return _err(str(exc))
    if not path.exists():
        return _err(
            f"Il file '{filepath}' non esiste.",
            hint="Usa write_file per crearlo da zero.",
        )
    if not old_string:
        return _err(
            "Parametro 'old_string' mancante o vuoto.",
            hint="Per creare un file nuovo usa write_file.",
        )

    try:
        # Stessa ragione della lettura in edit_file: UnicodeDecodeError non e'
        # una OSError e sfuggiva al ramo d'errore di questo tool.
        text = _read_text_bounded(path)
    except (OSError, WorkspaceError) as exc:
        return _err(f"Impossibile leggere '{filepath}': {exc}")

    calcolo = _calcola_sostituzione(filepath, text, old_string, new_string, replace_all)
    if isinstance(calcolo, str):
        return calcolo
    nuovo_testo = calcolo.nuovo_testo
    if nuovo_testo == text:
        return _modifica_a_vuoto()
    inizio_modifica = calcolo.inizio
    sostituto_applicato = calcolo.sostituto
    quante = calcolo.quante
    tollerante = calcolo.tollerante
    refusal = _refuse_test_edit(ctx, filepath, text, nuovo_testo)
    if refusal:
        return refusal
    verdetto = sintassi.valuta(filepath, text, nuovo_testo, ctx.sintassi_insistite)
    if verdetto.rifiuta and verdetto.errore is not None:
        return sintassi.rifiuto(filepath, verdetto.errore)

    try:
        # Gli a capo del file restano i suoi: la lettura li normalizza in "\n"
        # per il confronto, e riscrivere cosi' trasformava un file CRLF intero
        # in LF per una modifica di una riga -- su Windows, un diff di tutto il
        # file. Solo se *tutti* gli a capo erano CRLF: un file misto resta LF.
        atomic.write_text(path, _con_a_capo(nuovo_testo, _stile_a_capo(path)))
    except OSError as exc:
        return _err(f"Scrittura fallita su '{filepath}': {exc}")

    rel = ctx.touch(path)
    ctx.known_files.add(rel)
    record_new_symbols(ctx, rel, text, nuovo_testo)
    avviso = {"avviso_sintassi": verdetto.errore.come_dict()} if verdetto.errore else {}
    if tollerante is not None:
        # Detto nel risultato: il modello deve sapere che il suo old_string non
        # era esatto, o ripetera' lo stesso scarto alla prossima modifica.
        avviso["aggancio"] = tollerante.modo
        avviso["nota_aggancio"] = (
            f"old_string non era alla lettera: agganciato a riga {tollerante.riga} "
            f"a meno di {'spazi a fine riga' if tollerante.modo != 'rientro' else 'rientro'}."
        )
    return _ok(
        {
            **avviso,
            "dopo_la_modifica": finestra_modifica(
                nuovo_testo, inizio_modifica, sostituto_applicato, quante
            ),
            "status": "ok",
            "action": "modificato",
            "sha256": hashlib.sha256(nuovo_testo.encode("utf-8")).hexdigest(),
            "filepath": rel,
            "replacements": quante,
            # Righe del frammento cercato e di quello messo al suo posto,
            # moltiplicate per le sostituzioni: non e' un diff, e i nomi
            # ``removed_lines``/``added_lines`` lo facevano credere. Chi legge
            # e' il modello, e su un nome cosi' avrebbe smesso di guardare il
            # file per fidarsi del conteggio.
            "righe_del_vecchio": len(old_string.splitlines()) * quante,
            "righe_del_nuovo": len((new_string or "").splitlines()) * quante,
        }
    )


# Quante modifiche al massimo in una ``edit_files``, e fino a quante il
# risultato mostra la finestra di ognuna (oltre, solo i conteggi: trenta
# finestre da trenta righe sarebbero un read_file di tutto).
MAX_MODIFICHE_INSIEME = 32
FINESTRE_FINO_A = 6


def tool_edit_files(ctx: ToolContext, edits: list[dict[str, Any]]) -> str:
    """Piu' sostituzioni, anche su piu' file, applicate tutte o nessuna.

    Le regole sono quelle di ``edit_file`` -- aggancio, ambiguita', rientro,
    test indeboliti, sintassi, sola lettura -- e si controllano tutte **prima**
    di scrivere: una modifica rifiutata lascia il disco com'era. Piu' modifiche
    sullo stesso file si applicano in ordine sul testo in memoria, quindi la
    seconda vede il risultato della prima.
    """
    if not isinstance(edits, list) or not edits:
        return _err("Parametro 'edits' mancante o vuoto.")
    if len(edits) > MAX_MODIFICHE_INSIEME:
        return _err(f"Al massimo {MAX_MODIFICHE_INSIEME} modifiche per chiamata.",
                    hint="Spezza il lavoro in piu' chiamate.")

    # Per file, nell'ordine in cui compaiono.
    per_file: dict[Path, dict[str, Any]] = {}
    for indice, voce in enumerate(edits, 1):
        filepath = str(voce.get("filepath") or "")
        old_string = str(voce.get("old_string") or "")
        new_string = str(voce.get("new_string") or "")
        replace_all = bool(voce.get("replace_all", False))
        refusal = _refuse_readonly_write(ctx, filepath)
        if refusal:
            return refusal
        try:
            path = resolve_path(ctx.workspace, filepath)
        except WorkspaceError as exc:
            return _err(f"Modifica {indice}: {exc}")
        if not old_string:
            return _err(f"Modifica {indice}: 'old_string' vuoto.",
                        hint="Per creare un file nuovo usa write_file.")
        stato = per_file.get(path)
        if stato is None:
            if not path.is_file():
                return _err(f"Modifica {indice}: il file '{filepath}' non esiste.",
                            hint="Usa write_file per crearlo da zero.")
            try:
                testo = _read_text_bounded(path)
            except (OSError, WorkspaceError) as exc:
                return _err(f"Modifica {indice}: impossibile leggere '{filepath}': {exc}")
            stato = per_file[path] = {"filepath": filepath, "prima": testo, "dopo": testo,
                                      "modifiche": []}
        calcolo = _calcola_sostituzione(filepath, stato["dopo"], old_string, new_string,
                                        replace_all)
        if isinstance(calcolo, str):
            dettaglio = json.loads(calcolo)
            if len(edits) > 1:
                dettaglio["error"] = (
                    f"Modifica {indice} di {len(edits)}: {dettaglio.get('error', '')}"
                )
            dettaglio["nessuna_scrittura"] = True
            return _ok(dettaglio)
        stato["dopo"] = calcolo.nuovo_testo
        stato["modifiche"].append((indice, calcolo))
    if all(stato["dopo"] == stato["prima"] for stato in per_file.values()):
        return _modifica_a_vuoto()

    for stato in per_file.values():
        refusal = _refuse_test_edit(ctx, stato["filepath"], stato["prima"], stato["dopo"])
        if refusal:
            return refusal
        verdetto = sintassi.valuta(stato["filepath"], stato["prima"], stato["dopo"],
                                   ctx.sintassi_insistite)
        if verdetto.rifiuta and verdetto.errore is not None:
            return sintassi.rifiuto(stato["filepath"], verdetto.errore)
        stato["verdetto"] = verdetto

    # Le scritture, sotto i lock di tutti i file in ordine fisso (niente stallo
    # fra due turni che toccano gli stessi file in ordine diverso).
    indici = sorted({hash(str(p)) % len(_FILE_LOCKS) for p in per_file})
    presi = []
    try:
        for i in indici:
            _FILE_LOCKS[i].acquire()
            presi.append(i)
        scritti: list[tuple[Path, str]] = []
        for path, stato in per_file.items():
            stile = _stile_a_capo(path)
            try:
                atomic.write_text(path, _con_a_capo(stato["dopo"], stile))
            except OSError as exc:
                # Tutto o niente: si rimettono i file gia' scritti.
                for gia, stile_gia in scritti:
                    try:
                        atomic.write_text(gia, _con_a_capo(per_file[gia]["prima"], stile_gia))
                    except OSError:
                        logger.exception("Ripristino fallito su %s", gia)
                return _err(f"Scrittura fallita su '{stato['filepath']}': {exc}",
                            hint="Nessuna delle modifiche e' rimasta applicata.")
            scritti.append((path, stile))
    finally:
        for i in reversed(presi):
            _FILE_LOCKS[i].release()

    totale = sum(len(st["modifiche"]) for st in per_file.values())
    risultati = []
    for path, stato in per_file.items():
        rel = ctx.touch(path)
        ctx.known_files.add(rel)
        record_new_symbols(ctx, rel, stato["prima"], stato["dopo"])
        voce: dict[str, Any] = {
            "filepath": rel,
            "sha256": hashlib.sha256(stato["dopo"].encode("utf-8")).hexdigest(),
            "sostituzioni": sum(c.quante for _i, c in stato["modifiche"]),
        }
        if stato["verdetto"].errore is not None:
            voce["avviso_sintassi"] = stato["verdetto"].errore.come_dict()
        agganciate = [i for i, c in stato["modifiche"] if c.tollerante is not None]
        if agganciate:
            voce["agganciate_a_meno_di_spazi"] = agganciate
        if totale <= FINESTRE_FINO_A:
            # Le finestre si calcolano sul testo finale: per piu' modifiche allo
            # stesso file la posizione e' quella dell'ultima, che e' la stessa
            # convenzione di edit_file con replace_all.
            ultima = stato["modifiche"][-1][1]
            voce["dopo_la_modifica"] = finestra_modifica(
                stato["dopo"], stato["dopo"].find(ultima.sostituto) if ultima.sostituto
                else ultima.inizio, ultima.sostituto, ultima.quante,
            )
        risultati.append(voce)
    return _ok({"status": "ok", "action": "modificati", "modifiche": totale, "files": risultati})


MAX_FILE_INSIEME = 8


def tool_read_files(ctx: ToolContext, files: list[dict[str, Any]]) -> str:
    """Piu' letture in una chiamata. Il budget di lettura si divide fra i file.

    Ogni voce e' una ``read_file`` vera (cache delle riletture, file noti,
    troncamento): cambia solo il tetto, che e' la quota di ognuno.
    """
    if not isinstance(files, list) or not files:
        return _err("Parametro 'files' mancante o vuoto.")
    if len(files) > MAX_FILE_INSIEME:
        return _err(f"Al massimo {MAX_FILE_INSIEME} file per chiamata.")
    originale = ctx.budgets
    quota = max(2_000, originale.read_file_max_chars // len(files))
    ctx.budgets = replace(originale, read_file_max_chars=min(quota, originale.read_file_max_chars))
    try:
        esiti = []
        for voce in files:
            filepath = str(voce.get("filepath") or "")
            try:
                path = resolve_path(ctx.workspace, filepath)
            except WorkspaceError as exc:
                esiti.append({"filepath": filepath, "error": str(exc)})
                continue
            with _FILE_LOCKS[hash(str(path)) % len(_FILE_LOCKS)]:
                risultato = tool_read_file(ctx, filepath, voce.get("start_line"),
                                           voce.get("end_line"))
            try:
                esiti.append(json.loads(risultato))
            except ValueError:
                esiti.append({"filepath": filepath, "error": risultato[:200]})
    finally:
        ctx.budgets = originale
    risultato = _ok({"files": esiti})
    # Il budget della busta API comprende anche i metadati. Se rischia di
    # tagliare il batch non promettere la disponibilita' del testo integrale.
    if not lettura_nel_budget(esiti, originale):
        ctx.read_cache.clear()
    return risultato


# Righe mostrate attorno a una modifica, per parte, e tetto complessivo.
RIGHE_ATTORNO_MODIFICA = 3
MAX_RIGHE_MODIFICA = 30


def finestra_modifica(nuovo: str, inizio: int, sostituto: str, quante: int) -> dict[str, Any]:
    """Il punto modificato, riga per riga, com'e' adesso sul disco.

    Un'altra regola dell'ACI di SWE-agent: dopo una modifica il tool mostra la
    finestra del file modificato. Senza, il modello piccolo fa quello che fa
    sempre dopo una ``edit_file``: una ``read_file`` dell'intero file per
    controllare -- un passo e qualche migliaio di token per guardare dieci
    righe. Qui le vede subito, con i numeri di riga veri, e un'indentazione
    sbagliata salta all'occhio prima di lanciare i test.
    """
    if inizio < 0:
        return {}
    righe = nuovo.splitlines()
    prima = nuovo.count("\n", 0, inizio) + 1
    ultima = prima + sostituto.count("\n")
    da = max(1, prima - RIGHE_ATTORNO_MODIFICA)
    a = min(len(righe), ultima + RIGHE_ATTORNO_MODIFICA, da + MAX_RIGHE_MODIFICA - 1)
    larghezza = len(str(a))
    testo = "\n".join(
        f"{n:>{larghezza}} | {righe[n - 1][:200]}" for n in range(da, a + 1)
    )
    finestra: dict[str, Any] = {"righe": f"{da}-{a}", "testo": testo}
    if a < ultima + RIGHE_ATTORNO_MODIFICA and a < len(righe):
        finestra["nota"] = f"finestra tagliata a {MAX_RIGHE_MODIFICA} righe"
    if quante > 1:
        finestra["nota_occorrenze"] = f"mostrata la prima di {quante} sostituzioni"
    return finestra


# Quante righe di contesto al massimo attorno a una corrispondenza. Oltre,

# tanto vale leggere il file: il contesto serve a capire *se* la corrispondenza
# e' quella giusta, non a sostituire read_file.
MAX_CONTESTO = 4
# Quante corrispondenze oltre il tetto si raccolgono per il deposito. Non e'
# un budget di contesto -- quelle in contesto restano `search_max_matches` --
# ma il punto in cui si smette di leggere il disco per una ricerca che il
# modello ha comunque posto troppo larga.
MAX_OLTRE_TETTO = 20_000


def tool_search_files(
    ctx: ToolContext,
    pattern: str,
    glob: str = "*",
    subfolder: str = ".",
    output_mode: str = "content",
    context_lines: int = 0,
    case_sensitive: bool = False,
) -> str:
    """Ricerca testuale ricorsiva dentro il workspace.

    ``output_mode`` decide quanto costa la risposta, e la differenza non e'
    cosmetica: nelle sessioni misurate di questo progetto i risultati dei tool
    sono il 44-51% del contesto inviato al modello. Alla domanda "quali file
    nominano X" la risposta utile sono sei percorsi, non sessanta righe di
    codice che il modello dovra' comunque rileggere per intero quando aprira'
    il file giusto.

    * ``files``   -- solo i percorsi che contengono almeno una corrispondenza;
    * ``count``   -- percorso e quante volte, per decidere da dove cominciare;
    * ``content`` -- le righe (come prima), con eventuale contesto attorno.
    """
    if not pattern:
        return _err("Parametro 'pattern' mancante.")
    try:
        root = resolve_path(ctx.workspace, subfolder)
    except WorkspaceError as exc:
        return _err(str(exc))

    try:
        regex = re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)
    except re.error as exc:
        return _err(f"Regex non valida: {exc}", hint="Usa una ricerca letterale semplice.")

    modo = (output_mode or "content").strip().lower()
    if modo not in {"files", "count", "content"}:
        return _err(
            f"output_mode '{output_mode}' non valido.",
            hint="Valori ammessi: files (solo i percorsi), count, content.",
        )
    contesto = max(0, min(int(context_lines or 0), MAX_CONTESTO))
    # Nelle modalita' compatte il tetto conta *file*, non righe: sessanta
    # percorsi sono un elenco leggibile, sessanta righe di codice no.
    tetto = ctx.budgets.search_max_matches

    matches: list[str] = []
    # Le corrispondenze oltre il tetto: il walk prosegue, e quello che il tetto
    # farebbe sparire finisce su disco.
    oltre: list[str] = []
    # Corrispondenze viste oltre il tetto, depositate o no: e' cio' che
    # distingue "completo" da "troncato".
    scartate = 0
    per_file: dict[str, int] = {}
    files_scanned = 0
    troncato = False
    stop = False

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _da_saltare(d)]
        for name in sorted(filenames):
            if _da_saltare(name) or not _glob_combacia(
                (Path(dirpath) / name).relative_to(root).as_posix(), name, glob
            ):
                continue
            fpath = Path(dirpath) / name
            # os.walk does not follow directory links, but its file entries can
            # themselves be links. Resolve before even probing binary content.
            try:
                fpath = resolve_path(ctx.workspace, str(fpath))
                if not fpath.is_file():
                    continue
            except (WorkspaceError, OSError, ValueError):
                continue
            if _is_probably_binary(fpath):
                continue
            files_scanned += 1
            rel = (Path(dirpath) / name).relative_to(root).as_posix()
            try:
                righe = _read_text_bounded(fpath, errors="ignore").splitlines()
            except (OSError, WorkspaceError):
                continue
            for i, line in enumerate(righe):
                if not regex.search(line):
                    continue
                per_file[rel] = per_file.get(rel, 0) + 1
                if modo == "content":
                    if contesto:
                        inizio = max(0, i - contesto)
                        fine = min(len(righe), i + contesto + 1)
                        voce = "\n".join(
                            f"{rel}:{n + 1}:{'>' if n == i else ' '} {righe[n].rstrip()[:200]}"
                            for n in range(inizio, fine)
                        )
                    else:
                        voce = f"{rel}:{i + 1}: {line.rstrip()[:200]}"
                    if len(matches) < tetto:
                        matches.append(voce)
                    else:
                        # Vista e non entrata: e' questa che dice se il
                        # risultato e' davvero incompleto.
                        scartate += 1
                        if len(oltre) < MAX_OLTRE_TETTO:
                            oltre.append(voce)
                if modo == "files":
                    break  # basta sapere che il file contiene qualcosa
            # "Troncato" vuol dire che qualcosa e' rimasto fuori, non che il
            # tetto e' stato raggiunto: con **esattamente** ``tetto``
            # corrispondenze e niente oltre il risultato e' completo, e
            # dichiararlo troncato mandava il modello a cercare un resto che
            # non c'era.
            if modo == "content" and scartate:
                troncato = True
                # Si prosegue, ma non all'infinito: oltre il tetto del deposito
                # ci si ferma e **lo si dice**, perche' un file che finisce a
                # meta' senza avvisare e' una frase falsa in piu'.
                stop = len(oltre) >= MAX_OLTRE_TETTO
            if modo != "content" and len(per_file) >= tetto:
                troncato = True
                stop = len(per_file) >= tetto + MAX_OLTRE_TETTO
            if stop:
                break
        if stop:
            break

    comune = {
        "pattern": pattern,
        "glob": glob,
        "files_scanned": files_scanned,
        "file_count": len(per_file),
        "truncated": troncato,
    }

    def _deposita_ricerca(righe_intere: list[str]) -> None:
        """Il risultato intero su disco, e il percorso nel referto.

        Qui la perdita e' meno grave che su ``run_command`` -- una ricerca si
        rilancia, e' deterministica -- ma il costo di rilanciarla su un
        progetto grosso lo paga il modello in un round-trip, e la porzione
        tagliata e' proprio quella che non ha ancora visto.
        """
        # Il taglio e' gia' accertato da ``troncato``: qui non si ricontrolla
        # contro un budget, si deposita e basta. (Passare per
        # ``_deposita_se_tagliato`` con un tetto finto avrebbe funzionato solo
        # per caso, ed e' la specie di trucco che fra sei mesi non si rilegge.)
        if not troncato:
            return
        percorso = deposito_mod.deposita(
            ctx.base,
            "\n".join(righe_intere),
            etichetta=f"search {pattern}",
            intestazione=(
                f"search_files: pattern={pattern!r} glob={glob!r} modo={modo} "
                f"-- {len(righe_intere):,} righe, {len(per_file):,} file"
            ),
        )
        if percorso:
            comune["deposito"] = percorso
            comune["nota"] = (
                f"In contesto ci sono le prime {tetto}. L'elenco intero e' in "
                f"`{percorso}`: leggilo con read_files o restringi la ricerca."
            )

    if modo == "files":
        # Niente match_count qui: in questa modalita' si smette di contare alla
        # prima corrispondenza di ogni file, e un totale ricavato cosi' sarebbe
        # un numero sbagliato spacciato per una misura.
        tutti = sorted(per_file)
        _deposita_ricerca(tutti)
        return _ok({**comune, "files": tutti[:tetto] or ["(nessuna corrispondenza)"]})
    comune["match_count"] = sum(per_file.values())
    if modo == "count":
        conteggi = [f"{f}: {n}" for f, n in sorted(per_file.items())]
        _deposita_ricerca(conteggi)
        return _ok({**comune, "counts": conteggi[:tetto] or ["(nessuna corrispondenza)"]})
    _deposita_ricerca(matches + oltre)
    return _ok({**comune, "matches": matches or ["(nessuna corrispondenza)"]})


# Quanti rossi identici prima di mettere in dubbio la verifica stessa. Tre e
# non uno: sui primi due il consiglio giusto resta "correggi il codice", ed e'
# quello che salva la maggior parte dei casi. Il dubbio sul test e' l'ultima
# ipotesi da fare, non la prima -- altrimenti si autorizza la scorciatoia
# peggiore, indebolire l'asserzione per veder verde.
ROSSI_PRIMA_DI_DUBITARE = 3

# Segni che il fallimento e' un'asserzione e non un errore di esecuzione. Su un
# ImportError o un SyntaxError non c'e' nessuna asserzione da rileggere.
_SEGNI_ASSERZIONE = ("assertionerror", "assert ", "fail:", "failed:", "assertion")


def file_dell_agente(ctx: ToolContext, *testi: str) -> str | None:
    """Il primo file scritto dall'agente che compare nei testi passati.

    Si guarda ``touched_files`` e non ``authored_tests`` di proposito: quella
    lista contiene solo i file che *sembrano* test per convenzione di nome
    (``test_*.py``, cartella ``tests/``), e nel caso che ha motivato questa
    guardia lo script di verifica si chiamava ``prova.py`` -- scritto
    dall'agente, eseguito dall'agente, e invisibile a quella convenzione.
    Quello che conta qui non e' come si chiama il file: e' che l'ha scritto lui,
    quindi le sue asserzioni sono ipotesi sue e non specifica di nessuno.
    """
    for testo in testi:
        if not testo:
            continue
        for rel in sorted(ctx.touched_files, key=len, reverse=True):
            if rel and (rel in testo or rel.rsplit("/", 1)[-1] in testo):
                return rel
    return None


def dubita_della_verifica(
    ctx: ToolContext, command: str, uscita: str
) -> str | None:
    """Il messaggio da dare quando lo stesso rosso si ripete e il test e' suo.

    Il ciclo che questa funzione interrompe e' documentato: un modello ha speso
    diciassette passi a riscrivere un file di rapporto perche' la sua stessa
    asserzione cercava ``marte.txt.txt`` -- il nome nel CSV aveva gia'
    l'estensione e lui ci aggiungeva la seconda. Ha riletto il sorgente del
    test tre volte senza vederlo, perche' l'harness continuava a ripetergli
    "correggi il codice, non passare ad altro". Aveva ragione due volte su tre;
    la terza no.
    """
    if ctx.comandi_falliti.get(command, 0) < ROSSI_PRIMA_DI_DUBITARE:
        return None
    if not any(segno in uscita.lower() for segno in _SEGNI_ASSERZIONE):
        return None
    rel = file_dell_agente(ctx, command, uscita)
    if not rel:
        return None
    return (
        f"Terzo fallimento identico su questo comando. `{rel}` l'hai scritto tu "
        "in questa conversazione: le sue asserzioni sono ipotesi tue, non la "
        "specifica dell'utente. Prima di toccare ancora il codice, rileggi "
        "l'asserzione che fallisce CARATTERE PER CARATTERE e confrontala con i "
        "dati veri -- stampa i valori che confronta invece di dedurli. Se e' "
        "l'asserzione a essere sbagliata, correggila: e' tua. Se e' giusta, il "
        "bug e' nel codice, e lo stesso errore tre volte dice che lo stai "
        "cercando nel posto sbagliato: isola il problema con un comando piu' "
        "piccolo invece di riprovare."
    )


def tool_run_command(ctx: ToolContext, command: str, timeout_sec: int | None = None) -> str:
    """Esegue un comando nella shell del workspace."""
    if not command or not command.strip():
        return _err("Parametro 'command' mancante.")

    if ctx.filtro_comandi is not None and not ctx.filtro_comandi(command):
        return _err(
            "Qui puoi eseguire solo verifiche: test, lint, type-check, build.",
            hint="Scrivi la prova in .analisi/ e lanciala con pytest.",
        )
    if not ctx.allow_dangerous_commands:
        blocco = motivo_del_blocco(
            command, sandbox=ctx.sandbox, workdir=sandbox_mod.WORKDIR
        )
        if blocco is not None:
            return _err(blocco[0], hint=blocco[1])

    timeout = int(timeout_sec or ctx.timeout_s)
    ferma = getattr(ctx, "ferma_attesa", None)

    # Lo stesso comando e' ancora in corso in background: non si lancia un
    # doppione (due pytest sullo stesso disco), si aspetta quello.
    gia = attesa_mod.cerca(ctx, command)
    if gia is not None:
        if not attesa_mod.aspetta(gia, None, ferma):
            return _err(f"Interrotto mentre aspettavo `{command.strip()[:80]}`.")
        attesa_mod.togli(ctx, gia)
        return esito_comando_finito(ctx, gia)

    if _background_permesso(ctx):
        c = attesa_mod.avvia(
            ctx, command, lambda annullato: _esegui_comando(ctx, command, timeout, annullato)
        )
        if attesa_mod.aspetta(c, float(ctx.soglia_background_s), ferma) and c.risultato:
            attesa_mod.togli(ctx, c)
            esito, durata = c.risultato
            return _esito_comando(ctx, command, esito, durata)
        return _ok({
            "esito": "IN CORSO",
            "command": command,
            "id": c.id,
            "next_step": (
                f"Il comando gira ancora da {ctx.soglia_background_s:g}s e continua in "
                "background. Intanto prosegui con lavoro che NON dipende dal suo "
                "esito; quando finisce ti arriva una <notifica> con l'esito completo. "
                "Non rilanciarlo. Se non hai altro di utile da fare, rispondi "
                "senza chiamare tool: l'harness aspetta la fine e ti porta l'esito."
            ),
        })

    started = time.monotonic()
    proc = _esegui_comando(ctx, command, timeout)
    return _esito_comando(ctx, command, proc, time.monotonic() - started)


def _background_permesso(ctx: ToolContext) -> bool:
    """Il background vale solo nel turno principale, acceso, con posto libero."""
    if not float(getattr(ctx, "soglia_background_s", 0) or 0) > 0:
        return False
    if ctx.readonly_request or ctx.filtro_comandi is not None or ctx.perimetro is not None:
        return False
    return len(attesa_mod.in_corso(ctx)) < attesa_mod.MAX_IN_CORSO


def esito_comando_finito(ctx: ToolContext, c: attesa_mod.ComandoInCorso) -> str:
    """L'esito di un comando finito in background, con l'avviso dei file cambiati.

    Se il modello ha scritto file del progetto mentre il comando girava,
    l'esito puo' riferirsi alla versione precedente: lo si dice, e il campo
    ``da_rifare`` dice al ciclo di non contarlo come verifica verde.
    """
    esito, durata = c.risultato if c.risultato else (_err("Esito mancante."), 0.0)
    testo = _esito_comando(ctx, c.comando, esito, durata)
    try:
        dati = json.loads(testo)
    except ValueError:
        return testo
    if not isinstance(dati, dict):
        return testo
    dati["id"] = c.id
    cambiati = sorted(p for p in c.scritti if not is_scratch_path(p))
    if cambiati:
        dati["da_rifare"] = cambiati
        dati["next_step"] = (
            "Mentre il comando girava hai modificato " + ", ".join(cambiati[:8])
            + (" e altri" if len(cambiati) > 8 else "")
            + ": questo esito puo' riferirsi alla versione precedente e non vale "
            "come verifica. Rilancia il comando se ti serve il verdetto sul codice attuale."
        )
    return json.dumps(dati, ensure_ascii=False)


def _hint_sandbox(exc: sandbox_mod.SandboxError) -> str:
    """Il consiglio giusto per il guasto giusto.

    "Avvia Docker Desktop" valeva per tutti gli errori della sandbox, anche per
    le porte tenute dal container di un'altra cartella: li' Docker funziona, e
    il consiglio mandava l'agente a riprovare lo stesso comando decine di volte.
    """
    if isinstance(exc, sandbox_mod.PortConflictError):
        return (
            "Non riprovare: nessun comando partira' finche' le porte restano "
            "prese, e da qui non le puoi liberare. Dillo all'utente con il nome "
            "del container riportato nell'errore e intanto prosegui con il "
            "lavoro che non richiede di eseguire comandi."
        )
    return (
        "Avvia Docker Desktop e riprova. Se vuoi davvero eseguire i "
        "comandi direttamente sulla macchina, cambia 'Sandbox' in "
        "'host' nelle impostazioni: l'agente vedra' tutto il disco."
    )


def _scaduto(command: str, timeout: int, esiti: list[dict[str, Any]] | None = None) -> str:
    """L'errore di timeout. ``scaduto`` porta il comando al registro: una suite
    che non arriva in fondo non lascia valido il verde di prima."""
    altro: dict[str, Any] = {"scaduto": command}
    finite = esito_shell.verifiche(esiti or [])
    if finite:
        altro["verifiche"] = finite
    return _err(
        f"Comando interrotto dopo {timeout}s (timeout).",
        hint="Esegui una variante piu' rapida o aumenta il timeout nelle impostazioni.",
        **altro,
    )


def _esegui_comando(ctx: ToolContext, command: str, timeout: int,
                    annulla: Callable[[], bool] | None = None) -> Any:
    """Esegue e basta: un ``CompletedProcess``, o la stringa JSON di un errore.

    Gira anche in un thread (``core/strumenti/attesa.py``): qui si legge
    ``ctx`` ma non lo si cambia. Tutto quello che lo cambia sta in
    ``_esito_comando``, che gira sempre nel thread del ciclo.
    """

    if ctx.sandbox == "docker":
        try:
            result = sandbox_mod.run(
                command,
                ctx.workspace,
                timeout_s=timeout,
                image=ctx.docker_image,
                network=ctx.sandbox_network,
                ports=ctx.preview_ports,
            )
        except sandbox_mod.SandboxError as exc:
            # Non si ripiega sull'host: sarebbe il buco che la sandbox chiude.
            return _err(f"Sandbox Docker non utilizzabile: {exc}", hint=_hint_sandbox(exc))
        if result.timed_out:
            # Su un comando che *non finisce mai per progetto* il timeout non
            # e' un errore da riparare: e' il tool sbagliato. Senza questo
            # suggerimento il modello spende tre passi ad "aggiustare" un
            # server che stava funzionando benissimo.
            if looks_like_server(command):
                return _err(
                    f"`{command.strip()[:80]}` e' stato ucciso dopo {timeout}s, "
                    "ma e' un processo che non termina per natura.",
                    hint=(
                        "run_command aspetta la fine del comando, quindi non va "
                        "bene per i server. Usa il tool preview con "
                        "action='serve', che lo lascia in background e lo mostra "
                        "all'utente. Ricordati di legarlo a 0.0.0.0."
                    ),
                )
            return _scaduto(command, timeout, result.verifiche)
        proc = result
    else:
        tail = None
        if sandbox_mod.pipeline_pytest(command):
            # cmd.exe non offre pipefail. Per un semplice tail si limita
            # l'output in Python dopo l'esecuzione, preservando il codice.
            original, _, filter_text = command.partition("|")
            match = re.fullmatch(r"\s*tail(?:\s+(?:-n\s*|-)(\d{1,8}))?\s*", filter_text)
            if not match:
                return _err("La shell host può nascondere l'esito di pytest. "
                            "Esegui pytest direttamente senza pipe.")
            command = original.rstrip()
            tail = int(match[1] or "10")
        # Stessa scelta della sandbox: la radice del workspace sul path di
        # import, cosi' uno script eseguito da una sottocartella (una prova in
        # `.analisi/`) vede i moduli del progetto.
        env = dict(os.environ)
        precedente = env.get("PYTHONPATH")
        env["PYTHONPATH"] = (
            f"{ctx.base}{os.pathsep}{precedente}" if precedente else str(ctx.base)
        )
        try:
            proc = run_bounded(
                command,
                shell=True,
                cwd=str(ctx.base),
                env=env,
                timeout=timeout,
                annulla=annulla,
            )
            if tail is not None:
                proc.stdout = "".join(proc.stdout.splitlines(keepends=True)[-tail:]) if tail else ""
        except ComandoAnnullato as exc:
            return _err(str(exc))
        except OutputLimitExceeded as exc:
            return _err(str(exc), hint="Riduci l'output e controlla gli effetti prima di ripetere il comando.")
        except subprocess.TimeoutExpired:
            return _scaduto(command, timeout)
        except OSError as exc:
            return _err(f"Esecuzione fallita: {exc}")
    return proc


def _esito_comando(ctx: ToolContext, command: str, proc: Any, elapsed: float) -> str:
    """Dall'esito grezzo al risultato per il modello (tocca ``ctx``)."""
    if isinstance(proc, str):
        return proc
    if isinstance(proc, BaseException):
        return _err(f"Esecuzione fallita: {proc}")
    # Gli esiti dei runner dentro una riga che da sola non li direbbe.
    esiti = esito_shell.verifiche(getattr(proc, "verifiche", None) or [])
    nascoste = [e for e in esiti if e["returncode"]] if proc.returncode == 0 else []
    # ``pytest | grep FAILED``: il non zero e' del filtro che non trova niente.
    solo_filtro = bool(proc.returncode == 1 and esiti and not any(e["returncode"] for e in esiti)
                       and esito_shell.solo_pipe_dopo_la_verifica(command))
    failed = (proc.returncode != 0 or bool(nascoste)) and not solo_filtro
    if failed:
        ctx.comandi_falliti[command] = ctx.comandi_falliti.get(command, 0) + 1
    else:
        ctx.comandi_falliti.pop(command, None)
    payload: dict[str, Any] = {
        # Un modello piccolo non deduce "e' andata male" da returncode: 1.
        # Glielo si dice a parole, insieme a cosa fare adesso.
        "esito": "FALLITO" if failed else "ok",
        "command": command,
        "returncode": proc.returncode,
        "duration_s": round(elapsed, 2),
    }
    if esiti:
        payload["verifiche"] = esiti
    if solo_filtro:
        payload["next_step"] = ("La verifica e' verde (exit 0): l'exit code 1 e' del filtro, "
                                "che non ha trovato righe.")
    elif nascoste:
        elenco = ", ".join(f"`{e['comando'][:120]}` (exit {e['returncode']})" for e in nascoste[:4])
        payload["next_step"] = (
            f"La riga esce 0, ma dentro e' fallito: {elenco}. L'exit code 0 e' "
            "dell'ultimo comando della riga, non della verifica. Leggi l'errore, "
            "correggi e rilancia la verifica da sola, senza `;`, `||` o filtri dopo."
        )
    elif proc.returncode in (126, 127):
        # Non e' il progetto a essere rotto, e' il comando a non esistere.
        # Dirgli "correggi con edit_file e riesegui" lo manderebbe a cercare un
        # bug che non c'e'.
        payload["esito"] = "COMANDO NON ESEGUIBILE"
        payload["next_step"] = (
            "Questo comando non esiste nel container (exit "
            f"{proc.returncode}). Non e' un test fallito: non cercare bug nel "
            "codice. Installa lo strumento che manca, oppure usa un comando "
            "equivalente che ci sia."
        )
    elif failed:
        # Il dubbio sulla verifica scavalca il "correggi e riesegui": sono due
        # consigli incompatibili, e dopo tre rossi identici e' il secondo ad
        # aver esaurito il suo credito.
        payload["next_step"] = dubita_della_verifica(
            ctx, command, f"{proc.stdout or ''}\n{proc.stderr or ''}"
        ) or (
            "La verifica NON passa. Leggi stderr qui sotto, individua il file e "
            "la riga, correggi con edit_files, poi riesegui esattamente questo "
            "stesso comando. Non passare ad altro e non dichiarare il lavoro "
            "finito finche' non torna esito 'ok'."
        )
    elif looks_like_verification(command):
        # Una verifica verde e' il punto in cui il turno di solito finisce, ed
        # e' anche il punto in cui il modello smette di scrivere: chiude in
        # silenzio e tocca all'harness spendere un'intera chiamata in piu' per
        # farsi dare il riepilogo (SUMMARY_NUDGE, scattato 3 volte su 3 turni
        # nelle sessioni misurate). La regola sta nel system prompt, ma dopo
        # dieci risultati di tool non pesa piu' niente: qui arriva nel punto e
        # nel momento in cui serve, e costa poche decine di token invece di un
        # round-trip. Il condizionale e' voluto: la verifica verde non implica
        # che il lavoro richiesto sia finito.
        payload["next_step"] = (
            "Verifica verde. Se il lavoro chiesto e' finito, chiudi adesso il "
            "turno con un messaggio di testo -- senza altre chiamate a tool -- "
            "in tre righe: 'Fatto:' cosa hai cambiato e in quali file, "
            "'Verifica:' questo comando e il suo esito, 'Poi:' la mossa "
            "successiva che proponi. Se invece manca ancora qualcosa di quello "
            "che ti e' stato chiesto, prosegui senza riepilogare."
        )
    # Il testo intero su disco **prima** del taglio. Qui, e non su read_file,
    # perche' qui la perdita e' irreversibile: un file si rilegge a righe, uno
    # stdout tagliato si recupera solo rilanciando il comando -- che costa e
    # non sempre e' ripetibile. E' anche il 32,7% dei token di risultato dei
    # tool, secondo solo a read_file.
    out_intero = proc.stdout or ""
    err_intero = proc.stderr or ""
    dep_out = _deposita_se_tagliato(
        ctx,
        out_intero,
        tetto=ctx.budgets.command_stdout_max_chars,
        etichetta=f"stdout {command}",
        intestazione=f"run_command: {command} -- stdout, {len(out_intero):,} caratteri",
    )
    dep_err = _deposita_se_tagliato(
        ctx,
        err_intero,
        tetto=ctx.budgets.command_stderr_max_chars,
        etichetta=f"stderr {command}",
        intestazione=f"run_command: {command} -- stderr, {len(err_intero):,} caratteri",
    )
    if dep_out:
        payload["stdout_deposito"] = dep_out
    if dep_err:
        payload["stderr_deposito"] = dep_err
    if not out_intero.strip() and not err_intero.strip():
        # Due stringhe vuote lasciano il modello a chiedersi se il comando e'
        # partito davvero (SWE-agent, "explicit feedback for silent
        # commands"): su un modello piccolo la risposta tipica e' rilanciarlo.
        payload["output"] = (
            "nessuno: il comando e' terminato senza stampare niente"
            + (" (e senza errori)" if not failed else "")
        )

    return _ok(
        {
            **payload,
            "stdout": smart_truncate(
                out_intero,
                ctx.budgets.command_stdout_max_chars,
                label="stdout",
                consiglio=_consiglio_deposito(dep_out),
            ),
            "stderr": smart_truncate(
                err_intero,
                ctx.budgets.command_stderr_max_chars,
                head_ratio=0.35,
                label="stderr",
                consiglio=_consiglio_deposito(dep_err),
            ),
        }
    )




def tool_script(ctx: ToolContext, code: str, timeout_sec: int | None = None) -> str:
    """Esegue un programma Python che usa i tool come funzioni (vedi ``strumenti/script.py``)."""
    if not code or not code.strip():
        return _err("Parametro 'code' mancante.")
    if not ctx.allow_dangerous_commands:
        blocco = motivo_del_blocco(code, sandbox=ctx.sandbox, workdir=sandbox_mod.WORKDIR)
        if blocco is not None:
            return _err(blocco[0], hint=blocco[1])
    if ctx.filtro_comandi is not None:
        return _err("Qui script non e' disponibile: usa read_files e run_command.")
    programma = script_mod.componi(
        code, conosciuti=frozenset(ctx.known_files), sola_lettura=ctx.readonly_request,
        perimetro=ctx.perimetro,
    )
    timeout = int(timeout_sec or ctx.timeout_s)
    # Il disco prima: il 15/12/2026 Qwen4 ha fatto una rinomina su 7 file con
    # ``pathlib.write_text`` invece di ``write()``, e l'esito diceva
    # ``file_scritti: []``. Le scritture fuori dalla libreria si vedono solo cosi'.
    foto_prima = istantanea_mod.fotografa(ctx.base)
    started = time.monotonic()
    if ctx.sandbox == "docker":
        try:
            proc = sandbox_mod.run(
                "python3 -", ctx.workspace, timeout_s=timeout, image=ctx.docker_image,
                network=ctx.sandbox_network, ports=ctx.preview_ports, stdin_text=programma,
            )
        except sandbox_mod.SandboxError as exc:
            return _err(f"Sandbox Docker non utilizzabile: {exc}", hint=_hint_sandbox(exc))
        scaduto = proc.timed_out
    else:
        env = dict(os.environ)
        precedente = env.get("PYTHONPATH")
        env["PYTHONPATH"] = f"{ctx.base}{os.pathsep}{precedente}" if precedente else str(ctx.base)
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = run_bounded([sys.executable, "-"], cwd=str(ctx.base), env=env,
                               timeout=timeout, input_text=programma)
            scaduto = False
        except OutputLimitExceeded as exc:
            return _err(str(exc), hint="Stampa meno: riassumi nel programma, non fuori.")
        except subprocess.TimeoutExpired:
            proc, scaduto = None, True
        except OSError as exc:
            return _err(f"Esecuzione fallita: {exc}")
    elapsed = round(time.monotonic() - started, 2)
    if scaduto or proc is None:
        return _err(
            f"Script interrotto dopo {timeout}s (timeout): i file che aveva gia' "
            "scritto restano scritti, ma l'harness non sa quali.",
            hint="Controlla lo stato con git status o read_files prima di rilanciarlo, "
            "e spezza il lavoro in programmi piu' corti.",
        )

    stdout, effetti = script_mod.separa(proc.stdout or "")
    scritti: list[tuple[str, str]] = []
    for scritto in sorted(effetti.scritti):
        try:
            path = resolve_path(ctx.workspace, scritto)
        except WorkspaceError:
            continue
        rel = ctx.touch(path)
        ctx.known_files.add(rel)
        nuovo = scritto in effetti.nuovi
        prima = effetti.prima.get(scritto)
        # Senza il testo di prima (file oltre 200 KB) non si sa quali simboli
        # siano nuovi: meglio nessuno che tutti, o la copertura griderebbe.
        if rel.endswith(".py") and (nuovo or prima is not None):
            try:
                dopo = _read_text_bounded(path)
            except (OSError, WorkspaceError):
                dopo = None
            if dopo is not None:
                record_new_symbols(ctx, rel, prima or "", dopo)
        if nuovo and looks_like_test_file(rel):
            ctx.authored_tests.add(rel)
        scritti.append((rel, effetti.scritti[scritto]))
    for rel in effetti.letti:
        ctx.known_files.add(rel)
    gia_detti = {rel for rel, _ in scritti}
    fuori_libreria: list[str] = []
    cancellati: list[str] = []
    for rel in istantanea_mod.cambiati(foto_prima, istantanea_mod.fotografa(ctx.base)):
        if rel in gia_detti:
            continue
        path = Path(ctx.base) / rel
        if not path.exists():
            cancellati.append(rel)
            continue
        ctx.touch(path)
        try:
            impronta = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
        scritti.append((rel, impronta))
        fuori_libreria.append(rel)

    failed = proc.returncode != 0
    payload: dict[str, Any] = {
        "esito": "FALLITO" if failed else "ok",
        "returncode": proc.returncode,
        "duration_s": elapsed,
        "file_scritti": [
            {"filepath": rel, "sha256": impronta} for rel, impronta in scritti
        ],
    }
    esiti = esito_shell.verifiche(effetti.comandi)[-20:]
    if esiti:
        payload["verifiche"] = esiti
        rosse = [e for e in esiti if e["returncode"]]
        if rosse and not failed:
            payload["next_step"] = (
                "Dentro lo script sono fallite: "
                + ", ".join(f"`{e['comando'][:120]}` (exit {e['returncode']})" for e in rosse[:4])
                + ". Correggi, poi rilancia la verifica con run_command."
            )
    if fuori_libreria:
        payload["scritti_senza_libreria"] = fuori_libreria
        payload["nota_scritture"] = (
            "Questi file sono cambiati senza passare da write()/edit(): l'harness li "
            "ha visti dal disco, ma senza le sue regole (file mai letti, perimetro, "
            "simboli nuovi). Usa write()/edit() per le modifiche al progetto."
        )
        fuori = [f for f in fuori_libreria if fuori_perimetro(ctx.perimetro, f)]
        if fuori:
            payload["fuori_perimetro"] = fuori
    if cancellati:
        payload["file_cancellati"] = cancellati
    if not effetti.noti:
        payload["effetti"] = (
            "sconosciuti: lo script non e' arrivato alla fine; controlla i file "
            "prima di rilanciarlo"
        )
    if failed:
        payload["next_step"] = (
            "Lo script e' fallito: il traceback e' in stderr, i numeri di riga "
            "<script> sono quelli del tuo programma. I file in file_scritti sono "
            "stati scritti prima dell'errore."
        )
    err = proc.stderr or ""
    dep_out = _deposita_se_tagliato(ctx, stdout, tetto=ctx.budgets.command_stdout_max_chars,
                                    etichetta="stdout script",
                                    intestazione=f"script -- stdout, {len(stdout):,} caratteri")
    dep_err = _deposita_se_tagliato(ctx, err, tetto=ctx.budgets.command_stderr_max_chars,
                                    etichetta="stderr script",
                                    intestazione=f"script -- stderr, {len(err):,} caratteri")
    if dep_out:
        payload["stdout_deposito"] = dep_out
    if dep_err:
        payload["stderr_deposito"] = dep_err
    if not stdout.strip() and not err.strip():
        payload["output"] = "nessuno: lo script non ha stampato niente"
    return _ok({
        **payload,
        "stdout": smart_truncate(stdout, ctx.budgets.command_stdout_max_chars,
                                 label="stdout", consiglio=_consiglio_deposito(dep_out)),
        "stderr": smart_truncate(err, ctx.budgets.command_stderr_max_chars, head_ratio=0.35,
                                 label="stderr", consiglio=_consiglio_deposito(dep_err)),
    })


def tool_manage_memory(ctx: ToolContext, action: str, content: str = "") -> str:
    action = (action or "").strip().lower()
    if action == "add":
        ok, message = add_memory(ctx.memories, content)
        if ok:
            if not ctx.memories_changed():
                return _err(
                    "La memoria non e' stata scritta su disco.",
                    hint="Vale per questa conversazione, ma sparisce alla chiusura.",
                )
            return _ok({"status": "ok", "saved": message})
        return _ok({"status": "skipped", "reason": message})
    if action == "remove":
        if remove_memory(ctx.memories, content):
            if not ctx.memories_changed():
                return _err(
                    "La memoria non e' stata tolta dal disco.",
                    hint="Alla riapertura sara' di nuovo li'.",
                )
            return _ok({"status": "ok", "removed": content})
        return _err("Memoria non trovata.", hint="Chiama manage_memory con action='list'.")
    if action == "list":
        return _ok({"memories": [f"[{m['id']}] {m['text']}" for m in ctx.memories]})
    return _err(
        f"Azione '{action}' non supportata.", hint="Valori ammessi: add, remove, list."
    )




def _deposita_se_tagliato(
    ctx: ToolContext,
    testo: str,
    *,
    tetto: int,
    etichetta: str,
    intestazione: str = "",
) -> str | None:
    """Deposita il testo intero **solo se** il troncamento lo taglierebbe.

    Sotto il budget non si scrive niente: la sessione mediana non ha un
    problema di contesto (picco 8.059 token, misura del 23/08/2026) e non deve
    pagare una scrittura su disco per turno in cambio di niente.
    """
    if tetto <= 0 or len(testo or "") <= tetto:
        return None
    return deposito_mod.deposita(
        ctx.base, testo, etichetta=etichetta, intestazione=intestazione
    )


def _consiglio_deposito(percorso: str | None) -> str | None:
    """La frase che sostituisce quella falsa dentro il marcatore di taglio."""
    if not percorso:
        return None
    return (
        f"il testo intero e' in `{percorso}`: leggilo con read_files "
        "o cercaci dentro con search_files"
    )


def _annota_chiusura(
    ctx: ToolContext, step: Any, *, saltato: bool, era_gia_chiuso: bool
) -> None:
    """Imbuca un punto appena chiuso perche' ``agent`` ne distilli il pensiero.

    Vale anche sui punti **saltati**: e' li' che nasce piu' spesso uno
    ``SCARTATO``, cioe' il fatto che serve a non rifare una strada gia' provata.
    ``saltato`` viaggia insieme perche' finisce scritto nella voce archiviata:
    un punto abbandonato dopo una verifica rossa non deve rileggersi, fra dieci
    sessioni, come una conclusione raggiunta.

    ``complete`` su un punto gia' chiuso e' permesso -- ``Plan.complete`` non
    guarda lo stato di partenza, e va bene cosi': e' una mossa idempotente e
    rifiutarla costerebbe un round-trip per niente. Ma **archiviarla** due
    volte no: la libreria e' append-only, quindi un secondo estratto non
    correggerebbe il primo, gli si affiancherebbe, e l'indice che il modello
    rilegge ad ogni passo si riempirebbe di doppioni. Idempotente sul piano
    deve voler dire idempotente anche in archivio.
    """
    if era_gia_chiuso:
        return
    ctx.punti_chiusi.append(
        {"id": step.id, "text": step.text, "saltato": bool(saltato)}
    )


def _punto_sottinteso(plan: Any, action: str) -> tuple[Any, str] | None:
    """Su quale punto agire quando il modello non l'ha detto.

    Il caso: il modello finisce un punto e chiama ``complete`` senza
    ``step_id``. Il piano rispondeva "Nel piano non c'e' nessun punto ''" --
    formalmente vero e praticamente inutile, perche' il punto lo sapevano tutti
    e due: e' quello aperto, ce n'e' uno solo per volta per costruzione
    (``Plan.start``), ed e' scritto nel blocco di coda che il modello ha appena
    letto. Chiedere di ripetere un'informazione che l'harness possiede gia' e'
    un round-trip speso per niente, e su un modello piccolo e' un round-trip
    che spesso finisce in un secondo errore.

    Stessa famiglia della coercizione di ``steps`` da testo a lista poco piu'
    sopra: quando l'intenzione e' univoca, rifiutare e' corretto e inutile.
    Quando **non** e' univoca -- nessun punto aperto, o piu' d'uno senza che
    nessuno sia in corso -- non si indovina: si torna a chiedere.
    """
    corrente = plan.current
    aperti = plan.open_steps
    if action in ("complete", "skip"):
        if corrente is not None:
            return (corrente, "quello in corso")
        if len(aperti) == 1:
            return (aperti[0], "l'unico rimasto aperto")
        return None
    # ``start``: senza id vale "riprendi da dove sei", che e' un no-op se un
    # punto e' gia' aperto e apre il primo rimasto se non lo e'.
    if corrente is not None:
        return (corrente, "quello gia' in corso")
    if aperti:
        return (aperti[0], "il primo rimasto da fare")
    return None


def _e_chiuso(ctx: ToolContext, step_id: str) -> bool:
    """Lo stato del punto **prima** della mossa: dopo, sono tutti chiusi."""
    step = ctx.plan.get(str(step_id))
    return step is not None and step.status in (DONE, SKIPPED)


def tool_manage_plan(
    ctx: ToolContext,
    action: str,
    steps: Any = None,
    step_id: str = "",
    note: str = "",
    ignore_red: bool = False,
    obiettivo: str = "",
    fatto_quando: str = "",
    ambiguita: str = "",
) -> str:
    """Crea e aggiorna il piano di lavoro della conversazione.

    Le regole che contano non sono qui ma in ``core/plan.py`` (un punto aperto
    per volta) e in questa funzione (non si chiude un punto con una verifica
    rossa). Sono guardie, non consigli: tornano come errore del tool, che il
    modello e' costretto a leggere, invece che come una riga di prompt che puo'
    ignorare.
    """
    action = (action or "").strip().lower()
    # Il punto che l'harness ha aperto da se' chiudendo il precedente. Va detto
    # nel risultato e non lasciato al blocco del piano: li' il modello lo
    # leggerebbe un passo dopo, cioe' proprio nel passo che si vuole evitare.
    aperto: Any = None
    # Quello che il modello deve sapere ma che non impedisce l'operazione. Da
    # quando il piano non si blocca piu' su una verifica rossa, e' qui che
    # passa la differenza fra "fatto" e "fatto bene": il punto si chiude, e
    # accanto c'e' scritto cosa resta rosso.
    avvisi: list[str] = []
    # Il punto sottinteso si risolve **prima** di entrare nelle azioni, cosi'
    # che complete, skip e start vedano tutti lo stesso id e la nota finisca sul
    # punto giusto.
    if action in ("start", "complete", "skip") and not str(step_id or "").strip():
        sottinteso = _punto_sottinteso(ctx.plan, action)
        if sottinteso is None:
            if not ctx.plan.steps:
                return _err(
                    "Non c'e' ancora un piano.",
                    hint="Scrivilo con action='set' e l'elenco dei punti; il primo si apre da solo.",
                )
            if not ctx.plan.open_steps:
                return _err(
                    "Tutti i punti del piano sono gia' chiusi.",
                    hint=(
                        "Se resta del lavoro aggiungilo con action='add', "
                        "altrimenti scrivi il messaggio di chiusura."
                    ),
                )
            elenco = ", ".join(f"{s.id} ({s.text})" for s in ctx.plan.open_steps[:5])
            return _err(
                "Nessun punto e' in corso, quindi non so quale intendi.",
                hint=f"Passa step_id. Punti aperti: {elenco}.",
            )
        punto, perche = sottinteso
        step_id = punto.id
        avvisi.append(
            f"step_id non indicato: ho agito sul punto {punto.id} ('{punto.text}'), "
            f"{perche}. La prossima volta puoi ometterlo di nuovo, ma dirlo "
            "costa meno di un fraintendimento."
        )
    # Il compito riscritto. Un rito, non un invito (vedi ``complete`` e la sua
    # nota): il primo ``set`` del turno, o un ``add`` che riapre un piano gia'
    # tutto chiuso -- cioe' una richiesta nuova -- non passa senza. Le voci
    # scritte in un'altra chiamata dello stesso turno aggiornano quelle salve.
    contratto = contratto_da(
        {"obiettivo": obiettivo, "fatto_quando": fatto_quando, "ambiguita": ambiguita}
    )
    apre_lavoro = action == "set" or (action == "add" and not ctx.plan.open_steps)
    if apre_lavoro and ctx.riformula_compito and not ctx.contratto_del_turno:
        mancanti = mancanti_contratto(contratto)
        if mancanti:
            return _err(
                "Prima di aprire il piano riscrivi il compito con parole tue: "
                f"manca {', '.join(mancanti)}. Il piano non e' stato toccato.",
                hint=(
                    "Richiama manage_plan con gli stessi steps e in piu' "
                    "obiettivo='cosa vuole davvero l'utente, con i vincoli che "
                    "ha nominato (tool, file, formato)', fatto_quando='il "
                    "controllo concreto che dira' che e' finito' e, se c'e', "
                    "ambiguita='cosa la richiesta non dice e come lo risolvi'. "
                    "Una frase per voce."
                ),
            )
    chiuso_ora: Any = None
    try:
        if action == "set":
            if isinstance(steps, str):
                # Alcuni modelli passano l'elenco come testo a righe invece che
                # come array. Rifiutare sarebbe formalmente corretto e
                # praticamente inutile: l'intenzione e' chiarissima.
                steps = [r.strip(" -*\t") for r in steps.splitlines()]
            if not isinstance(steps, list):
                return _err(
                    "Con action='set' serve 'steps': l'elenco dei punti del piano.",
                    hint='Esempio: steps=["correggere _has_cycle", "far passare i test"]',
                )
            # Gli elementi passano cosi' come sono: una stringa porta il tipo
            # nel prefisso ('diagnosi: ...'), un oggetto nel campo 'tipo'.
            ctx.plan.set_steps([s if isinstance(s, dict) else str(s) for s in steps])
            # Anche qui: il primo punto lo apre l'harness. Scrivere il piano e
            # poi chiedere il permesso di cominciarlo erano due round-trip per
            # una decisione che non ha alternative.
            aperto = ctx.plan.avanza()
        elif action == "add":
            # ``steps`` puo' arrivare come lista: e' il tipo che ``set`` usa, e
            # un modello che ha appena scritto il piano ci ricasca. ``str()``
            # su una lista produceva un punto chiamato letteralmente ``['x']``.
            if isinstance(steps, (list, tuple)):
                nuovi = [
                    s if isinstance(s, dict) else str(s).strip()
                    for s in steps
                    if isinstance(s, dict) or str(s).strip()
                ]
                if not nuovi:
                    return _err(
                        "Nessun punto da aggiungere.",
                        hint="Passa steps=['testo del punto'] oppure note='...'.",
                    )
                for testo in nuovi:
                    ctx.plan.add(testo)
            else:
                testo = str(steps or note or step_id or "").strip()
                if not testo:
                    return _err(
                        "Nessun punto da aggiungere.",
                        hint="Passa steps=['testo del punto'] oppure note='...'.",
                    )
                ctx.plan.add(testo)
        elif action == "ipotesi":
            # Il registro delle prove di un punto di diagnosi. Non apre e non
            # chiude niente: e' lo stato del ragionamento scritto fuori dal
            # pensiero, che altrimenti si butta ad ogni turno e si ricostruisce
            # da capo ad ogni passo del debugging.
            ctx.plan.annota_ipotesi(str(note or ""), str(step_id or ""))
        elif action == "start":
            ctx.plan.start(step_id)
        elif action == "complete":
            # Qui stava il gancio fra il piano e il ciclo di verifica: nessun
            # punto si chiudeva finche' esisteva un comando rosso. Confondeva
            # due cose diverse -- aver finito un'attivita' e avere la suite
            # verde -- e su un lavoro in TDD la confusione costava il turno
            # intero: il rosso iniziale **e'** il risultato atteso di
            # "riprodurre il bug", il modello non poteva chiudere quel punto,
            # non poteva aprire il successivo (un punto per volta, plan.py), e
            # rilanciava lo stesso comando finche' i passi non finivano.
            #
            # Adesso il punto si chiude e la verifica resta rossa, scritta nel
            # registro e allegata a questo risultato. Il controllo forte non
            # sparisce: si sposta sulla chiusura del turno, dove il riepilogo
            # deve dichiarare i rossi rimasti, e sul registro, che non li
            # dimentica piu' quando un punto si chiude.
            ignore_red = bool(ignore_red)
            motivo = str(note or "").strip()
            rosso = ctx.red_command
            if ignore_red and rosso:
                if len(motivo) < 12:
                    # Non si rifiuta piu' la chiusura: si rifiuta la
                    # **giustificazione**. Il punto si chiude lo stesso e la
                    # verifica resta rossa, che e' esattamente cio' che accade
                    # quando non si sa dire perche' non conta. La frase resta il
                    # prezzo di archiviare un rosso, ma non e' piu' il prezzo di
                    # andare avanti: era quella coincidenza a creare lo stallo.
                    avvisi.append(
                        f"`{rosso}` resta rossa: ignore_red senza un motivo "
                        "scritto non giustifica niente. Se davvero non riguarda "
                        "il codice del progetto, richiama complete con "
                        "note='...' e una frase intera."
                    )
                else:
                    giustificata = ctx.giustifica_verifica(motivo, via="ignore_red")
                    if giustificata is not None:
                        comando = giustificata.get("comando") or rosso
                        # Il rosso giustificato resta scritto nel piano, dove si
                        # vede: un punto chiuso cosi' non deve somigliare a uno
                        # chiuso davvero.
                        note = f"[verifica rossa giustificata: {comando}] {motivo}"
                        ctx.rossi_ignorati.append(
                            {"step": str(step_id), "comando": comando,
                             "motivo": motivo, "via": "ignore_red"}
                        )
            gia_chiuso = _e_chiuso(ctx, step_id)
            chiuso = ctx.plan.complete(step_id, note)
            chiuso_ora = chiuso
            _annota_chiusura(ctx, chiuso, saltato=False, era_gia_chiuso=gia_chiuso)
            aperto = ctx.plan.avanza()
        elif action == "skip":
            # ``skip`` azzerava il registro delle verifiche esattamente come
            # ``ignore_red``, ma senza chiedere niente e senza contare. Adesso
            # non lo tocca affatto: rinunciare a un punto e' una decisione sul
            # lavoro, non un giudizio su un test, e usarla per far sparire un
            # rosso era l'uscita a costo zero accanto a quella che pretende una
            # frase. Su questo progetto la differenza fra un rito e un invito e'
            # misurata, e un'uscita gratuita da un guard-rail diventa la strada.
            motivo = str(note or "").strip()
            gia_chiuso = _e_chiuso(ctx, step_id)
            chiuso = ctx.plan.skip(step_id, motivo)
            chiuso_ora = chiuso
            _annota_chiusura(ctx, chiuso, saltato=True, era_gia_chiuso=gia_chiuso)
            aperto = ctx.plan.avanza()
        elif action == "show":
            return _ok({"plan": ctx.plan.to_list()})
        else:
            return _err(
                f"Azione '{action}' non supportata.",
                hint="Valori ammessi: set, start, complete, skip, add, ipotesi, show.",
            )
    except PlanError as exc:
        return _err(str(exc))

    if apre_lavoro and not ctx.contratto_del_turno:
        # Lavoro nuovo: il compito di prima non vale piu', anche se questa
        # chiamata non ne scrive uno (con ``riformula_compito`` spento).
        ctx.plan.contratto = contratto
        ctx.contratto_del_turno = bool(contratto)
    elif contratto and action in ("set", "add"):
        ctx.plan.contratto = {**ctx.plan.contratto, **contratto}
        ctx.contratto_del_turno = True

    ctx.plan_changed()
    # Il piano **non** torna qui dentro. Sta gia' nel blocco di coda, rispedito
    # integrale ad ogni passo da ``plan.render_block``: rimandarlo anche nel
    # risultato del tool significa scrivere la stessa cosa due volte nella
    # stessa richiesta. Misurato il 23/08/2026 sulle sessioni salvate:
    # ``manage_plan`` valeva il **13,5% di tutti i token di risultato dei
    # tool**, terzo dopo read_file e run_command, per un'informazione che il
    # modello aveva gia' davanti.
    #
    # Quello che resta e' cio' che il blocco di coda **non** dice: che
    # l'operazione e' riuscita, e cosa e' cambiato adesso -- ``current`` e
    # ``aperto_in_automatico`` vanno letti in questo passo, non al prossimo.
    esito: dict[str, Any] = {
        "status": "ok",
        "action": action,
        "punti": len(ctx.plan.steps),
        "current": ctx.plan.current.id if ctx.plan.current else None,
    }
    if chiuso_ora is not None:
        # Con lo step_id sottinteso il modello non sa da solo su cosa ha agito:
        # senza questa riga dovrebbe dedurlo dal blocco di coda al passo dopo,
        # che e' esattamente il passo che si vuole risparmiare.
        esito["punto_chiuso"] = {"id": chiuso_ora.id, "text": chiuso_ora.text}
    if ctx.rossi_ignorati:
        # Torna al modello ad ogni operazione sul piano: se ne ha gia'
        # archiviati due, deve saperlo prima di archiviarne un terzo.
        esito["rossi_ignorati"] = len(ctx.rossi_ignorati)
    # Lo stato della qualita' viaggia **accanto** all'avanzamento, non dentro.
    # E' il punto dell'intera separazione: senza questo campo, "il piano non si
    # blocca piu' sui rossi" vorrebbe dire solo che i rossi si vedono meno.
    qualita = ctx.quality_summary()
    pendenti = qualita.get("pendenti") or []
    if pendenti:
        esito["qualita"] = qualita
        prima = pendenti[0]
        comando = prima.get("comando") or prima.get("identita") or ""
        avvisi.append(
            f"Il punto e' aggiornato, la qualita' no: `{comando}` e' ancora "
            f"rossa ({len(pendenti)} verifica/he pendenti). Non rieseguirla "
            "senza aver cambiato qualcosa; se questo rosso e' il risultato "
            "atteso di questo punto, vai avanti col piano e sistemalo dove "
            "previsto. Il riepilogo finale dovra' dichiararlo."
        )
    if avvisi:
        esito["avvisi"] = avvisi
    if aperto is not None:
        esito["aperto_in_automatico"] = {"id": aperto.id, "text": aperto.text}
        esito["next_step"] = (
            f"Punto {aperto.id} aperto: {aperto.text}. Non serve action='start'. "
            "Fai la prossima azione concreta, e quando l'ultima azione di questo "
            "punto lo conclude chiudilo nello stesso passo."
        )
    elif ctx.plan.finished:
        esito["next_step"] = (
            "Tutti i punti sono chiusi. Se il lavoro chiesto e' davvero finito, "
            "scrivi adesso il messaggio di chiusura; se e' rimasto fuori "
            "qualcosa, aggiungilo al piano invece di farlo di nascosto."
        )
    return _ok(esito)




def tool_esplora(ctx: ToolContext, compito: str = "") -> str:
    """Manda un esploratore a rispondere a una domanda sul workspace.

    Quello che l'esploratore legge non entra nel tuo contesto: torna solo il
    referto. E' il motivo per cui esiste.
    """
    if ctx.on_delega is None:
        return _err(
            "La delega non e' disponibile in questa sessione.",
            hint="Cerca da solo con search_files e read_files.",
        )
    compito = str(compito or "").strip()
    if len(compito) < 12:
        return _err(
            "Il compito e' troppo vago per essere delegato.",
            hint=(
                "Scrivi una domanda chiusa e autosufficiente: l'esploratore "
                "non vede la conversazione, vede solo questa frase."
            ),
        )
    return _ok(ctx.on_delega(compito))




def tool_lavoratore(ctx: ToolContext, compito: str = "", file: list[str] | None = None,
                    fatto_quando: str = "") -> str:
    """Affida un compito chiuso, con un perimetro di file, a un sotto-turno che scrive."""
    from . import lavoratore as lavoratore_mod

    if ctx.on_lavoratore is None:
        return _err("I lavoratori non sono disponibili in questo turno.")
    compito = str(compito or "").strip()
    if len(compito) < 20:
        return _err("Il compito e' troppo vago.", hint=(
            "Il lavoratore non vede la conversazione: scrivi cosa fare, dove e "
            "come capire che e' fatto."))
    perimetro = lavoratore_mod.normalizza_perimetro(file)
    if isinstance(perimetro, str):
        return _err(perimetro)
    return _ok(ctx.on_lavoratore(compito, perimetro, str(fatto_quando or "")))


def tool_wiki_search(
    ctx: ToolContext,
    progetto: str = "",
    query: str = "",
) -> str:
    """Interroga la wiki di un progetto tramite l'agente manutentore.

    Il cercatore gira nella cartella di quel progetto, non in quella corrente:
    legge l'indice e le pagine, e torna solo il referto con i link alle pagine.
    Non puo' scrivere -- una chat consulta la wiki, non la modifica; la
    manutenzione si fa aprendo il progetto.
    """
    if ctx.on_wiki_search is None:
        return _err(
            "La ricerca nelle wiki non e' disponibile in questa sessione.",
            hint="Nessun progetto con la wiki: accendila nelle impostazioni di un progetto.",
        )
    if not str(progetto or "").strip():
        return _err(
            "Manca il nome del progetto.",
            hint="Passa 'progetto' col nome di uno dei progetti con la wiki.",
        )
    if len(str(query or "").strip()) < 8:
        return _err(
            "La query e' troppo vaga per essere delegata.",
            hint=(
                "Scrivi una domanda chiusa e autosufficiente: il cercatore "
                "non vede la conversazione, vede solo questa frase."
            ),
        )
    return _ok(ctx.on_wiki_search(progetto=progetto.strip(), query=query.strip()))




def tool_manage_notes(
    ctx: ToolContext, action: str, text: str = "", ambito: str = "chat"
) -> str:
    """Foglio di note del compito in corso, o memoria del progetto.

    Separato da ``manage_plan`` di proposito: il piano dice a che punto sei,
    le note dicono cosa hai capito. Mescolarli riempirebbe il piano di scoperte
    e lo renderebbe illeggibile proprio quando serve di piu'.

    Separato anche da ``manage_memory``: quella vale ovunque e sopravvive a
    tutte le sessioni, questa muore con il compito.

    ``ambito='progetto'`` scrive invece nella memoria del progetto: stesso
    gesto, altra durata. Non e' un terzo tool perche' la differenza fra i fogli
    e' **quanto vivono**, non cosa ci si scrive -- e uno schema in piu' si paga
    in finestra ad ogni passo di ogni turno. A un modello che scrive ancora
    ``'vault'`` (il nome di prima) risponde gia' la validazione dello schema
    con i valori ammessi; qui l'alias copre chi chiama la funzione direttamente.
    """
    action = (action or "").strip().lower()
    if (ambito or "chat").strip().lower() in ("progetto", "vault", "project"):
        return _note_del_progetto(ctx, action, text)
    try:
        if action == "add":
            nota = ctx.notes.add(text)
            esito: dict[str, Any] = {"status": "ok", "added": nota.to_dict()}
        elif action == "remove":
            nota = ctx.notes.remove(text)
            esito = {"status": "ok", "removed": nota.to_dict()}
        elif action == "clear":
            esito = {"status": "ok", "cleared": ctx.notes.clear()}
        elif action == "show":
            return _ok({"notes": ctx.notes.to_list()})
        else:
            return _err(
                f"Azione '{action}' non supportata.",
                hint="Valori ammessi: add, remove, clear, show.",
            )
    except NoteError as exc:
        return _err(str(exc))

    ctx.notes_changed()
    # Non si rimandano indietro tutte le note: sono gia' nel blocco di coda ad
    # ogni passo, e ripeterle qui sarebbe pagarle due volte per niente.
    return _ok({**esito, "action": action, "count": len(ctx.notes)})


def _tipo_dal_testo(testo: str) -> tuple[str, str]:
    """``"decisione: usiamo SQLite"`` -> ``("decisione", "usiamo SQLite")``.

    Il tipo della voce viaggia come prefisso del testo e non come parametro:
    un parametro in piu' nello schema si paga a ogni passo, e il prefisso e'
    la forma che un modello scrive comunque quando elenca.
    """
    testo = str(testo or "").strip()
    testa, sep, resto = testo.partition(":")
    if sep and 0 < len(testa) <= 20:
        tipo = progetto_mod._tipo(testa)
        if tipo != progetto_mod.TIPO_DI_SERIE or testa.strip().lower() in ("fatto", "fatti"):
            return tipo, resto.strip()
    return progetto_mod.TIPO_DI_SERIE, testo


def _note_del_progetto(ctx: ToolContext, action: str, text: str) -> str:
    """La memoria del progetto: quello che si e' stabilito **in questo posto**.

    Vale per tutte le conversazioni del progetto e non muore con nessuna di
    esse. Vive in ``.progetto.json``, cioe' dentro la cartella: la memoria
    segue la cartella, come il suo nome.
    """
    if not ctx.progetto_dir:
        return _err(
            "Qui non c'e' nessun progetto: questa cartella non ne fa parte.",
            hint="Senza ambito='progetto' la nota va nel foglio di questa chat.",
        )
    try:
        if action == "add":
            tipo, testo = _tipo_dal_testo(text)
            config, voce = progetto_mod.aggiungi_voce(
                ctx.progetto_dir, testo, tipo=tipo, autore="modello",
                chat=ctx.chat_id, titolo_chat=ctx.chat_titolo,
            )
            esito: dict[str, Any] = {"status": "ok", "added": {
                "id": voce.id, "tipo": voce.tipo, "testo": voce.testo}}
        elif action == "remove":
            config, voce = progetto_mod.togli_voce(ctx.progetto_dir, text, autore="modello")
            esito = {"status": "ok", "removed": {"id": voce.id, "testo": voce.testo}}
        elif action == "show":
            memoria = progetto_mod.leggi_config(ctx.progetto_dir).memoria
            return _ok({"memoria": [
                {"id": v.id, "tipo": v.tipo, "testo": v.testo, "autore": v.autore}
                for v in memoria
            ]})
        elif action == "clear":
            # Niente svuotamento in blocco. Il foglio di una chat si butta
            # perche' muore con lei comunque; questa e' il lavoro di mesi, e
            # una `clear` per sbaglio non ha un annulla.
            return _err(
                "La memoria del progetto non si svuota in blocco.",
                hint="Togli le voci superate una per una con action='remove'.",
            )
        else:
            return _err(
                f"Azione '{action}' non supportata.",
                hint="Valori ammessi con ambito='progetto': add, remove, show.",
            )
    except progetto_mod.MemoriaError as exc:
        return _err(str(exc))
    except progetto_mod.ScritturaError as exc:
        # La voce non e' finita sul disco. Va detto: il modello che legge
        # "registrata" ci costruisce sopra il resto del turno.
        return _err(
            f"Non ho potuto salvare la memoria del progetto: {exc}",
            hint="La voce NON e' stata registrata. Controlla i permessi della "
            "cartella del progetto, o riprova.",
        )

    ctx.progetto_memoria = tuple(config.memoria)
    ctx.progetto_memoria_changed()
    return _ok({**esito, "action": action, "ambito": "progetto", "count": len(config.memoria)})


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

# Lo stdout di ``sculta eval`` e' compatto (una riga per parte, una per
# query): oltre questo c'e' solo un modello con centinaia di parti.
_SCULTA_MAX_OUTPUT = 8000


def tool_sculta(
    ctx: ToolContext,
    action: str = "eval",
    file: str = "",
    script: str = "",
    out: list[str] | None = None,
    scene: bool = True,
    view: str = "",
    unit: str = "",
    topic: str = "",
) -> str:
    """Modellazione 3D con la CLI di Sculta: valuta, esporta, mostra.

    Gira sul processo del server come ``web_search``, non nella sandbox: il
    binario sta sulla macchina dell'harness e nell'immagine Docker no. Le
    uscite pero' passano da ``resolve_path``, quindi non scrive fuori dal
    workspace.
    """
    cmd = getattr(ctx, "sculta_cmd", None)
    if not cmd:
        raise WorkspaceError(
            "Il tool sculta non e' disponibile: Sculta non e' installata o e' "
            "spenta nelle impostazioni. Non insistere."
        )
    action = (action or "eval").strip().lower()
    timeout = max(10, int(ctx.timeout_s))

    if action == "spec":
        args = ["spec"]
        if topic:
            if topic not in sculta_mod.ARGOMENTI_SPEC:
                raise WorkspaceError(
                    f"topic '{topic}' sconosciuto: usa uno fra "
                    + ", ".join(sculta_mod.ARGOMENTI_SPEC) + "."
                )
            args += ["--topic", topic]
        proc = _lancia_sculta(ctx, [*cmd, *args], timeout)
        if proc.returncode != 0:
            return _err(f"sculta spec e' fallito: {(proc.stderr or proc.stdout).strip()[:2000]}")
        return _ok({"spec": proc.stdout.strip()})

    if action != "eval":
        raise WorkspaceError("action deve essere 'eval' o 'spec'.")

    if bool(file) == bool(script):
        raise WorkspaceError(
            "Passa esattamente uno fra 'file' (un .sculta del workspace, da "
            "preferire: lo correggi con edit_files) e 'script' (codice al volo)."
        )
    if file:
        sorgente = resolve_path(ctx.workspace, file)
        if not sorgente.is_file():
            raise WorkspaceError(
                f"'{file}' non esiste. Scrivi lo script con write_file e riprova."
            )
    else:
        sorgente = ensure_scratch(ctx) / "sculta_al_volo.sculta"
        sorgente.write_text(script, encoding="utf-8")

    uscite: dict[str, str] = {}
    scritti: list[Path] = []
    for voce in out or []:
        destinazione = resolve_path(ctx.workspace, str(voce))
        flag = sculta_mod.FLAG_PER_ESTENSIONE.get(destinazione.suffix.lower())
        if flag is None:
            raise WorkspaceError(
                f"Estensione di '{voce}' non supportata: usa "
                + ", ".join(sorted(sculta_mod.FLAG_PER_ESTENSIONE)) + "."
            )
        if flag in uscite:
            raise WorkspaceError(
                "Al massimo un file per tipo in 'out': una mesh "
                f"({', '.join(sculta_mod.ESTENSIONI_MESH)}), un .png e un .svg. "
                "Per un secondo formato fai un'altra chiamata."
            )
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        uscite[flag] = str(destinazione)
        scritti.append(destinazione)
    if view and view not in sculta_mod.VISTE:
        raise WorkspaceError("view deve essere uno fra " + ", ".join(sculta_mod.VISTE) + ".")
    if unit and unit not in sculta_mod.UNITA:
        raise WorkspaceError("unit deve essere uno fra " + ", ".join(sculta_mod.UNITA) + ".")

    prima = {p: p.stat().st_mtime_ns if p.exists() else None for p in scritti}
    args = sculta_mod.argomenti_eval(uscite, scene=bool(scene), view=view, unit=unit)
    proc = _lancia_sculta(ctx, [*cmd, *args, str(sorgente)], timeout)

    file_scritti = []
    for p in scritti:
        if p.exists() and p.stat().st_mtime_ns != prima[p]:
            file_scritti.append({"path": ctx.touch(p), "bytes": p.stat().st_size})
    esito = sculta_mod.ESITI.get(proc.returncode, f"exit code {proc.returncode}")
    risultato: dict[str, Any] = {
        "ok": proc.returncode == 0,
        "esito": esito,
        "output": smart_truncate(proc.stdout.strip(), _SCULTA_MAX_OUTPUT),
    }
    if proc.stderr.strip():
        risultato["stderr"] = smart_truncate(proc.stderr.strip(), 3000)
    if file_scritti:
        risultato["file"] = file_scritti
    if proc.returncode == 3:
        risultato["hint"] = (
            "Con --strict una mesh non a tenuta non si esporta. Cause tipiche: "
            "un taglio che sfiora una faccia (fai il cutter piu' alto del "
            "pezzo), due solidi uniti che si toccano senza sovrapporsi "
            "(sovrapponili di 0.02), bevel dopo shell invece che prima."
        )
    elif proc.returncode == 1:
        risultato["hint"] = (
            "Leggi la riga indicata nell'errore e correggi il file con "
            "edit_files. Se non ricordi la sintassi, action='spec'."
        )
    elif proc.returncode == 0 and any(p.suffix.lower() == ".png" for p in scritti):
        risultato["hint"] = (
            "Per far vedere il render all'utente: preview con action='file'."
        )
    return _ok(risultato)


def _lancia_sculta(
    ctx: ToolContext, args: list[str], timeout: int
) -> subprocess.CompletedProcess[str]:
    try:
        return run_bounded(
            args, cwd=str(ctx.base), timeout=timeout, env=sculta_mod.ambiente(args)
        )
    except subprocess.TimeoutExpired as exc:
        raise WorkspaceError(
            f"Sculta non ha risposto entro {timeout}s. Il primo avvio via npx "
            "scarica il pacchetto: riprova una volta; se si ripete, semplifica "
            "il modello (meno segs, meno booleane in serie)."
        ) from exc
    except OutputLimitExceeded as exc:
        raise WorkspaceError(str(exc)) from exc
    except OSError as exc:
        raise WorkspaceError(f"Impossibile avviare Sculta: {exc}") from exc



# Numero massimo di opzioni proposte: oltre, la scelta smette di essere una
# scelta e diventa un modulo da compilare.
MAX_QUESTION_OPTIONS = 4


def normalise_question(args: dict[str, Any]) -> dict[str, Any]:
    """Ripulisce gli argomenti di ``ask_user_question``.

    I modelli piccoli passano ``options`` in forme molto diverse: lista di
    stringhe, lista di dict ``{label, description}``, o una singola stringa con
    le alternative separate da virgola. Qui si normalizza tutto a una lista di
    ``{label, description}``.
    """
    question = str(args.get("question") or "").strip()
    raw_options = args.get("options")

    if isinstance(raw_options, str):
        raw_options = [part.strip() for part in raw_options.split(",") if part.strip()]
    if not isinstance(raw_options, list):
        raw_options = []

    options: list[dict[str, str]] = []
    for item in raw_options[:MAX_QUESTION_OPTIONS]:
        if isinstance(item, dict):
            label = str(item.get("label") or item.get("value") or "").strip()
            description = str(item.get("description") or "").strip()
        else:
            label, description = str(item).strip(), ""
        if label:
            options.append({"label": label[:120], "description": description[:240]})

    return {
        "question": question,
        "options": options,
        "allow_multiple": bool(args.get("allow_multiple")),
    }


# ---------------------------------------------------------------------------
# processo, simboli (15/12/2026, punto 3 del piano "modelli capaci")
# ---------------------------------------------------------------------------


def tool_processo(ctx: ToolContext, action: str, name: str | None = None,
                  command: str | None = None, lines: int | None = None,
                  attesa_sec: float | None = None) -> str:
    """Processi in background con un nome. Vedi ``core/strumenti/processi.py``."""
    nome = str(name or "").strip().lower()
    righe = max(1, min(int(lines or processi_mod.RIGHE_LOG), 400))
    if action == "list":
        return _ok({"processi": [
            {"name": p.nome, "command": p.comando[:200], "pid": p.pid,
             "vivo": processi_mod.vivo(ctx, p), "da_sec": round(time.time() - p.avviato)}
            for p in processi_mod.elenco(ctx)]})
    if not processi_mod.NOME_VALIDO.match(nome):
        return _err("Serve 'name': minuscole, cifre, - o _, fino a 24 caratteri (es. 'api').")
    if action == "start":
        comando = str(command or "").strip()
        if not comando:
            return _err("Con action='start' serve 'command'.")
        if ctx.readonly_request or ctx.filtro_comandi is not None or ctx.perimetro is not None:
            return _err("In questo turno non si avviano processi in background.")
        if not ctx.allow_dangerous_commands:
            blocco = motivo_del_blocco(comando, sandbox=ctx.sandbox, workdir=sandbox_mod.WORKDIR)
            if blocco is not None:
                return _err(blocco[0], hint=blocco[1])
        attivi = [p for p in processi_mod.elenco(ctx) if p.nome != nome]
        if len(attivi) >= processi_mod.MAX_PROCESSI:
            return _err(f"Ci sono gia' {len(attivi)} processi: "
                        + ", ".join(p.nome for p in attivi) + ".",
                        hint="Fermane uno con action='stop' prima di avviarne un altro.")
        env = None
        if ctx.sandbox != "docker":
            env = dict(os.environ)
            precedente = env.get("PYTHONPATH")
            env["PYTHONPATH"] = f"{ctx.base}{os.pathsep}{precedente}" if precedente else str(ctx.base)
        try:
            p = processi_mod.avvia(ctx, nome, comando, env=env)
        except (sandbox_mod.SandboxError, OSError) as exc:
            return _err(f"Avvio fallito: {exc}")
        attesa = max(0.0, min(float(2 if attesa_sec is None else attesa_sec), 30.0))
        fine = time.monotonic() + attesa
        while time.monotonic() < fine and processi_mod.vivo(ctx, p):
            time.sleep(0.2)
        vivo = processi_mod.vivo(ctx, p)
        esito = {"status": "ok" if vivo else "uscito", "name": nome, "pid": p.pid,
                 "vivo": vivo, "log": processi_mod.log(ctx, p, righe)}
        if not vivo and p.popen is not None:
            esito["returncode"] = p.popen.returncode
        return _ok(esito)
    p = next((q for q in processi_mod.elenco(ctx) if q.nome == nome), None)
    if p is None:
        return _err(f"Nessun processo '{nome}'.", hint="action='list' mostra quelli avviati.")
    if action == "logs":
        return _ok({"name": nome, "vivo": processi_mod.vivo(ctx, p),
                    "log": processi_mod.log(ctx, p, righe)})
    if action == "stop":
        coda = processi_mod.log(ctx, p, righe)
        processi_mod.ferma(ctx, nome)
        return _ok({"status": "ok", "name": nome, "fermato": True, "log": coda})
    return _err(f"action '{action}' sconosciuta: start, logs, stop, list.")


def tool_simboli(ctx: ToolContext, action: str, nome: str | None = None,
                 percorso: str | None = None) -> str:
    """Definizioni, usi ed elenco dei simboli. Vedi ``core/strumenti/simboli.py``."""
    base = Path(ctx.base)
    sotto = ""
    if percorso:
        try:
            sotto = resolve_path(ctx.workspace, percorso).relative_to(base).as_posix()
        except ValueError:
            return _err(f"'{percorso}' e' fuori dal workspace.")
        if not (base / sotto).exists():
            return _err(f"'{percorso}' non esiste.")
    if action == "elenco":
        if not sotto or not (base / sotto).is_file():
            return _err("Con action='elenco' serve 'percorso' di un file .py/.js/.ts.")
        trovati = simboli_mod.simboli_del_file(base, base / sotto)
        ctx.known_files.add(sotto)
        return _ok({"file": sotto, "simboli": [s.come_dict() for s in trovati]})
    if not nome or not str(nome).strip():
        return _err(f"Con action='{action}' serve 'nome' (es. 'avvia' o 'Coda.avvia').")
    nome = str(nome).strip()
    if action == "definizione":
        trovati = simboli_mod.definizioni(base, nome, sotto)
        esito: dict[str, Any] = {"nome": nome, "definizioni": [s.come_dict() for s in trovati]}
        if not trovati:
            esito["nota"] = "Nessuna definizione in .py/.js/.ts: prova search_files."
        return _ok(esito)
    if action == "usi":
        righe, troncato = simboli_mod.usi(base, nome, sotto)
        esito = {"nome": nome, "usi": righe}
        if troncato:
            esito["troncato"] = f"primi {simboli_mod.MAX_RISULTATI}: restringi con 'percorso'."
        return _ok(esito)
    return _err(f"action '{action}' sconosciuta: definizione, usi, elenco.")


def _aggiungi_diagnostica(ctx: ToolContext, name: str, result: str) -> str:
    """Accoda all'esito di una scrittura riuscita i difetti certi che vede ruff."""
    if not ctx.diagnostica or name not in _CON_DIAGNOSTICA:
        return result
    try:
        esito = json.loads(result)
    except ValueError:
        return result
    if not isinstance(esito, dict) or "error" in esito:
        return result
    file = [f for f in _file_scritti_dall_esito(name, result) if f.endswith(".py") and not is_scratch_path(f)]
    righe = diagnostica_mod.controlla(ctx.base, file) if file else []
    if not righe:
        return result
    esito["diagnostica"] = righe
    return json.dumps(esito, ensure_ascii=False)


_CON_DIAGNOSTICA = frozenset({"write_file", "edit_file", "edit_files", SCRIPT_TOOL})


TOOL_IMPLS: dict[str, Callable[..., str]] = {
    "list_files": tool_list_files,
    "web_search": tool_web_search,
    WEB_FETCH_TOOL: tool_web_fetch,
    "read_file": tool_read_file,
    "write_file": tool_write_file,
    "edit_file": tool_edit_file,
    "search_files": tool_search_files,
    "run_command": tool_run_command,
    "manage_memory": tool_manage_memory,
    PLAN_TOOL: tool_manage_plan,
    NOTES_TOOL: tool_manage_notes,
    DELEGA_TOOL: tool_esplora,
    WIKI_SEARCH_TOOL: tool_wiki_search,
    PREVIEW_TOOL: tool_preview,
    SCULTA_TOOL: tool_sculta,
    SCRIPT_TOOL: tool_script,
    "edit_files": tool_edit_files,
    "read_files": tool_read_files,
    "processo": tool_processo,
    "simboli": tool_simboli,
    "lavoratore": tool_lavoratore,
}

# Parametri accettati da ciascun tool: filtra gli argomenti allucinati dal
# modello, che altrimenti farebbero esplodere la chiamata con TypeError.
_ALLOWED_ARGS: dict[str, set[str]] = {
    "list_files": {"subfolder", "depth", "pattern"},
    "read_file": {"filepath", "start_line", "end_line"},
    "write_file": {"filepath", "content"},
    "edit_file": {"filepath", "old_string", "new_string", "replace_all"},
    "search_files": {"pattern", "glob", "subfolder", "output_mode", "context_lines", "case_sensitive"},
    "run_command": {"command", "timeout_sec"},
    "manage_memory": {"action", "content"},
    PLAN_TOOL: {"action", "steps", "step_id", "note", "ignore_red", "obiettivo", "fatto_quando", "ambiguita"},
    NOTES_TOOL: {"action", "text", "ambito"},
    DELEGA_TOOL: {"compito"},
    WIKI_SEARCH_TOOL: {"progetto", "query"},
    PREVIEW_TOOL: {"action", "path", "command", "port", "url_path", "wait_s",
                   "width", "height"},
    ASK_USER_TOOL: {"question", "options", "allow_multiple"},
    WEB_SEARCH_TOOL: {"query", "max_results"},
    WEB_FETCH_TOOL: {"url"},
    SCULTA_TOOL: {"action", "file", "script", "out", "scene", "view", "unit", "topic"},
    SCRIPT_TOOL: {"code", "timeout_sec"},
    "edit_files": {"edits"},
    "read_files": {"files"},
    "processo": {"action", "name", "command", "lines", "attesa_sec"},
    "simboli": {"action", "nome", "percorso"},
    "lavoratore": {"compito", "file", "fatto_quando"},
}


def validate_tool_arguments(name: str, args: Any) -> dict[str, Any] | None:
    """Validate a tool call without executing it, including question tools.

    Error fields preserve the existing ``error``/``hint`` protocol and add
    machine-readable diagnostics for bounded self-correction in the agent loop.
    """
    schema = _TOOL_PARAMETER_SCHEMAS.get(name) if isinstance(name, str) else None
    if schema is None:
        return {"error": "Tool sconosciuto.", "error_code": "unknown_tool",
                "tool": str(name)[:80], "retryable": False,
                "hint": "Scegli un tool presente nello schema di questo turno."}
    details = validate_arguments(args, schema)
    if not details and isinstance(args, dict):
        for field_name in ("filepath", "subfolder", "path", "command"):
            value = args.get(field_name)
            if isinstance(value, str) and "\0" in value:
                details.append({"path": f"$.{field_name}", "message": "Carattere NUL vietato."})
        letture = {"read_file": [args], "read_files": args.get("files")}.get(name) or []
        for i, voce in enumerate(letture):
            if voce.get("start_line", 1) > voce.get("end_line", 2**63):
                dove = f"$.files[{i}].end_line" if name == "read_files" else "$.end_line"
                details.append({"path": dove, "message": "Deve essere >= start_line."})
    if not details:
        return None
    return {"error": f"Argomenti non validi per '{name}'.", "error_code": "invalid_arguments",
            "tool": name, "retryable": False, "details": details,
            "hint": "Correggi i campi indicati e invia una nuova chiamata conforme allo schema. "
                    "Nessuna azione e' stata eseguita; non ripetere gli stessi argomenti. "
                    + " ".join(d["message"] for d in details)}


def dispatch(ctx: ToolContext, name: str, args: dict[str, Any]) -> str:
    """Authorize and validate before entering a tool's side-effect boundary."""
    impl = TOOL_IMPLS.get(name) if isinstance(name, str) else None
    if impl is None:
        return _err(
            f"Tool '{name}' inesistente.",
            hint="Tool disponibili: " + ", ".join(sorted(TOOL_IMPLS)),
        )
    # Il permesso si controlla **qui**, dove si esegue, e non nello schema.
    # Lo schema dice al modello cosa esiste; il recupero delle chiamate
    # scritte come testo (``parse_text_tool_calls``) non lo consulta, e in un
    # sotto-turno di sola lettura era l'unica cosa che separasse
    # l'esploratore da ``run_command``.
    if not ctx.puo_usare(name):
        return _err(
            f"Tool '{name}' non disponibile in questo turno.",
            hint="Strumenti di questo turno: "
            + ", ".join(sorted(ctx.tool_consentiti or ())),
        )
    args = normalizza_argomenti(name, args)
    invalid = validate_tool_arguments(name, args)
    if invalid is not None:
        return _ok(invalid)
    try:
        # Keep file transactions ordered across contexts sharing a workspace.
        if name in {"read_file", "write_file", "edit_file"}:
            path = resolve_path(ctx.workspace, args["filepath"])
            with _FILE_LOCKS[hash(str(path)) % len(_FILE_LOCKS)]:
                result = impl(ctx, **args)
        else:
            result = impl(ctx, **args)
    except WorkspaceError as exc:
        return _err(str(exc), hint=getattr(exc, "hint", ""))
    except Exception as exc:
        logger.exception("Unexpected failure in tool %s", name)
        # C'era un ramo ``except TypeError`` separato che diceva al modello
        # "argomenti non validi" e gli allegava l'elenco dei parametri ammessi.
        # Ma ``clean`` e' gia' filtrato su ``_ALLOWED_ARGS`` due righe sopra,
        # quindi un TypeError da firma sbagliata non arriva quasi mai qui --
        # mentre ci arriva **ogni** TypeError sollevato DENTRO
        # l'implementazione: un None in un confronto, una concatenazione fra
        # tipi diversi trenta righe piu' giu'.
        #
        # Al modello arrivava un ordine esplicito e falso, e il modello faceva
        # la cosa che gli era stata detta: riprovare con altri argomenti. E ci
        # riprovava finche' non finivano i passi, per un difetto dell'harness
        # con cui gli argomenti non c'entravano niente. Un messaggio falso e
        # generico verrebbe ignorato; uno falso e *specifico* viene seguito.
        return _err(
            f"Errore interno nel tool '{name}': {type(exc).__name__}: {exc}",
            hint="Non e' un problema degli argomenti: non riprovare la stessa "
            "chiamata cambiandoli. Prova un'altra strada, oppure segnala il "
            "guasto nella risposta.",
        )

    if ctx.comandi_in_corso and name in _CON_DIAGNOSTICA:
        attesa_mod.annota_scritture(ctx, _file_scritti_dall_esito(name, result))
    return _deposita_risultato_lungo(ctx, name, _aggiungi_diagnostica(ctx, name, result))


def _file_scritti_dall_esito(name: str, result: str) -> list[str]:
    """I percorsi che una scrittura riuscita dichiara nel suo esito."""
    try:
        esito = json.loads(result)
    except ValueError:
        return []
    if not isinstance(esito, dict) or "error" in esito:
        return []
    if name == "edit_files":
        voci = esito.get("files", [])
    elif name == SCRIPT_TOOL:
        voci = esito.get("file_scritti", [])
    else:
        return [str(esito.get("filepath") or "")]
    return [str(f.get("filepath") or "") for f in voci if isinstance(f, dict)]


# Tool il cui troncamento non perde niente: ``read_file`` si rilegge per
# intervalli (``start_line``/``end_line``), e chi deposita gia' da se' porta il
# suo handle. Per gli altri il taglio in contesto (``compact_result``) era una
# difesa con perdita senza indirizzo.
_SENZA_DEPOSITO_GENERICO = frozenset({"read_file", "read_files", "run_command", "search_files"})


def _deposita_risultato_lungo(ctx: ToolContext, name: str, result: str) -> str:
    """Rete generica del deposito: un risultato oltre il budget lascia un handle.

    ``run_command`` e ``search_files`` depositano da se', con il taglio fatto
    a mano e la frase giusta dentro il marcatore. Tutti gli altri tool
    (``web_search``, ``list_files``, ``wiki_search``, ``esplora``...) venivano
    tagliati solo da ``compact_result`` quando il risultato entrava in
    contesto, e la parte tagliata non stava da nessuna parte. Qui il testo
    intero va in ``.deposito/`` e il risultato guadagna la chiave
    ``deposito``, che ``compact_result`` tiene sempre (``REFERENCE_KEYS``).

    Sotto il budget non cambia niente: nessuna scrittura, stesso risultato.
    """
    if (
        name in _SENZA_DEPOSITO_GENERICO
        or len(result or "") <= ctx.budgets.tool_result_max_chars
    ):
        return result
    try:
        payload = json.loads(result)
    except (ValueError, RecursionError):
        return result
    if not isinstance(payload, dict) or "error" in payload or (
        payload.keys() & {"deposito", "stdout_deposito", "stderr_deposito"}
    ):
        return result
    parti = []
    for chiave, valore in payload.items():
        corpo = valore if isinstance(valore, str) else json.dumps(
            valore, ensure_ascii=False, indent=1
        )
        parti.append(f"## {chiave}\n{corpo}")
    percorso = deposito_mod.deposita(
        ctx.base, "\n\n".join(parti), etichetta=name,
        intestazione=f"risultato intero di {name}",
    )
    if not percorso:
        return result
    payload["deposito"] = percorso
    return _ok(payload)


SNAPSHOT_DEPTH = 3
SNAPSHOT_MAX_ENTRIES = 140


def workspace_snapshot(
    workspace: str,
    *,
    depth: int = SNAPSHOT_DEPTH,
    max_entries: int = SNAPSHOT_MAX_ENTRIES,
) -> str:
    """Albero del workspace per l'environment header.

    Va **piu' in profondita' della sola radice** perche' questo albero e' il
    modo con cui l'agente "guarda il workspace" senza spendere un giro di
    generazione: se qui c'e' solo il primo livello, per sapere cosa contiene
    ``core/`` deve chiamare ``list_files``, cioe' pagare una chiamata al
    modello per un'informazione che costa una lettura di directory.

    Resta **deterministico** a parita' di contenuto del disco: ordinamento
    stabile, nessun timestamp, nessun contatore variabile. E' la condizione
    perche' il prefisso del prompt sia byte-identico fra i passi agentici e il
    KV cache venga riusato.
    """
    root = Path(workspace)
    if not root.is_dir():
        return "(workspace inesistente)"

    lines: list[str] = []
    truncated = False
    n_dirs = 0
    n_files = 0

    def walk(directory: Path, prefix: str, level: int) -> None:
        nonlocal truncated, n_dirs, n_files
        if level > depth or truncated:
            return
        try:
            entries = sorted(
                directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower())
            )
        except OSError:
            return
        for entry in entries:
            if _da_saltare(entry.name):
                continue
            if len(lines) >= max_entries:
                truncated = True
                return
            if entry.is_dir():
                n_dirs += 1
                lines.append(f"{prefix}{entry.name}/")
                walk(entry, prefix + "  ", level + 1)
            else:
                n_files += 1
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                lines.append(f"{prefix}{entry.name} ({size:,} B)")

    walk(root, "", 1)
    if not lines:
        return "(workspace vuoto)"

    tree = "\n".join(lines)
    footer = f"\n[{n_dirs} cartelle, {n_files} file entro {depth} livelli]"
    if truncated:
        footer = (
            f"\n[elenco troncato a {max_entries} voci: il progetto e' grande, "
            "usa search_files invece di esplorare a mano]"
        )
    return tree + footer


def platform_summary() -> str:
    return f"{platform.system()} {platform.release()} / Python {platform.python_version()}"
