"""Lo stato del processo: impostazioni, memorie, conversazioni caricate.

``AppState`` stava in mezzo alle rotte di ``server/main.py`` (4.100 righe),
e una modifica alla persistenza delle sessioni si rileggeva in mezzo a quelle
dell'API. ``server/main.py`` crea l'istanza (``STATE``) e ri-esporta la
classe: i test che fanno ``server_main.STATE = server_main.AppState()``
continuano a funzionare, perche' le rotte leggono ``STATE`` dal loro modulo.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from core import memory as memory_mod
from core import notes as notes_mod
from core import plan as plan_mod
from core import progetto as progetto_mod
from core import sandbox as sandbox_mod
from core import sculta as sculta_mod
from core import session as session_mod
from core import settings as settings_mod
from core import skills as skills_mod
from core.strumenti import attesa as attesa_mod
from core.backend import build_backend, forget_model_info
from core.config import (
    SKILLS_DIR,
    SKILLS_SUBDIR_WORKSPACE,
    THINK_AUTO_LEVEL,
    GenParams,
    resolve_think,
    resolve_tristate,
)
from core.prompts import (
    SYSTEM_PROMPT,
    TAG_AGGIORNAMENTO,
    aggiornamento_albero,
    append_web_search_clause,
    build_attachments_block,
    build_env_header,
    build_system_prompt,
    is_stock_prompt,
    pick_system_prompt,
)
from core.textutils import estimate_tokens
from core.tools import (
    SCRIPT_TOOLS,
    SCRIPT_TOOLS_LEAN,
    RICCHI_TOOLS,
    RICCHI_TOOLS_LEAN,
    LAVORATORE_TOOLS,
    LAVORATORE_TOOLS_LEAN,
    SCULTA_TOOLS,
    SCULTA_TOOLS_LEAN,
    TOOLS_SCHEMA,
    TOOLS_SCHEMA_LEAN,
    con_immagini,
    WEB_SEARCH_TOOLS,
    WEB_SEARCH_TOOLS_LEAN,
    WIKI_SEARCH_TOOL,
    ToolContext,
    load_images_b64,
    workspace_snapshot,
)

# Lo stesso nome di logger di quando la classe stava in ``server.main``: chi
# filtra i log per modulo non deve accorgersi dello spostamento.
_LOGGER = logging.getLogger("server.main")


# Il conto dei token degli schemi dipende da quale versione si sta mandando.
TOOL_SCHEMA_TOKENS_FULL = estimate_tokens(json.dumps(TOOLS_SCHEMA))
TOOL_SCHEMA_TOKENS_LEAN = estimate_tokens(json.dumps(TOOLS_SCHEMA_LEAN))
# ---------------------------------------------------------------------------
# Stato del processo
# ---------------------------------------------------------------------------


class AppState:
    """Impostazioni, memorie e conversazioni caricate.

    Le conversazioni sono indirizzate per id, non c'e' piu' una "sessione
    corrente" lato server: e' il client a dire su quale sta lavorando. Cosi'
    un turno in corso su A non viene disturbato se la UI passa a guardare B.
    """

    # Prima che ``__init__`` abbia finito (o in uno stato montato a meta') la
    # risposta sulle capability e' quella prudente, non un errore.
    _lock = threading.RLock()
    _backend: Any = None
    _vision: tuple[tuple[Any, ...], bool] | None = None

    def __init__(self) -> None:
        # Default con sopra le scelte dell'ultimo avvio. Il system prompt entra
        # nel file solo se l'utente l'ha riscritto: vedi core/settings.py.
        self.settings: dict[str, Any] = settings_mod.load_settings()
        self.settings.setdefault("system_prompt", SYSTEM_PROMPT)
        self.memories = memory_mod.load_memories()
        self._sessions: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()
        # Cache dei derivati costosi: vedi backend(), env_header() e
        # thinking_enabled(). Tutti e tre finivano per fare I/O (rete o disco)
        # ad ogni apertura di chat.
        self._backend: Any = None
        self._backend_key: tuple[Any, ...] | None = None
        self._env_header: str | None = None
        self._env_header_for: tuple[str, str] | None = None
        self._think: tuple[tuple[Any, ...], bool] | None = None
        self._vision: tuple[tuple[Any, ...], bool] | None = None
        # Cartelle gia' spazzate dai container rimasti in piedi da prima di un
        # riavvio: una volta per cartella e per avvio. Vedi ``smonta_se_serve``.
        self._spazzate: set[str] = set()
        # Bootstrap pigro: la sessione piu' recente si carica alla prima
        # richiesta, non qui. Il file puo' pesare megabyte e veniva letto e
        # parsato durante l'import del modulo, prima ancora che il server si
        # mettese in ascolto; cosi' l'avvio non paga piu' il JSON piu' grande.
        self._booted = False
        self._last_opened: str = ""

    def _ensure_bootstrap(self) -> None:
        """Alla prima lettura di ``last_opened``: ripristina l'ultima sessione.

        Doppio check sul flag: fuori dal lock per la via veloce, sotto il lock
        per chi arriva mentre un altro sta ancora facendo il bootstrap.
        """
        if self._booted:
            return
        with self._lock:
            if self._booted:
                return
            bootstrap: dict[str, Any] = {}
            session_mod.bootstrap_session(bootstrap)
            self._sessions[bootstrap["current_session_id"]] = bootstrap
            self._last_opened = bootstrap["current_session_id"]
            self._booted = True

    @property
    def last_opened(self) -> str:
        self._ensure_bootstrap()
        return self._last_opened

    @last_opened.setter
    def last_opened(self, value: str) -> None:
        # Chi apre una conversazione la sta per usare subito: se il bootstrap
        # non e' ancora avvenuto meglio farlo adesso, non rimandarlo.
        self._ensure_bootstrap()
        self._last_opened = value

    def persist(self) -> None:
        """Scrive le preferenze su disco. Va chiamata dopo ogni modifica.

        Non e' un salvataggio periodico di proposito: l'utente cambia
        un'impostazione e si aspetta che valga anche domani, non che valga se
        chiude l'app nel momento giusto.
        """
        settings_mod.save_settings(self.settings)

    # -- conversazioni -----------------------------------------------------

    def sessioni_aperte(self) -> list[dict[str, Any]]:
        """Istantanea delle conversazioni tenute in memoria.

        ``_sessions`` e' privato e lo mutano i worker dei turni: leggerlo da
        fuori senza lucchetto -- come faceva ``smonta_se_serve`` -- e' una
        iterazione su un dizionario che un altro thread puo' cambiare sotto.
        Qui la copia si fa **dentro** il lucchetto, e chi legge ha una lista
        che nessuno tocca piu'.
        """
        with self._lock:
            return list(self._sessions.values())

    def prima_spazzata(self, chiave: str) -> bool:
        """True la prima volta che si vede questa cartella in questo processo.

        Segna e risponde in un gesto solo: ``chiave not in`` seguito da
        ``add`` sono due operazioni, e due chat aperte insieme passavano
        entrambe per la prima volta -- cioe' due spazzate di Docker invece di
        una, che e' proprio il costo che questa memoria esisteva per togliere.
        """
        with self._lock:
            if chiave in self._spazzate:
                return False
            self._spazzate.add(chiave)
            return True

    def session(self, session_id: str) -> dict[str, Any]:
        """Carica (o recupera dalla cache) una conversazione."""
        with self._lock:
            cached = self._sessions.get(session_id)
            if cached is not None:
                return cached
        loaded: dict[str, Any] = {}
        if not session_mod.load_session(loaded, session_id):
            raise HTTPException(404, "Conversazione non trovata.")
        with self._lock:
            self._sessions.setdefault(session_id, loaded)
            return self._sessions[session_id]

    def messages(self, session_id: str) -> list[dict[str, Any]]:
        return self.session(session_id).setdefault("messages", [])

    def _string_set(self, session_id: str, key: str) -> set[str]:
        session = self.session(session_id)
        current = session.get(key)
        if not isinstance(current, set):
            current = set(current or [])
            session[key] = current
        return current

    def touched(self, session_id: str) -> set[str]:
        return self._string_set(session_id, "touched_files")

    def attachments(self, session_id: str) -> list[dict[str, Any]]:
        session = self.session(session_id)
        current = session.get("attachments")
        if not isinstance(current, list):
            current = []
            session["attachments"] = current
        return current

    def known(self, session_id: str) -> set[str]:
        """File gia' letti (o scritti) in questa conversazione."""
        return self._string_set(session_id, "known_files")

    def preview_ports(self) -> tuple[int, int] | None:
        """Intervallo di porte da pubblicare, o None se non ha senso.

        Tre condizioni, tutte necessarie: l'utente le vuole, i comandi girano
        davvero in un container (sull'host non c'e' niente da pubblicare) e il
        container ha rete (senza, docker rifiuterebbe la pubblicazione).
        """
        s = self.settings
        if not s.get("preview_ports_enabled"):
            return None
        if str(s.get("sandbox")) != "docker" or not s.get("sandbox_network"):
            return None
        return sandbox_mod.port_range(
            int(s.get("preview_port_base") or 0), int(s.get("preview_port_count") or 0)
        )

    def preview(self, session_id: str) -> dict[str, Any] | None:
        return self.session(session_id).get("preview") or None

    def store_preview(self, session_id: str, payload: dict[str, Any] | None) -> None:
        self.session(session_id)["preview"] = payload

    def ricorda_web_search(self, session_id: str, acceso: bool) -> None:
        """Stato della goccia con cui e' partito l'ultimo turno.

        Vive in memoria e non sul disco di proposito: serve solo a riprendere
        un turno sospeso da una domanda all'utente, che e' una cosa che comincia
        e finisce dentro lo stesso processo. Se il server viene riavviato con
        una domanda in sospeso, si riparte da spenta -- il verso giusto in cui
        sbagliare per un permesso.
        """
        self.session(session_id)["web_search"] = bool(acceso)

    def ricorda_think_level(self, session_id: str, livello: str | None) -> None:
        """Livello di pensiero della goccia con cui e' partito il turno.

        Stessa vita effimera di ``web_search``: serve solo alla ripresa dopo
        ``ask_user_question``, che resta nello stesso processo.
        """
        self.session(session_id)["think_level"] = livello

    def think_level_di(self, session_id: str) -> str | None:
        """Livello di pensiero scelto dal composer per il turno in corso."""
        return self.session(session_id).get("think_level")

    def web_search_di(self, session_id: str) -> bool:
        return bool(self.session(session_id).get("web_search"))

    def ferma_anteprime(self) -> bool:
        """Ferma i processi in background e poi smonta il container della sandbox.

        La parte che conta e' la seconda: ``ensure_container`` pubblica
        l'intero intervallo con un solo ``-p``, e Docker tiene i proxy sulle
        porte dell'host per tutta la vita del container -- dentro ci sia una
        preview o no. Un cambio chat mentre le app di un'altra conversazione
        stanno girando non libera dunque niente, finche' il container vive;
        e' anche per questo che ogni nuovo turno riprova ``-p`` sulle stesse
        porte e puo' fallire al bind se un altro harness usa gia' la base.

        Il container e' senza stato (il lavoro e' nel volume del workspace),
        quindi non si perde niente, a parte i log dei processi in background.
        Non deve mai alzare eccezione: un guasto qui non puo' bloccare l'apertura
        di una conversazione.
        """
        fermato = False
        try:
            s = self.settings
            if (
                str(s.get("sandbox")) == "docker"
                and s.get("sandbox_network")
                and Path(self.settings["workspace_dir"]).is_dir()
            ):
                kwargs = {
                    "image": str(self.settings["docker_image"]),
                    "network": True,
                    "ports": self.preview_ports(),
                }
                ws = str(self.settings["workspace_dir"])
                if sandbox_mod.background_live(ws):
                    # L'harness ha davvero avviato un'app in background: si
                    # ferma per slot, come prima.
                    fermato = (
                        sandbox_mod.stop_background(ws, **kwargs)
                        or bool(sandbox_mod.stop(ws))
                    )
                else:
                    # Nessun marchio su disco: non esiste un processo da
                    # uccidere e non si ricrea il container per verificarlo --
                    # era la causa del cambio-chat lento. Resta una spazzata
                    # leggera per eventuali container rimasti in piedi (es. da
                    # prima di un riavvio): una sola verifica se c'e' gia' tutto pulito.
                    fermato = bool(sandbox_mod.stop(ws))
                if fermato:
                    # I pannelli di anteprima delle altre conversazioni puntano
                    # a porte che non esistono piu': senza questo passo restereb-
                    # bero link morti fino al prossimo serve.
                    for sessione in self.sessioni_aperte():
                        sessione.pop("preview", None)
        except Exception:  # noqa: BLE001 - mai bloccare il cambio chat
            # Nessun canale per l'errore: chi chiama questa funzione sta
            # aprendo una conversazione, e non c'e' niente che possa fare con
            # un guasto di Docker. Il fork aveva un parametro ``eccezione`` per
            # raccoglierlo, che nessuno dei tre chiamanti passava mai.
            return fermato
        return fermato

    def plan(self, session_id: str) -> plan_mod.Plan:
        """Piano di lavoro della conversazione, ricostruito dal disco."""
        session = self.session(session_id)
        return plan_mod.Plan.from_list(session.get("plan"), session.get("contratto"))

    def store_plan(self, session_id: str, plan: plan_mod.Plan) -> None:
        session = self.session(session_id)
        session["plan"] = plan.to_list()
        session["contratto"] = dict(plan.contratto)

    def notes(self, session_id: str) -> notes_mod.Notes:
        """Foglio di note della conversazione, ricostruito dal disco."""
        return notes_mod.Notes.from_list(self.session(session_id).get("notes"))

    def store_notes(self, session_id: str, notes: notes_mod.Notes) -> None:
        self.session(session_id)["notes"] = notes.to_list()

    def save(self, session_id: str, *, riscrivi: bool = False) -> None:
        session = self._sessions.get(session_id)
        if session is not None:
            # Con cosa e' stata fatta questa conversazione. ``save_session``
            # scriveva questi due campi da sempre, ma nessuno li riempiva: il
            # modello restava "" e il workspace era la cwd del processo, che
            # coincide con la cartella di lavoro solo se l'harness e' stato
            # lanciato da li'. Su una chat riletta domani -- o mandata a
            # qualcuno per confrontare due modelli -- era proprio
            # l'informazione che mancava.
            session.setdefault("model_name", self.settings["model_name"])
            session.setdefault("workspace_dir", self.settings["workspace_dir"])
            if session_mod.save_session(session, force=True, riscrivi=riscrivi) is False:
                detail = str(session.get("save_error") or "Salvataggio della conversazione fallito.")
                _LOGGER.error("Session %s persistence failed: %s", session_id, detail)
                raise OSError(detail)

    def workspace_di(self, session_id: str) -> str:
        """La cartella su cui questa conversazione ha lavorato.

        E' registrata ad ogni salvataggio. Riaprendo una chat di ieri e' il
        dato che permette di rimettere l'harness dov'era: una conversazione
        parla di *quel* progetto, e ritrovarsela puntata su un altro workspace
        significa che il primo comando lavora sui file sbagliati.
        """
        return str(self.session(session_id).get("workspace_dir") or "")

    def new_session(self) -> str:
        fresh: dict[str, Any] = {}
        session_id = session_mod.new_session(fresh)
        # La chat nuova nasce sulla cartella aperta adesso: cosi' il legame
        # esiste dal primo istante, non dal primo salvataggio.
        fresh["workspace_dir"] = self.settings["workspace_dir"]
        with self._lock:
            self._sessions[session_id] = fresh
        self.last_opened = session_id
        return session_id

    def drop(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)

    # -- derivati ----------------------------------------------------------

    def thinking_enabled(self) -> bool:
        """Canale di ragionamento nativo: acceso solo se il modello ce l'ha.

        Con ``auto`` si guarda la capability ``thinking`` che Ollama dichiara
        (qwen3, deepseek-r1). Su un instruct normale il parametro non farebbe
        nulla, e chiedere <think> nel prompt sarebbe solo rumore che compete
        con le tool call.
        """
        setting = self.settings["native_think"]
        if isinstance(setting, bool) or str(setting).lower() != "auto":
            return bool(resolve_think(setting, None))

        # Il rilevamento costa una POST /api/show: memorizzarlo per
        # (endpoint, modello) evita di rifarla ad ogni apertura di chat.
        key = (self.settings["api_base"], self.settings["model_name"])
        if self._think is not None and self._think[0] == key:
            return self._think[1]
        backend = self._backend_se_gia_pronto()
        if backend is None:
            # Nessun backend costruito: qui non si costruisce. Vedi
            # ``_backend_se_gia_pronto``.
            return resolve_tristate("auto", None)
        detected = (
            backend.supports_thinking(self.settings["model_name"])
            if hasattr(backend, "supports_thinking")
            else None
        )
        value = resolve_tristate("auto", detected)
        if detected is not None:      # se Ollama non risponde, si riprova dopo
            self._think = (key, value)
        return value

    def limiti(self):
        """Le impostazioni contro la finestra vera del server (``core/limiti``).

        Senza una finestra dichiarata (Ollama, endpoint OpenAI) il confronto
        si fa sul ``num_ctx`` impostato: risposta e soglia contro la finestra
        vanno controllate lo stesso.
        """
        from core import limiti as limiti_mod

        dal_server = getattr(self.backend(), "server_num_ctx", None)
        try:
            finestra = dal_server() if callable(dal_server) else None
        except Exception:  # noqa: BLE001 - un server spento non e' un limite
            finestra = None
        return limiti_mod.da_impostazioni(self.settings, finestra)

    def gen_params(self) -> GenParams:
        s = self.settings
        params = GenParams(
            model=s["model_name"],
            temperature=float(s["temperature"]),
            top_p=float(s["top_p"]),
            max_tokens=int(s["max_tokens"]),
            num_ctx=int(s["num_ctx"]),
            num_gpu=int(s["num_gpu"]),
            keep_alive=str(s["keep_alive"]),
            top_k=int(s["top_k"]),
            presence_penalty=float(s["presence_penalty"]),
            repetition_penalty=float(s["repetition_penalty"]),
            # Il livello ('high', 'max', ...) sopravvive fino alla richiesta:
            # thinking_enabled() lo schiaccia a booleano solo per scegliere il
            # system prompt, dove un livello non cambierebbe nulla.
            think=self.think_setting(),
        )
        # Il server vince sull'impostazione. Su llama-server la finestra la
        # fissa -c al lancio: chiederne una piu' grande non la allarga, fa solo
        # credere all'harness uno spazio che non c'e' -- e i budget di
        # troncamento (budgets_for) si tarerebbero su un numero falso, mentre
        # il server taglia o fa context shift senza dire niente.
        limite = getattr(self.backend(), "clamp_num_ctx", None)
        if callable(limite):
            params.num_ctx = int(limite(params.num_ctx))
        return params

    def backend(self):
        """Backend riusato finche' non cambiano i parametri di connessione.

        Ricostruirlo ad ogni richiesta HTTP azzerava le sue cache interne
        (versione del server, capability del modello) e, con ``transport:
        auto``, rifaceva pure il rilevamento del transport. Aprire una chat
        costava cosi' due round-trip verso Ollama.
        """
        s = self.settings
        key = (
            s["transport"],
            s["api_base"],
            s["api_key"],
            float(s["timeout_seconds"]),
            s["stream_tools"],
        )
        with self._lock:
            if key != self._backend_key or self._backend is None:
                self._backend = build_backend(
                    transport=s["transport"],
                    base_url=s["api_base"],
                    api_key=s["api_key"],
                    timeout_s=float(s["timeout_seconds"]),
                    stream_tools=s["stream_tools"],
                )
                self._backend_key = key
            if hasattr(self._backend, "slot_servizio"):
                # Fuori dalla chiave: cambiarlo non deve ricostruire il
                # backend (e buttarne le cache), basta riassegnarlo.
                self._backend.slot_servizio = int(s.get("slot_servizio", -1))
            return self._backend


    def _backend_se_gia_pronto(self):
        """Il backend, ma solo se esiste gia'. Non lo costruisce.

        Costruirlo con ``transport: auto`` -- il valore di serie -- costa due
        sonde di rete da quattro secondi, e le due capability (pensiero,
        visione) venivano interrogate anche da ``/api/bootstrap``, cioe' dalla
        richiesta che serve a **disegnare la pagina**. Erano fino a otto
        secondi di pagina bianca dentro la funzione il cui docstring promette
        "niente di remoto".

        Una capability non vale il prezzo di costruire il backend: chi la
        chiede prima che il backend esista riceve la risposta prudente, e la
        sonda vera la fa ``/api/backend`` a pagina gia' viva -- dopo di che
        l'istanza c'e' e la capability si rileva normalmente.
        """
        with self._lock:
            return self._backend

    def forget_backend(self) -> None:
        """Da chiamare quando l'utente tocca connessione o modello."""
        with self._lock:
            self._backend = None
            self._backend_key = None
            self._think = None
            self._vision = None
        forget_model_info()
        # Anche il verdetto della schermata di prontezza: meta' di quei
        # controlli e' proprio "il server dei modelli risponde, e il modello
        # scelto c'e'". Tenerlo dopo un cambio di endpoint vorrebbe dire
        # rispondere sul server di prima.
        # Import pigro: la fotografia della prontezza e' una cache di modulo
        # di ``server.main`` (la legge e la scrive la rotta /api/readiness).
        from server.main import dimentica_prontezza

        dimentica_prontezza()

    def skills(self) -> list[skills_mod.Skill]:
        """Skill disponibili adesso, rilette dal disco ad ogni turno.

        Rilette e non messe in cache di proposito: sono file scritti a mano,
        e la modalita' d'uso normale e' correggerne una e riprovare subito.
        Una cache costringerebbe a riavviare l'app per vedere l'effetto, che
        e' il modo migliore di far smettere di usarle.
        """
        return skills_mod.carica(
            [
                (Path(SKILLS_DIR), "harness"),
                (Path(self.settings["workspace_dir"]) / SKILLS_SUBDIR_WORKSPACE, "progetto"),
            ]
        )

    def skills_block(self, richiesta: str) -> str:
        tutte = self.skills()
        return skills_mod.render_blocco(skills_mod.scegli(tutte, richiesta))

    def system_prompt(
        self,
        web_search: bool = False,
        *,
        pensiero: bool | None = None,
    ) -> str:
        """Prompt di sistema effettivo per il modello in uso.

        Finche' il testo e' uno dei nostri, lo sceglie l'harness in base alle
        capability: snello per i modelli che ragionano, esteso per quelli che
        hanno bisogno delle stampelle. Appena l'utente lo riscrive, la scelta
        automatica si fa da parte -- il suo testo vince sempre.

        ``pensiero`` e' l'override della goccia del composer: True/False
        forza la descrizione del canale di pensiero per questo turno, None
        lascia la decisione a ``thinking_enabled()`` (impostazioni).
        """
        thinking = self.thinking_enabled() if pensiero is None else pensiero
        base = self.settings["system_prompt"]
        if is_stock_prompt(base):
            if progetto_mod.is_modalita_wiki(self.settings["workspace_dir"]):
                # Il progetto e' una wiki LLM: qui l'agente non e' un
                # ingegnere generico, e' il manutentore della wiki. Il testo
                # personalizzato dell'utente, se c'e', vince sempre.
                base = progetto_mod.WIKI_SYSTEM_PROMPT
            else:
                base = pick_system_prompt(thinking=thinking)
        prompt = append_web_search_clause(
            build_system_prompt(base, native_think=thinking),
            enabled=web_search,
        )
        if progetto_mod.is_modalita_wiki(self.settings["workspace_dir"]):
            # Solo la **struttura**: percorsi e nomi di cartella, che due
            # ingest di fila producono identici. Lo stato della wiki -- indice
            # e coda del log -- va in coda con ruolo 'user', come il piano e
            # le note, e per la stessa ragione: qui invalidava il prefisso a
            # ogni ingest, cioe' proprio nell'operazione per cui la modalita'
            # wiki esiste. Vedi ``core/progetto.blocco_stato``.
            prompt += progetto_mod.blocco_struttura(self.settings["workspace_dir"])
        # Le istruzioni del progetto valgono anche fuori dalla modalita' wiki:
        # e' il senso di averle separate dalla descrizione. Vanno dopo il
        # blocco del manutentore perche' sono dell'utente, e l'ultima parola su
        # come si lavora in una cartella e' di chi ci lavora.
        if progetto_mod.is_registrato(self.settings["workspace_dir"]):
            prompt += progetto_mod.blocco_istruzioni(
                progetto_mod.leggi_config(self.settings["workspace_dir"])
            )
        return prompt + memory_mod.format_for_prompt(self.memories)

    def env_header(self, *, fresh: bool = False, albero: str | None = None) -> str | None:
        """Albero del workspace da mettere in testa al contesto.

        ``fresh=True`` (inizio di un turno) rilegge il disco: e' il momento in
        cui l'agente deve vedere davvero cosa c'e'. ``fresh=False`` (la UI, che
        lo usa solo per stimare quanto contesto e' occupato) riusa l'ultimo
        albero: sfogliare le chat non deve costare una scansione di cartelle
        per click.
        """
        if not self.settings["auto_env_header"]:
            return None
        workspace = self.settings["workspace_dir"]
        if albero is not None:
            # L'albero lo fissa il turno (``albero_del_turno``): niente cache,
            # che e' dell'albero fresco e serve alla stima della UI.
            return build_env_header(
                workspace,
                tool_names=[t["function"]["name"] for t in TOOLS_SCHEMA],
                sandbox=str(self.settings["sandbox"]),
                preview_ports=self.preview_ports(),
                albero=albero,
            )
        key = (workspace, str(self.settings["sandbox"]), self.preview_ports())
        if not fresh and self._env_header_for == key:
            return self._env_header
        header = build_env_header(
            workspace,
            tool_names=[t["function"]["name"] for t in TOOLS_SCHEMA],
            sandbox=str(self.settings["sandbox"]),
            preview_ports=self.preview_ports(),
        )
        self._env_header = header
        self._env_header_for = key
        return header

    def think_setting(self) -> bool | str:
        """Valore di ``think`` da mandare al modello: un livello, o False.

        Con ``auto`` si ritorna il **livello** ``THINK_AUTO_LEVEL`` invece di
        ``True``, e non e' un dettaglio di forma: ``agent.think_for_step``
        abbassa il pensiero di uno scalino col punto di piano aperto e di due
        dal terzo passo, ma sa farlo solo su una scala -- davanti a un booleano
        restituisce il valore intatto. Con ``auto`` (che e' il default) tutta
        quella modulazione era quindi **inerte**, e non si vedeva da nessuna
        parte: misurato il 23/08/2026 sulle quattro sessioni qwen3.8, il
        pensiero non si accorciava mai col passo (mediana 3.327 caratteri al
        passo 1, 3.452 al passo 8+).

        Il costo: i livelli li accettano solo le versioni recenti di Ollama.
        Non e' un rischio nuovo -- la tendina delle impostazioni offre gia'
        ``low|medium|high|max`` e li manda sul filo allo stesso modo -- e il
        backend impara dal rifiuto e ripiega sul booleano (vedi
        ``OllamaBackend._livello_rifiutato``).
        """
        setting = self.settings["native_think"]
        if isinstance(setting, str) and setting.strip().lower() == "auto":
            return THINK_AUTO_LEVEL if self.thinking_enabled() else False
        return resolve_think(setting, None)

    def vision_enabled(self) -> bool:
        """Il modello in uso legge le immagini? Rilevato, non configurato."""
        key = (self.settings.get("api_base"), self.settings.get("model_name"))
        if self._vision is not None and self._vision[0] == key:
            return self._vision[1]
        backend = self._backend_se_gia_pronto()
        if backend is None:
            return False
        detected = (
            backend.supports_vision(self.settings["model_name"])
            if hasattr(backend, "supports_vision")
            else None
        )
        # llama-server e Basalt lo decidono all'avvio, non per modello: la
        # risposta non si ricorda qui, ``props`` ha gia' la sua scadenza.
        if detected is not None and not hasattr(backend, "props"):
            self._vision = (key, bool(detected))
        return bool(detected)

    def turn_images(self, session_id: str) -> tuple[list[str], list[str]]:
        """Immagini da mandare al modello per questo turno, e quelle escluse."""
        if not self.vision_enabled():
            return [], []
        return load_images_b64(
            self.settings["workspace_dir"], self.attachments(session_id)
        )

    def tools_schema(self, web_search: bool = False) -> list[dict[str, Any]]:
        """Schemi completi o snelli, con la stessa regola del system prompt.

        Gli schemi dei tool sono il blocco fisso piu' grande della richiesta,
        piu' del prompt di sistema in entrambi i percorsi, e si pagano ad ogni
        passo agentico. Le descrizioni lunghe servono a un modello che fatica a
        collegare la richiesta al tool; a uno che ragiona sono peso morto.
        Quanto pesino di preciso lo dice ``prompts.costi_del_prefisso()``: i
        numeri che stavano scritti qui erano sbagliati di 2,4x e 4,9x, perche'
        erano veri il giorno in cui qualcuno li aveva misurati.
        """
        snello = self.thinking_enabled()
        base = TOOLS_SCHEMA_LEAN if snello else TOOLS_SCHEMA
        if not self.progetti_con_wiki():
            # Stessa regola della ricerca online, applicata alle wiki: senza
            # nessun progetto con la wiki, ``wiki_search`` e' un tool che puo'
            # solo fallire. Descriverlo ad ogni passo costa token per far
            # sapere al modello che esiste una porta chiusa a chiave. Prima
            # bastava un vault registrato qualsiasi -- anche uno di codice, dove
            # il cercatore partiva da un indice che non c'e'.
            base = [
                t for t in base if t["function"]["name"] != WIKI_SEARCH_TOOL
            ]
        if sculta_mod.comando(self.settings):
            # Sculta segue la stessa regola: lo schema c'e' solo se la CLI si
            # trova sulla macchina. Senza, il tool potrebbe solo fallire.
            base = base + (SCULTA_TOOLS_LEAN if snello else SCULTA_TOOLS)
        # ``script``, ``processo`` e ``simboli``. Per provare senza, gli script
        # di misura filtrano lo schema che esce da qui.
        base = base + (SCRIPT_TOOLS_LEAN if snello else SCRIPT_TOOLS)
        base = base + (RICCHI_TOOLS_LEAN if snello else RICCHI_TOOLS)
        if str(self.settings.get("profilo_agente")) == "capace":
            # Il lavoratore: solo nel profilo capace, dove il modello regge
            # un compito delegato senza le reti del guidato.
            base = base + (LAVORATORE_TOOLS_LEAN if snello else LAVORATORE_TOOLS)
        if self.vision_enabled():
            # Senza la vista ``schermata`` potrebbe solo fallire: non si mostra.
            base = con_immagini(base)
        if not web_search:
            # Goccia "Ricerca online" spenta -> web_search non esiste per il
            # modello: nessuno schema, nessun token pagato per un tool che non
            # potrebbe usare.
            return base
        return base + (WEB_SEARCH_TOOLS_LEAN if snello else WEB_SEARCH_TOOLS)

    def progetti_con_wiki(self) -> list[dict[str, Any]]:
        """Le voci del registro dei progetti che hanno la wiki accesa.

        Si rilegge il ``.progetto.json`` di ognuno: sono pochi file piccoli, e
        un flag in cache resterebbe acceso dopo che l'utente ha spento la wiki.
        """
        return [
            v for v in (self.settings.get("progetti") or [])
            if str(v.get("path") or "").strip() and os.path.isdir(str(v["path"]))
            and progetto_mod.is_modalita_wiki(str(v["path"]))
        ]

    def tool_schema_tokens(self) -> int:
        return (
            TOOL_SCHEMA_TOKENS_LEAN if self.thinking_enabled() else TOOL_SCHEMA_TOKENS_FULL
        )

    def albero_del_turno(self, session_id: str, messages: list[dict[str, Any]]) -> str:
        """L'albero da mettere nell'environment, e la nota delle differenze.

        L'albero resta quello letto all'inizio della conversazione, finche' le
        differenze stanno in una nota (``aggiornamento_albero``); la nota si
        accoda in cronologia come messaggio nascosto, una volta per turno e
        solo se e' cambiata dall'ultima. Cosi' l'environment -- che il filo
        fonde nel primo messaggio di sistema -- resta byte-identico fra un
        turno e l'altro e il server non ricalcola la conversazione da capo a
        ogni messaggio dell'utente.

        La base vive in memoria, come ``web_search``: dopo un riavvio si
        riparte dall'albero fresco, cioe' un ricalcolo in piu', non un errore.
        """
        workspace = str(self.settings["workspace_dir"])
        adesso = workspace_snapshot(workspace)
        sessione = self.session(session_id)
        base = sessione.get("albero_base")
        nota = ""
        if isinstance(base, tuple) and len(base) == 2 and base[0] == workspace:
            nota, rifai = aggiornamento_albero(base[1], adesso)
            if rifai:
                base = None
        else:
            base = None
        if base is None:
            base = (workspace, adesso)
            sessione["albero_base"] = base
            nota = ""
        if nota:
            ultima = ""
            for msg in reversed(messages):
                if msg.get("role") == "summary":
                    break
                if msg.get("kind") == TAG_AGGIORNAMENTO:
                    ultima = str(msg.get("content") or "")
                    break
            if nota != ultima:
                messages.append({
                    "role": "user", "hidden": True, "kind": TAG_AGGIORNAMENTO,
                    "content": nota, "ts": time.time(),
                })
        return base[1]

    def context_header(
        self, session_id: str, *, fresh: bool = False, albero: str | None = None
    ) -> str | None:
        """Header ambientale + elenco degli allegati della conversazione."""
        base = self.env_header(fresh=fresh, albero=albero)
        block = build_attachments_block(self.attachments(session_id))
        if not block:
            return base
        return f"{base}\n\n{block}" if base else block

    def tool_ctx(self, session_id: str, web_search: bool = False) -> ToolContext:
        def persist(memories: list[dict[str, str]]) -> bool:
            self.memories = memories
            return memory_mod.save_memories(memories)

        def persist_plan(plan: plan_mod.Plan) -> None:
            self.store_plan(session_id, plan)

        def persist_notes(notes: notes_mod.Notes) -> None:
            self.store_notes(session_id, notes)

        # Il progetto in cui si sta lavorando, se il workspace ne e' uno. Vuoto
        # altrove: e' cio' che rende possibili la memoria del progetto e
        # ``manage_notes ambito='progetto'`` qui, e un errore pulito altrove.
        workspace = str(self.settings["workspace_dir"])
        progetto_corrente = workspace if progetto_mod.is_registrato(workspace) else ""
        config_progetto = (
            progetto_mod.leggi_config(progetto_corrente) if progetto_corrente else None
        )
        try:
            titolo_chat = session_mod.derive_title(self.messages(session_id))
            titolo_chat = self.session(session_id).get("titolo_utente") or titolo_chat
        except HTTPException:
            titolo_chat = ""

        return ToolContext(
            workspace=self.settings["workspace_dir"],
            timeout_s=int(self.settings["timeout_seconds"]),
            # La goccia era accesa quando il turno e' partito: senza questo
            # campo la guardia del tool rifiutava ogni chiamata anche col
            # flag vero (bug della sessione 20260822_211656_cdda).
            web_search_enabled=bool(web_search),
            vede_immagini=self.vision_enabled(),
            sculta_cmd=sculta_mod.comando(self.settings),
            memories=self.memories,
            touched_files=self.touched(session_id),
            known_files=self.known(session_id),
            plan=self.plan(session_id),
            notes=self.notes(session_id),
            preview=self.preview(session_id),
            preview_ports=self.preview_ports(),
            preview_autostart_backend=bool(
                self.settings.get("preview_autostart_backend")
            ),
            on_memories_changed=persist,
            on_plan_changed=persist_plan,
            on_notes_changed=persist_notes,
            allow_dangerous_commands=bool(self.settings["consenti_comandi_distruttivi"]),
            registri_progetti=self.progetti_con_wiki(),
            # La memoria del progetto si carica una volta per turno e vive nel
            # contesto: cambia quando la cambia il modello (e il tool riscrive
            # file e lista insieme) o l'harness a fine turno.
            progetto_dir=progetto_corrente,
            progetto_nome=config_progetto.nome if config_progetto else "",
            progetto_memoria=config_progetto.memoria if config_progetto else (),
            chat_id=session_id,
            chat_titolo=titolo_chat,
            sandbox=str(self.settings["sandbox"]),
            docker_image=str(self.settings["docker_image"]),
            sandbox_network=bool(self.settings["sandbox_network"]),
            deposito_max_mb=int(self.settings["deposito_max_mb"]),
            # Il primo manage_plan del turno pretende il compito riscritto dal
            # modello: obiettivo, quando e' fatto, cosa e' ambiguo. Il
            # 07/12/2026 Qwen4 ha letto "fai un stl con sculta" come "scrivi un
            # generatore STL in Python" e l'utente ha dovuto chiederlo di nuovo.
            riformula_compito=True,
            # Dopo ogni scrittura di un .py, ruff sulle sole regole dei difetti
            # certi (sintassi, nomi non definiti). Tace se ruff non c'e'.
            diagnostica=True,
            # Oltre qualche secondo ``run_command`` lascia il comando in
            # background e il modello prosegue; l'esito arriva come notifica.
            soglia_background_s=attesa_mod.SOGLIA_S,
        )
