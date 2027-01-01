"""Il tool ``preview``: file, server, terminale e GUI nel pannello di destra.

Seicento righe con le loro euristiche (radice del progetto, backend FastAPI o
Flask, porte occupate): stavano in mezzo agli altri tool senza condividerne
niente se non le fondamenta di ``base.py``.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import sandbox as sandbox_mod
from ..jsonsafe import JsonBoundaryError, loads_object
from ..textutils import smart_truncate
from .base import WorkspaceError, _err, _ok, resolve_path
from .immagini import tool_schermata

if TYPE_CHECKING:
    from ..tools import ToolContext


# Estensioni che hanno una resa visiva. Il resto si mostra come testo, che va
# benissimo per il codice ma non e' il motivo per cui esiste il pannello.
PREVIEW_RENDERABLE = {
    ".md", ".markdown", ".html", ".htm", ".svg", ".pdf",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif",
}
PREVIEW_TEXTUAL = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".css", ".json", ".toml", ".yaml",
    ".yml", ".txt", ".csv", ".sh", ".sql", ".ini", ".cfg", ".rs", ".go",
    ".java", ".c", ".h", ".cpp", ".rb", ".php", ".xml", ".env",
}

# Comandi che non finiscono mai: se compaiono in run_command, il timeout li
# uccide e il modello legge "FALLITO" su un processo che stava funzionando.
_SERVER_PATTERNS = (
    "http.server", "uvicorn", "gunicorn", "flask run", "fastapi dev",
    "npm run dev", "npm start", "yarn dev", "pnpm dev", "vite", "next dev",
    "streamlit run", "gradio", "manage.py runserver", "rails s",
)


# ``serve`` sta a parte: come sottostringa combacia con "observe", "preserve",
# "conserve" -- e un comando che contiene una di quelle parole veniva scambiato
# per un server e rifiutato da ``run_command``, che e' un no a un comando
# legittimo e senza spiegazione. Qui vuole i confini di parola.
_SERVER_PAROLE = re.compile(r"\b(serve|serving)\b", re.I)


def looks_like_server(command: str) -> bool:
    lowered = (command or "").lower()
    if any(p in lowered for p in _SERVER_PATTERNS):
        return True
    return bool(_SERVER_PAROLE.search(lowered))


def preview_kind(path: str) -> str:
    """'render' | 'text' | 'none' per un percorso."""
    suffix = Path(path).suffix.lower()
    if suffix in PREVIEW_RENDERABLE:
        return "render"
    if suffix in PREVIEW_TEXTUAL:
        return "text"
    return "none"


def _stato_porta(ctx: ToolContext, port: int) -> str:
    """Stato della porta **dentro** la sandbox. Vedi ``sandbox.port_state``.

    Non si guarda piu' da 127.0.0.1 sull'host, e il motivo merita di restare
    scritto: con una porta pubblicata, Docker ci tiene un proprio proxy in
    ascolto sull'host per tutta la vita del container. Da fuori ogni porta
    dell'intervallo risulta occupata anche quando dentro non c'e' niente --
    ed e' esattamente cio' che ha fatto rimbalzare l'agente fra 8200, 8201 e
    8202 sentendosele dire tutte occupate.
    """
    return sandbox_mod.port_state(
        ctx.workspace, port, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
    )


def _attendi_stato(
    ctx: ToolContext, port: int, atteso: tuple[str, ...], seconds: float
) -> str:
    """Aspetta che la porta entri in uno degli stati attesi; ritorna l'ultimo.

    Le transizioni non sono istantanee in nessuna delle due direzioni: un
    server ci mette qualche decimo di secondo a legarsi, e un processo ucciso
    altrettanto a liberare il socket.
    """
    scadenza = time.monotonic() + seconds
    stato = _stato_porta(ctx, port)
    while stato not in atteso and time.monotonic() < scadenza:
        time.sleep(0.3)
        stato = _stato_porta(ctx, port)
    return stato


# ---------------------------------------------------------------------------
# La radice: quale cartella si serve, non quale file
# ---------------------------------------------------------------------------
#
# Un file HTML da solo non e' una pagina: senza il suo foglio di stile, i suoi
# script e le sue immagini si vede un'altra cosa. Percio' l'anteprima di una
# pagina serve una **cartella**, e la scelta di quale cartella decide due cose
# insieme: cosa funziona (i percorsi assoluti come `/css/app.css` si risolvono
# li') e cosa il browser puo' leggere (niente sopra quella cartella).
#
# I marcatori "forti" segnano il confine di un progetto; `index.html` e' un
# indizio debole, buono solo quando non c'e' nient'altro.
_ROOT_MARKERS = ("package.json", "pyproject.toml", ".git", "requirements.txt")


def _rel_dir(base: Path, cartella: Path) -> str:
    rel = cartella.relative_to(base).as_posix()
    return "" if rel == "." else rel


def preview_root(workspace: str | Path, path: str) -> str:
    """La cartella da servire per mostrare ``path``, relativa al workspace.

    Stringa vuota = la radice del workspace. La regola, dal file verso l'alto:

    1. il **primo** confine di progetto che si incontra salendo vince. Nearest,
       non highest: in un monorepo con ``.git`` in cima e ``package.json`` nel
       sito, la radice giusta e' il sito;
    2. se non ce n'e' nessuno, la **piu' alta** cartella della catena che
       contiene un ``index.html`` -- cosi' ``sito/pagine/chi-siamo.html`` viene
       servito da ``sito/`` e il suo ``../css/`` esiste davvero;
    3. altrimenti la cartella del file, che e' sempre meglio del workspace
       intero: quello che non serve, non si espone.

    Non si esce mai dal workspace, perche' la catena si ferma li'.
    """
    base = Path(workspace).resolve()
    try:
        target = resolve_path(base, path)
    except WorkspaceError:
        return ""

    corrente = target if target.is_dir() else target.parent
    catena: list[Path] = []
    while True:
        catena.append(corrente)
        if corrente == base or not corrente.is_relative_to(base):
            break
        corrente = corrente.parent

    for cartella in catena:
        if any((cartella / marcatore).exists() for marcatore in _ROOT_MARKERS):
            return _rel_dir(base, cartella)
    for cartella in reversed(catena):
        if (cartella / "index.html").is_file():
            return _rel_dir(base, cartella)
    return _rel_dir(base, catena[0])


# ---------------------------------------------------------------------------
# Il backend: riconoscerlo, non chiederlo
# ---------------------------------------------------------------------------
#
# "Un HTML senza il backend avviato non funziona come dovrebbe" e' il secondo
# modo in cui l'anteprima mentiva: la pagina si vedeva, ma ogni fetch verso
# l'API del progetto tornava un errore, e la pagina sembrava rotta.
#
# L'informazione per capirlo ce l'abbiamo gia' sul disco -- e' il principio di
# questo harness: quello che si puo' sapere gratis non si chiede al modello.

_BACKEND_FILES = ("app.py", "main.py", "server.py", "api.py", "asgi.py", "wsgi.py")
_RE_FASTAPI = re.compile(r"^\s*(\w+)\s*=\s*FastAPI\s*\(", re.M)
_RE_FLASK = re.compile(r"^\s*(\w+)\s*=\s*Flask\s*\(", re.M)


def _leggi_un_po(path: Path, limite: int = 40_000) -> str:
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            return stream.read(limite)
    except OSError:
        return ""


def preview_backend(root: str | Path, port: int) -> dict[str, str] | None:
    """Il comando che fa vivere questo progetto, se se ne riconosce uno.

    Volutamente conservativo: un riconoscimento sbagliato costa un avvio
    fallito e un ripiego sullo statico (rumore), mentre un riconoscimento
    mancato costa solo quello che si aveva prima. Nel dubbio, None.
    """
    root = Path(root)
    porta = int(port)

    manage = root / "manage.py"
    if manage.is_file() and "django" in _leggi_un_po(manage).lower():
        return {
            "command": f"python manage.py runserver 0.0.0.0:{porta}",
            "kind": "django",
            "why": "manage.py di Django",
        }

    for nome in _BACKEND_FILES:
        sorgente = root / nome
        if not sorgente.is_file():
            continue
        testo = _leggi_un_po(sorgente)
        trovato = _RE_FASTAPI.search(testo)
        if trovato:
            return {
                "command": (
                    f"uvicorn {sorgente.stem}:{trovato.group(1)} "
                    f"--host 0.0.0.0 --port {porta}"
                ),
                "kind": "fastapi",
                "why": f"{nome} dichiara un'app FastAPI",
            }
        trovato = _RE_FLASK.search(testo)
        if trovato:
            return {
                # La CLI di Flask e non `python app.py`: qui la porta la
                # decidiamo noi, mentre un `app.run()` scritto nel file la
                # fissa a 5000 e si lega a 127.0.0.1 -- che dentro un
                # container vuol dire invisibile.
                "command": (
                    f"python -m flask --app {sorgente.stem}:{trovato.group(1)} "
                    f"run --host 0.0.0.0 --port {porta}"
                ),
                "kind": "flask",
                "why": f"{nome} dichiara un'app Flask",
            }

    pacchetto = root / "package.json"
    if pacchetto.is_file():
        try:
            dati = loads_object(_leggi_un_po(pacchetto) or "{}")
        except JsonBoundaryError:
            dati = {}
        scripts = dati.get("scripts")
        scripts = scripts if isinstance(scripts, dict) else {}
        deps = {**(dati.get("dependencies") if isinstance(dati.get("dependencies"), dict) else {}),
                **(dati.get("devDependencies") if isinstance(dati.get("devDependencies"), dict) else {})}
        if "vite" in deps and "dev" in scripts:
            return {
                "command": f"npm run dev -- --host 0.0.0.0 --port {porta}",
                "kind": "vite",
                "why": "package.json con Vite",
            }
        for script in ("dev", "start"):
            if script in scripts:
                return {
                    # PORT e HOST sono la convenzione che rispettano express,
                    # next e quasi tutto il resto. Se questo progetto non la
                    # rispetta, la porta resta chiusa e si ripiega sullo
                    # statico: il modo giusto in cui sbagliare.
                    "command": f"PORT={porta} HOST=0.0.0.0 npm run {script}",
                    "kind": "node",
                    "why": f"package.json con lo script '{script}'",
                }
    return None


def _libera_la_porta(ctx: ToolContext, porta: int) -> bool:
    """Prova a liberare ``porta`` dentro il container. True se ci riesce.

    Partire su una porta occupata significa vedere il server morire con
    "address already in use" e un traceback che non dice quasi niente. Il
    tentativo e' mirato -- prima l'anteprima precedente, poi un eventuale
    orfano rimasto -- e sta dentro l'intervallo pubblicato, che esiste solo
    per questo.
    """
    if _stato_porta(ctx, porta) == sandbox_mod.PORT_FREE:
        return True
    sandbox_mod.stop_background(
        ctx.workspace, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
    )
    if _stato_porta(ctx, porta) != sandbox_mod.PORT_FREE:
        sandbox_mod.kill_port_listener(
            ctx.workspace, porta, image=ctx.docker_image,
            network=ctx.sandbox_network, ports=ctx.preview_ports,
        )
    return _attendi_stato(
        ctx, porta, (sandbox_mod.PORT_FREE,), 3.0
    ) == sandbox_mod.PORT_FREE


def _avvia_sulla_porta(
    ctx: ToolContext, comando: str, porta: int, wait_s: int
) -> tuple[str, str]:
    """Avvia ``comando`` e aspetta la porta. Ritorna ``(stato, log)``.

    Lo stato e' uno di ``sandbox.PORT_*``, oppure ``"morto"`` se l'avvio stesso
    e' fallito. Chi chiama decide cosa farne: il tool ``serve`` lo racconta
    come errore, l'avvio automatico del backend ci ripiega sullo statico.
    """
    try:
        sandbox_mod.start_background(
            comando, ctx.workspace, image=ctx.docker_image,
            network=ctx.sandbox_network, ports=ctx.preview_ports,
        )
    except sandbox_mod.SandboxError as exc:
        # Un avvio fallito a meta' puo' aver comunque lasciato un processo in
        # piedi: si ripulisce prima di raccontarlo, o il tentativo successivo
        # trovera' la porta occupata senza capire da chi.
        sandbox_mod.stop_background(
            ctx.workspace, image=ctx.docker_image,
            network=ctx.sandbox_network, ports=ctx.preview_ports,
        )
        sandbox_mod.kill_port_listener(
            ctx.workspace, porta, image=ctx.docker_image,
            network=ctx.sandbox_network, ports=ctx.preview_ports,
        )
        return "morto", f"Avvio fallito: {exc}"

    stato = _attendi_stato(
        ctx, porta,
        (sandbox_mod.PORT_OPEN, sandbox_mod.PORT_LOCAL_ONLY),
        max(1, min(int(wait_s or 12), 60)),
    )
    log = sandbox_mod.background_log(
        ctx.workspace, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
    )
    return stato, log


def _diagnosi_porta(ctx: ToolContext, porta: int, stato: str) -> str:
    """Perche' non risponde. Non e' piu' un'ipotesi: ``/proc/net/tcp`` dice su
    quale indirizzo il processo si e' legato, quindi i due casi si distinguono
    invece di doverli indovinare dal fatto che sia vivo."""
    if stato == sandbox_mod.PORT_LOCAL_ONLY:
        return (
            f"Il processo e' in ascolto sulla porta {porta}, ma solo su "
            "127.0.0.1: dentro un container quello e' un indirizzo privato "
            "e dal browser non lo raggiunge nessuno. Rilancialo legandolo "
            f"a 0.0.0.0 (`--host 0.0.0.0`, `--bind 0.0.0.0`, o "
            f"`-b 0.0.0.0:{porta}`)."
        )
    if sandbox_mod.background_alive(
        ctx.workspace, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
    ):
        return (
            f"Il processo e' vivo ma non si e' legato alla porta {porta}: "
            "controlla che il comando usi davvero quella porta, e leggi il "
            "log qui sotto."
        )
    return (
        "Il processo e' gia' morto: leggi il log qui sotto, di solito "
        "e' un import mancante o un errore di sintassi."
    )


def _anteprima_statica(ctx: ToolContext, rel: str) -> dict[str, Any]:
    """Il payload di un file mostrato dal server statico dell'anteprima."""
    return {
        "kind": preview_kind(rel),
        "path": rel,
        # La cartella servita su `/`: la calcola l'harness, una volta sola,
        # e il client la usa per sapere quali salvataggi lo riguardano.
        "root": preview_root(ctx.workspace, rel),
        "title": Path(rel).name,
    }


