"""Git ombra del workspace: un commit per ogni passo che ha toccato il mondo.

Perche' esiste
--------------
Fino a qui l'harness sapeva *cosa* aveva fatto (il diario degli intenti in
``core/ciclo/ripresa.py``, i file toccati, le verifiche) ma non *com'era* il
workspace prima. Tre conseguenze:

* **Nessun undo vero.** ``edit_file`` sbagliato, un ``run_command`` che
  riscrive mezza cartella, un refactor da buttare: l'unico modo di tornare
  indietro era chiederlo al modello, che non ricorda il contenuto di prima e
  lo reinventa.
* **La ripresa dopo un crash era cieca sui file.** Il diario dice che un
  effetto era partito; non dice cosa ha lasciato sul disco, ne' se l'utente ha
  toccato qualcosa fra un turno e l'altro.
* **Il progresso si misurava sulla forma delle chiamate**, non sul lavoro:
  "dieci passi, zero righe cambiate" non era un numero che qualcuno vedesse.

Cosa fa
-------
Un repository git **nascosto**, fuori dal workspace (``OMBRA_DIR``), con il
workspace come work-tree. Dopo ogni passo con effetti il server chiama
``istantanea``: se l'albero e' cambiato nasce un commit su
``refs/ombra/<sessione>``, altrimenti niente. ``ripristina`` riporta i file a
un commit qualunque della sessione, ed e' a sua volta annullabile perche'
prima fotografa lo stato da cui parte. ``differenza`` misura file e righe fra
due commit.

Scelte che sembrano dettagli e non lo sono
------------------------------------------
* **Fuori dal workspace.** Dentro, un ``rm -rf .`` del modello o un
  ``git clean -fdx`` dell'utente si porterebbero via proprio la copia che
  serve a rimediare; e il ``.git`` dell'utente non si tocca mai: l'ombra ha
  un suo ``GIT_DIR`` e non scrive ne' hook ne' config nel progetto.
* **Un indice per sessione, un ref per sessione.** Due conversazioni sullo
  stesso workspace condividono gli oggetti (stesso contenuto, stesso blob) ma
  non l'indice ne' la storia: annullare un passo in una chat non riscrive la
  storia dell'altra.
* **Solo plumbing** (``write-tree``, ``commit-tree``, ``update-ref``): nessun
  ``HEAD`` da tenere allineato, nessun ramo corrente, nessuna configurazione
  utente letta (``GIT_CONFIG_GLOBAL``/``NOSYSTEM``): un ``commit.gpgsign`` o
  un hook globale dell'utente non devono far fallire un passo dell'agente.
* **Le cartelle dell'harness restano fuori** (``.deposito/``, ``.analisi/``,
  ``.memoria/``): il deposito ha la sua vita, il banco di prova si svuota da
  solo, e un undo non deve riportare indietro i fatti sulle deleghe. Fuori anche le dipendenze rigenerabili e i file
  oltre ``MAX_FILE_MB``: l'ombra serve a ridare il lavoro, non a fare il
  backup di ``node_modules``.
* **Mai bloccante.** Ogni errore (git assente, workspace enorme, disco pieno)
  spegne l'ombra per quella chiamata e torna ``None``: il passo dell'agente e'
  il lavoro vero, la fotografia no.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_LOGGER = logging.getLogger(__name__)

# Dove vivono i repository ombra, accanto a ``chat_sessions/``.
OMBRA_DIR = Path("ombra")

# Un file piu' grande di cosi' non entra nell'ombra: e' quasi sempre un
# artefatto (un dump, un modello, un archivio) e farlo pesare a ogni passo
# costerebbe piu' di quanto valga poterlo ripristinare.
MAX_FILE_MB = 20

# Tetto di tempo per una singola chiamata a git. Il primo ``add`` di un
# workspace grosso e' quello lento; oltre, l'ombra rinuncia per quel passo.
TIMEOUT_S = 60.0

# Escluse sempre, oltre al .gitignore del progetto (che git rispetta da se').
ESCLUSE = (
    ".deposito/",
    # La memoria la scrive l'harness a turno finito: non e' un cambiamento da
    # segnalare al modello, e un ripristino non deve cancellare le regole.
    ".progetto.json",
    ".analisi/",
    ".memoria/",
    "node_modules/",
    ".venv/",
    "venv/",
    "__pycache__/",
    "*.pyc",
    ".pytest_cache/",
    ".mypy_cache/",
    ".ruff_cache/",
    ".tox/",
    ".next/",
    ".turbo/",
    ".gradle/",
    "target/",
    ".DS_Store",
    "Thumbs.db",
)

_AUTORE = {
    "GIT_AUTHOR_NAME": "harness",
    "GIT_AUTHOR_EMAIL": "ombra@harness.local",
    "GIT_COMMITTER_NAME": "harness",
    "GIT_COMMITTER_EMAIL": "ombra@harness.local",
}

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def git_disponibile() -> bool:
    return shutil.which("git") is not None


def _lock(chiave: str) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(chiave, threading.Lock())


def _ref_sicuro(sessione: str) -> str:
    pulito = re.sub(r"[^A-Za-z0-9_-]+", "-", str(sessione or "")).strip("-")
    return pulito or "senza-sessione"


@dataclass(slots=True)
class Istantanea:
    """Un commit dell'ombra, con quanto e' cambiato rispetto al precedente."""

    sha: str
    padre: str | None
    messaggio: str
    file: int = 0
    aggiunte: int = 0
    tolte: int = 0
    percorsi: list[str] = field(default_factory=list)

    def come_dict(self) -> dict[str, Any]:
        return {
            "sha": self.sha,
            "padre": self.padre,
            "messaggio": self.messaggio,
            "file": self.file,
            "aggiunte": self.aggiunte,
            "tolte": self.tolte,
            "percorsi": list(self.percorsi),
        }


class ErroreOmbra(RuntimeError):
    """Un'operazione richiesta esplicitamente (ripristino) non si puo' fare."""


class Ombra:
    """Il repository ombra di un workspace, visto da una conversazione."""

    def __init__(self, workspace: str | Path, sessione: str, *, radice: str | Path = OMBRA_DIR):
        self.workspace = Path(workspace).resolve()
        self.sessione = _ref_sicuro(sessione)
        impronta = hashlib.sha1(
            os.path.normcase(str(self.workspace)).encode("utf-8")
        ).hexdigest()[:16]
        self.git_dir = Path(radice).resolve() / f"{impronta}.git"
        self.ref = f"refs/ombra/{self.sessione}"
        self.indice = self.git_dir / f"index-{self.sessione}"
        self._chiave = str(self.git_dir)

    # ------------------------------------------------------------------
    # git
    # ------------------------------------------------------------------
    def _env(self) -> dict[str, str]:
        env = {
            k: v for k, v in os.environ.items()
            if not k.startswith("GIT_") or k in ("GIT_EXEC_PATH",)
        }
        env.update(_AUTORE)
        env.update({
            "GIT_DIR": str(self.git_dir),
            "GIT_WORK_TREE": str(self.workspace),
            "GIT_INDEX_FILE": str(self.indice),
            # Nessuna configurazione dell'utente: firme, hook, fsmonitor e
            # filtri globali non devono entrare in una fotografia automatica.
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
        })
        return env

    def _git(self, *args: str, entrata: str | None = None,
             controlla: bool = True) -> subprocess.CompletedProcess:
        comando = [
            "git",
            "-c", "core.autocrlf=false",
            "-c", "core.safecrlf=false",
            "-c", "core.quotepath=off",
            "-c", "core.longpaths=true",
            "-c", "core.hooksPath=" + os.devnull,
            "-c", "gc.auto=0",
            "-c", "advice.addEmbeddedRepo=false",
            *args,
        ]
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0  # type: ignore[attr-defined]
        proc = subprocess.run(
            comando, cwd=str(self.workspace), env=self._env(), input=entrata,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_S, creationflags=flags,
        )
        if controlla and proc.returncode != 0:
            raise ErroreOmbra((proc.stderr or proc.stdout or "git").strip()[:500])
        return proc

    def _prepara(self) -> None:
        if (self.git_dir / "HEAD").is_file():
            return
        self.git_dir.parent.mkdir(parents=True, exist_ok=True)
        self._git("init", "--quiet")
        info = self.git_dir / "info"
        info.mkdir(exist_ok=True)
        (info / "exclude").write_text(
            "# Escluse dall'ombra dall'harness (core/ombra.py)\n"
            + "\n".join(ESCLUSE) + "\n",
            encoding="utf-8",
        )
        # L'albero vuoto come oggetto vero: e' la base del diff del primo commit.
        self._git("hash-object", "-w", "-t", "tree", "--stdin", entrata="")
        # Chi apre la cartella deve capire cos'e' senza leggere il codice.
        (self.git_dir / "description").write_text(
            f"Ombra di {self.workspace}\n", encoding="utf-8",
        )

    def _punta(self) -> str | None:
        proc = self._git("rev-parse", "--verify", "--quiet", f"{self.ref}^{{commit}}",
                         controlla=False)
        sha = proc.stdout.strip()
        return sha if proc.returncode == 0 and sha else None

    def _escludi_grossi(self) -> None:
        """Toglie dall'indice i file cambiati che superano ``MAX_FILE_MB``."""
        proc = self._git("diff", "--cached", "--name-only", "-z", "--diff-filter=AM",
                         controlla=False)
        tetto = MAX_FILE_MB * 1024 * 1024
        grossi = []
        for nome in filter(None, proc.stdout.split("\0")):
            try:
                if (self.workspace / nome).stat().st_size > tetto:
                    grossi.append(nome)
            except OSError:
                continue
        if grossi:
            self._git("rm", "--cached", "--quiet", "--pathspec-from-file=-",
                      "--pathspec-file-nul", entrata="\0".join(grossi), controlla=False)
            with (self.git_dir / "info" / "exclude").open("a", encoding="utf-8") as fh:
                for nome in grossi:
                    fh.write("/" + nome.replace("\\", "/") + "\n")

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------
    @property
    def disponibile(self) -> bool:
        return git_disponibile() and self.workspace.is_dir()

    def punta(self) -> str | None:
        """L'ultimo commit della sessione, o ``None`` se non ce n'e'."""
        if not (self.git_dir / "HEAD").is_file():
            return None
        try:
            with _lock(self._chiave):
                return self._punta()
        except (OSError, subprocess.SubprocessError, ErroreOmbra):
            return None

    def istantanea(self, messaggio: str) -> Istantanea | None:
        """Fotografa il workspace. ``None`` se nulla e' cambiato o se non si puo'."""
        if not self.disponibile:
            return None
        try:
            with _lock(self._chiave):
                self._prepara()
                padre = self._punta()
                if padre and not self.indice.exists():
                    # Indice perso (cancellato, o sessione ripresa su un'altra
                    # macchina): si riparte dall'albero dell'ultimo commit,
                    # cosi' il diff resta quello vero.
                    self._git("read-tree", padre)
                self._git("add", "--all", "--ignore-errors", ".", controlla=False)
                self._escludi_grossi()
                albero = self._git("write-tree").stdout.strip()
                if padre:
                    albero_padre = self._git("rev-parse", f"{padre}^{{tree}}").stdout.strip()
                    if albero == albero_padre:
                        return None
                testo = (messaggio or "passo").strip()[:2000]
                argomenti = ["commit-tree", albero, "-m", testo]
                if padre:
                    argomenti[2:2] = ["-p", padre]
                sha = self._git(*argomenti).stdout.strip()
                self._git("update-ref", "-m", testo[:200], self.ref, sha, padre or "")
                stat = self._stat(padre, sha)
        except (OSError, subprocess.SubprocessError, ErroreOmbra) as exc:
            _LOGGER.warning("Ombra: istantanea non riuscita (%s): %s", self.workspace, exc)
            return None
        return Istantanea(sha=sha, padre=padre, messaggio=testo, **stat)

    def _stat(self, da: str | None, a: str) -> dict[str, Any]:
        base = da or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # albero vuoto
        proc = self._git("diff", "--numstat", "-z", "--no-renames", base, a, controlla=False)
        file = aggiunte = tolte = 0
        percorsi: list[str] = []
        for riga in filter(None, proc.stdout.split("\0")):
            parti = riga.split("\t", 2)
            if len(parti) != 3:
                continue
            file += 1
            if parti[0].isdigit():
                aggiunte += int(parti[0])
            if parti[1].isdigit():
                tolte += int(parti[1])
            if len(percorsi) < 200:
                percorsi.append(parti[2])
        return {"file": file, "aggiunte": aggiunte, "tolte": tolte, "percorsi": percorsi}

    def differenza(self, da: str | None, a: str | None = None) -> dict[str, Any]:
        """File e righe cambiati fra due commit (``a`` = ultimo della sessione)."""
        vuoto = {"file": 0, "aggiunte": 0, "tolte": 0, "percorsi": []}
        try:
            with _lock(self._chiave):
                a = a or self._punta()
                if not a or a == da:
                    return vuoto
                return self._stat(da, a)
        except (OSError, subprocess.SubprocessError, ErroreOmbra):
            return vuoto

    def elenco(self, limite: int = 100) -> list[dict[str, Any]]:
        """I commit della sessione, dal piu' recente, con il loro diff."""
        punta = self.punta()
        if not punta:
            return []
        try:
            with _lock(self._chiave):
                proc = self._git(
                    "log", f"--max-count={max(1, int(limite))}", "--format=%H%x1f%P%x1f%ct%x1f%B%x1e",
                    punta, controlla=False,
                )
                voci = []
                for blocco in filter(None, (b.strip("\n") for b in proc.stdout.split("\x1e"))):
                    sha, padri, quando, testo = [*blocco.split("\x1f", 3), "", "", "", ""][:4]
                    padre = padri.split()[0] if padri.strip() else None
                    voci.append({
                        "sha": sha, "padre": padre, "quando": int(quando or 0),
                        "messaggio": testo.strip(), **self._stat(padre, sha),
                    })
                return voci
        except (OSError, subprocess.SubprocessError, ErroreOmbra):
            return []

    def appartiene(self, sha: str) -> bool:
        """``sha`` e' nella storia di questa sessione?"""
        punta = self.punta()
        if not punta or not re.fullmatch(r"[0-9a-fA-F]{7,64}", sha or ""):
            return False
        try:
            with _lock(self._chiave):
                proc = self._git("merge-base", "--is-ancestor", sha, punta, controlla=False)
                return proc.returncode == 0
        except (OSError, subprocess.SubprocessError, ErroreOmbra):
            return False

    def ripristina(self, sha: str) -> dict[str, Any]:
        """Riporta i file del workspace come erano al commit ``sha``.

        Prima fotografa lo stato attuale, quindi il ripristino si annulla
        ripristinando il commit "prima del ripristino". Tocca solo i file che
        l'ombra conosce: gli esclusi e i file ignorati restano dove sono.
        Solleva ``ErroreOmbra`` se ``sha`` non e' della sessione.
        """
        if not self.disponibile:
            raise ErroreOmbra("git non disponibile o workspace mancante.")
        if not self.appartiene(sha):
            raise ErroreOmbra("Il commit non appartiene a questa conversazione.")
        prima = self.istantanea(f"prima del ripristino a {sha[:10]}")
        try:
            with _lock(self._chiave):
                attuale = self._punta()
                bersaglio = self._git("rev-parse", "--verify", f"{sha}^{{commit}}").stdout.strip()
                if attuale == bersaglio:
                    return {"ripristinati": 0, "tolti": 0, "prima": attuale, "a": bersaglio,
                            "istantanea": None}
                # File che il bersaglio non aveva: si tolgono.
                nuovi = self._git("diff", "--name-only", "-z", "--no-renames",
                                  "--diff-filter=A", bersaglio, attuale).stdout
                tolti = 0
                radice = self.workspace
                for nome in filter(None, nuovi.split("\0")):
                    percorso = (radice / nome)
                    try:
                        if percorso.resolve().is_relative_to(radice) and (
                            percorso.is_file() or percorso.is_symlink()
                        ):
                            percorso.unlink()
                            tolti += 1
                            _pota_cartelle_vuote(percorso.parent, radice)
                    except OSError:
                        continue
                # File cambiati o spariti: si riscrivono dal bersaglio.
                cambiati = self._git("diff", "--name-only", "-z", "--no-renames",
                                     "--diff-filter=DMT", bersaglio, attuale).stdout
                nomi = [n for n in cambiati.split("\0") if n]
                if nomi:
                    self._git("checkout", bersaglio, "--pathspec-from-file=-",
                              "--pathspec-file-nul", entrata="\0".join(nomi))
                # L'indice torna allineato al bersaglio, cosi' la prossima
                # istantanea misura il diff dal ripristino e non da prima.
                self._git("read-tree", bersaglio)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ErroreOmbra(f"Ripristino non riuscito: {exc}") from exc
        dopo = self.istantanea(f"ripristinato a {sha[:10]}")
        return {
            "ripristinati": len(nomi),
            "tolti": tolti,
            "prima": (prima.sha if prima else attuale),
            "a": bersaglio,
            "istantanea": dopo.come_dict() if dopo else None,
        }


def _pota_cartelle_vuote(cartella: Path, radice: Path) -> None:
    """Toglie le cartelle rimaste vuote risalendo, senza mai uscire dal workspace."""
    try:
        while cartella != radice and cartella.is_relative_to(radice):
            if any(cartella.iterdir()):
                return
            cartella.rmdir()
            cartella = cartella.parent
    except OSError:
        return


def messaggio_passo(passo: int, nomi: list[str] | tuple[str, ...], *, turno: int | None = None) -> str:
    """Il messaggio di commit di un passo: chi l'ha fatto e con quali tool."""
    quali = ", ".join(dict.fromkeys(nomi)) or "nessun tool"
    testa = f"turno {turno}, passo {passo}" if turno is not None else f"passo {passo}"
    return f"{testa}: {quali}\n\n{time.strftime('%Y-%m-%d %H:%M:%S')}"