def _prova_il_backend(
    ctx: ToolContext, rel: str, wait_s: int
) -> tuple[dict[str, Any] | None, str]:
    """Se il progetto di ``rel`` ha un backend, prova ad avviarlo.

    Ritorna ``(payload, nota)``: il payload c'e' solo se il backend risponde
    davvero. In tutti gli altri casi si ripiega sullo statico -- una pagina
    senza dati e' meno peggio di un pannello vuoto -- e la nota racconta al
    modello cos'e' successo, che e' l'unico modo perche' possa rimediare.
    """
    if not ctx.preview_autostart_backend:
        return None, ""
    if ctx.sandbox != "docker" or not ctx.preview_ports:
        return None, ""
    lo, _hi = ctx.preview_ports
    try:
        radice = resolve_path(ctx.workspace, preview_root(ctx.workspace, rel))
    except WorkspaceError:
        return None, ""
    spia = preview_backend(radice, lo)
    if not spia:
        return None, ""

    if not _libera_la_porta(ctx, lo):
        return None, (
            f"Questo progetto ha un backend ({spia['why']}), ma la porta {lo} "
            "e' occupata da qualcosa che non riesco a fermare: la pagina e' "
            "mostrata come file statico."
        )

    stato, log = _avvia_sulla_porta(ctx, spia["command"], lo, wait_s)
    if stato == sandbox_mod.PORT_OPEN:
        return (
            {
                "kind": "app",
                "port": lo,
                # Un backend decide da se' i propri indirizzi: il percorso del
                # file sul disco non e' l'URL della pagina (in Flask sta in
                # templates/, in Vite viene generata). Quindi si apre la
                # radice e si lascia decidere a lui.
                "url_path": "/",
                "title": f"{Path(rel).name} — {spia['kind']} su :{lo}",
                "command": spia["command"],
                "mode": "serve",
                "auto_backend": True,
            },
            f"Avviato da solo il backend di questo progetto ({spia['why']}): "
            f"`{spia['command']}`. E' gia' in esecuzione e gia' sullo schermo "
            "dell'utente: non riavviarlo. Per fermarlo, preview action='stop'.",
        )

    # Non ha risposto: si smonta quello che e' rimasto in piedi, senno' il
    # prossimo tentativo trova la porta occupata senza capire da chi.
    sandbox_mod.stop_background(
        ctx.workspace, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
    )
    coda = f"\n--- log ---\n{smart_truncate(log, 1200, label='log')}" if log.strip() else ""
    return None, (
        f"Questo progetto ha un backend ({spia['why']}) e ho provato ad "
        f"avviarlo con `{spia['command']}`, ma non risponde sulla porta {lo}: "
        "la pagina e' mostrata come file statico, quindi tutto cio' che "
        "chiede al server non funzionera'. Spesso mancano le dipendenze "
        "(installale con run_command), poi riprova con preview action='serve'."
        + coda
    )


def tool_preview(
    ctx: ToolContext,
    action: str,
    path: str = "",
    command: str = "",
    port: int = 0,
    url_path: str = "/",
    wait_s: int = 12,
    width: int = 0,
    height: int = 0,
) -> str:
    """Mostra qualcosa nel pannello di anteprima dell'utente.

    Due mestieri diversi sotto lo stesso tool, perche' per chi guarda sono la
    stessa cosa ("fammi vedere"): un file del workspace, oppure un processo che
    l'agente avvia e che resta in piedi.
    """
    action = (action or "").strip().lower()

    if action == "file":
        try:
            target = resolve_path(ctx.workspace, path)
        except WorkspaceError as exc:
            return _err(str(exc))
        if not target.is_file():
            return _err(f"'{path}' non esiste o non e' un file.")
        rel = target.resolve().relative_to(ctx.base).as_posix()
        kind = preview_kind(rel)
        if kind == "none":
            return _err(
                f"Non so mostrare un file '{Path(rel).suffix or 'senza estensione'}'.",
                hint=(
                    "L'anteprima rende documenti (.md, .html, .svg, .pdf, "
                    "immagini) e mostra come testo i file di codice."
                ),
            )

        # Una pagina si mostra viva: cartella servita su un'origine vera, e --
        # se il progetto ne dichiara uno -- il suo backend in esecuzione.
        # L'utente non deve chiedere due volte la stessa cosa, e il modello non
        # deve ricordarsi di una procedura in due passi.
        if Path(rel).suffix.lower() in {".html", ".htm"}:
            payload, nota = _prova_il_backend(ctx, rel, wait_s)
            if payload is not None:
                return _ok({"status": "ok", "preview": payload, "note": nota})
            risposta: dict[str, Any] = {
                "status": "ok",
                "preview": _anteprima_statica(ctx, rel),
            }
            if nota:
                risposta["note"] = nota
            return _ok(risposta)

        return _ok({"status": "ok", "preview": _anteprima_statica(ctx, rel)})

    if action == "schermata":
        return tool_schermata(ctx, path=path, port=port, url_path=url_path,
                              width=width, height=height, radice_di=preview_root)

    if action in {"serve", "stop", "logs", "terminal", "gui"}:
        if ctx.sandbox != "docker":
            return _err(
                "Le anteprime di applicazioni richiedono la sandbox Docker.",
                hint="Con l'esecuzione diretta sull'host non c'e' nessuna porta da pubblicare.",
            )
        if not ctx.preview_ports:
            return _err(
                "Le anteprime di applicazioni sono disattivate.",
                hint="L'utente puo' abilitarle in Impostazioni -> Sandbox.",
            )
        lo, hi = ctx.preview_ports

        # Terminale e schermo hanno bisogno di roba che nell'immagine di serie
        # non c'e'. Chiederlo qui, all'etichetta dell'immagine, distingue "non
        # funziona" da "questa immagine e' di prima": il secondo caso si
        # risolve con un pulsante, ma solo se qualcuno lo dice.
        if action in {"terminal", "gui"}:
            manca = "terminal" if action == "terminal" else "gui"
            if manca not in sandbox_mod.image_features(ctx.docker_image):
                return _err(
                    "L'immagine di questo workspace non ha lo schermo e il "
                    "terminale per il browser.",
                    hint=(
                        "E' stata costruita prima che esistessero. L'utente "
                        "puo' rifarla da Impostazioni -> Connessione -> "
                        "'Costruisci l'immagine'; se il Dockerfile.sandbox del "
                        "workspace e' vecchio, va prima cancellato cosi' viene "
                        "riscritto."
                    ),
                )

        if action == "stop":
            fermato = sandbox_mod.stop_background(
                ctx.workspace, image=ctx.docker_image,
                network=ctx.sandbox_network, ports=ctx.preview_ports,
            )
            return _ok({"status": "ok", "stopped": fermato, "preview": None})

        if action == "logs":
            return _ok(
                {
                    "status": "ok",
                    "log": smart_truncate(
                        sandbox_mod.background_log(
                            ctx.workspace, image=ctx.docker_image,
                            network=ctx.sandbox_network, ports=ctx.preview_ports,
                        ),
                        ctx.budgets.command_stdout_max_chars,
                        label="log dell'anteprima",
                    ),
                }
            )

        # --- serve / terminal / gui ---
        #
        # Le tre azioni si separano solo qui: cosa mandare in esecuzione e su
        # quale porta. Da qui in giu' -- liberare la porta, avviare, aspettare
        # che risponda, diagnosticare -- e' esattamente la stessa strada, ed e'
        # il motivo per cui aggiungere un terminale non ha voluto dire
        # aggiungere un secondo meccanismo.
        if action == "terminal":
            porta = int(port or lo)
            comando = sandbox_mod.terminal_command(porta)
            pagina, titolo = "/", f"terminale su :{porta}"
        elif action == "gui":
            if not command.strip():
                return _err(
                    "Serve 'command': il programma con la finestra da mostrare.",
                    hint="Per esempio command='python gioco.py'. Non serve che "
                         "sappia niente di X: ci pensa l'harness.",
                )
            porta = int(port or lo)
            comando = sandbox_mod.gui_command(command, porta)
            pagina, titolo = sandbox_mod.NOVNC_PAGE, f"schermo di {command}"
        else:
            if not command.strip():
                return _err("Serve 'command': il comando che avvia l'applicazione.")
            comando = command
            pagina, titolo = url_path or "/", ""
            porta = int(port or 0)
        if not (lo <= porta <= hi):
            return _err(
                f"La porta {porta or '(non indicata)'} non e' pubblicata dal container.",
                hint=(
                    f"Usa una porta fra {lo} e {hi}, e passala anche al comando. "
                    "Fuori da quell'intervallo il browser non puo' raggiungere "
                    "l'applicazione."
                ),
            )

        if not _libera_la_porta(ctx, porta):
            return _err(
                f"La porta {porta} e' occupata da un processo che non "
                "riesco a fermare.",
                hint=(
                    f"Usa un'altra porta fra {lo} e {hi}. Se sono tutte "
                    "occupate, l'utente puo' premere 'Ricrea il container' "
                    "in Impostazioni -> Sandbox: butta via il container con "
                    "tutto quello che ci gira dentro."
                ),
            )

        stato, log = _avvia_sulla_porta(ctx, comando, porta, wait_s)
        if stato == "morto":
            return _err(f"Avvio dell'anteprima fallito: {log}")
        if stato == sandbox_mod.PORT_OPEN:
            return _ok(
                {
                    "status": "ok",
                    "preview": {
                        "kind": "app",
                        "port": porta,
                        "url_path": pagina,
                        "title": titolo or f"applicazione su :{porta}",
                        "command": comando,
                        "mode": action,
                    },
                    "log": smart_truncate(log, 1200, label="log"),
                }
            )

        suggerimento = _diagnosi_porta(ctx, porta, stato)
        return _err(
            f"L'applicazione non risponde sulla porta {porta}.",
            hint=suggerimento + (f"\n--- log ---\n{smart_truncate(log, 1500, label='log')}" if log.strip() else ""),
        )

    return _err(
        f"Azione '{action}' non supportata.",
        hint="Valori ammessi: file, serve, terminal, gui, stop, logs"
        + (", schermata." if ctx.vede_immagini else "."),
    )
