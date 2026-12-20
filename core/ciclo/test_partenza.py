"""I test nuovi passano anche sul codice di partenza? Allora non provano niente.

Da dove viene
-------------
Benchmark "presenze estremo" del 20/12/2026, glimmer-1.5: calcolo perfetto e
tutti i punti persi sui test. Il valutatore fa girare i test dell'agente su
copie della soluzione con un solo difetto reintrodotto, e 10-11 difetti su 31
non facevano fallire nessun test. I test c'erano, ed erano verdi: solo che
sarebbero stati verdi anche sul codice di prima, quello coi difetti.

Il controllo che serviva non e' "la suite e' verde" (lo era) ma "la suite
distingue il codice nuovo dal vecchio". Questo modulo lo fa una volta per
turno, ai controlli di chiusura:

1. all'inizio del turno si copia il workspace (``Partenza.fotografa``);
2. a fine lavoro si trovano le funzioni di test nuove o cambiate;
3. si prepara una copia con **il codice di partenza** e **i test di adesso**,
   e si fanno girare solo quelle funzioni, in un container usa e getta senza
   rete;
4. quelle che passano tutte vengono riportate al modello: non dimostrano le
   correzioni, e conviene farle fallire sul caso corretto.

Non giudica i test di regressione voluti (un comportamento che c'era e deve
restare): il modello puo' dirlo e lasciarli. Il controllo non tocca mai il
workspace reale e ogni guasto lo spegne in silenzio: e' un aiuto, non un
cancello.
"""

from __future__ import annotations

import ast
import json
import logging
import shutil
import tempfile
from pathlib import Path

from .. import sandbox

logger = logging.getLogger(__name__)

# Quante funzioni si provano e quante se ne riportano: oltre, il messaggio
# diventa un elenco che il modello non legge.
MAX_FUNZIONI = 200
MAX_RIPORTATE = 12
SECONDI = 120

_RUNNER = """
import json, sys, pytest
class Esiti:
    def __init__(self):
        self.esiti = {}
    def pytest_runtest_logreport(self, report):
        if report.when == 'call' or not report.passed:
            self.esiti[report.nodeid] = report.outcome
esiti = Esiti()
pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=no', '--', *sys.argv[1:]], plugins=[esiti])
print('\\nHARNESS_ESITI=' + json.dumps(esiti.esiti), flush=True)
"""


def _funzioni_di_test(sorgente: str) -> dict[str, str]:
    """``nome`` o ``Classe::nome`` -> sorgente della funzione, per i test di un file."""
    try:
        albero = ast.parse(sorgente)
    except (SyntaxError, ValueError):
        return {}
    trovate: dict[str, str] = {}
    for nodo in albero.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nodo.name.startswith("test"):
            trovate[nodo.name] = ast.get_source_segment(sorgente, nodo) or ""
        elif isinstance(nodo, ast.ClassDef) and nodo.name.startswith("Test"):
            for figlio in nodo.body:
                if isinstance(figlio, (ast.FunctionDef, ast.AsyncFunctionDef)) and figlio.name.startswith("test"):
                    trovate[f"{nodo.name}::{figlio.name}"] = ast.get_source_segment(sorgente, figlio) or ""
    return trovate


def _e_file_di_test(rel: str) -> bool:
    nome = rel.rsplit("/", 1)[-1]
    return nome.endswith(".py") and (
        nome.startswith("test_") or nome.endswith("_test.py") or nome == "conftest.py"
    )


def _file_py(radice: Path) -> dict[str, bytes]:
    from ..tools import _da_saltare

    out: dict[str, bytes] = {}
    for percorso in radice.rglob("*.py"):
        rel = percorso.relative_to(radice)
        if any(_da_saltare(p) for p in rel.parts) or not percorso.is_file():
            continue
        out[rel.as_posix()] = percorso.read_bytes()
    return out


def funzioni_nuove(partenza: Path, adesso: Path) -> tuple[list[str], dict[str, bytes]]:
    """Le funzioni di test nuove o cambiate (come nodeid) e i file di test da copiare."""
    prima = {r: b for r, b in _file_py(partenza).items() if _e_file_di_test(r)}
    dopo = {r: b for r, b in _file_py(adesso).items() if _e_file_di_test(r)}
    cambiati = {r: b for r, b in dopo.items() if prima.get(r) != b}
    nodi: list[str] = []
    for rel, contenuto in sorted(cambiati.items()):
        if rel.rsplit("/", 1)[-1] == "conftest.py":
            continue
        vecchie = _funzioni_di_test(prima.get(rel, b"").decode("utf-8", "replace"))
        for nome, corpo in _funzioni_di_test(contenuto.decode("utf-8", "replace")).items():
            if vecchie.get(nome) != corpo:
                nodi.append(f"{rel}::{nome}")
    return nodi[:MAX_FUNZIONI], cambiati


def _esegui(radice: Path, nodi: list[str], image: str) -> dict[str, str]:
    proc = sandbox._run_docker([
        "run", "--rm", "--pull=never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", sandbox.MEM_LIMIT, "--pids-limit", sandbox.PIDS_LIMIT,
        "--tmpfs", "/work:rw,size=256m", "--tmpfs", "/tmp:rw,size=128m",
        "--volume", f"{radice}:/input:ro", "--workdir", "/work",
        "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/work",
        "--entrypoint", "timeout", image, "--kill-after=2", str(SECONDI),
        "/bin/sh", "-c", 'cp -R /input/. /work/ && exec python -c "$0" "$@"',
        _RUNNER, *nodi,
    ], timeout=SECONDI + 30)
    marcatore = "\nHARNESS_ESITI="
    if marcatore not in proc.stdout:
        raise ValueError(f"pytest non ha dato esiti ({proc.returncode})")
    dati = json.loads(proc.stdout.rsplit(marcatore, 1)[1].partition("\n")[0])
    if not isinstance(dati, dict):
        raise ValueError("esiti non validi")
    return {str(k): str(v) for k, v in dati.items()}


def passano_sul_vecchio(esiti: dict[str, str], nodi: list[str]) -> list[str]:
    """Le funzioni i cui casi sono **tutti** passati sul codice di partenza.

    Una funzione parametrizzata con qualche caso rosso distingue gia' qualcosa;
    una che non compare negli esiti non e' stata raccolta (di solito importa
    una cosa che prima non c'era), e anche quella distingue.
    """
    verdi: list[str] = []
    for nodo in nodi:
        casi = [v for k, v in esiti.items() if k == nodo or k.startswith(nodo + "[")]
        if casi and all(v == "passed" for v in casi):
            verdi.append(nodo)
    return verdi


class Partenza:
    """La copia del workspace com'era all'inizio del turno."""

    def __init__(self) -> None:
        self._cartella: tempfile.TemporaryDirectory | None = None
        self.radice: Path | None = None

    def fotografa(self, base: Path) -> bool:
        from ..strumenti.esperimento import _snapshot

        try:
            self._cartella = tempfile.TemporaryDirectory(prefix="partenza-")
            self.radice = Path(self._cartella.name).resolve()
            _snapshot(base, self.radice)
            return True
        except (OSError, ValueError) as exc:
            logger.info("test sul codice di partenza spento: %s", exc)
            self.chiudi()
            return False

    def controlla(self, base: Path, image: str) -> list[str]:
        """Le funzioni di test nuove che passano anche sul codice di partenza."""
        if self.radice is None:
            return []
        try:
            nodi, file_test = funzioni_nuove(self.radice, base)
            if not nodi:
                return []
            with tempfile.TemporaryDirectory(prefix="test-partenza-") as tmp:
                prova = Path(tmp).resolve()
                shutil.copytree(self.radice, prova, dirs_exist_ok=True)
                for rel, contenuto in file_test.items():
                    destinazione = prova / rel
                    destinazione.parent.mkdir(parents=True, exist_ok=True)
                    destinazione.write_bytes(contenuto)
                return passano_sul_vecchio(_esegui(prova, nodi, image), nodi)
        except (OSError, ValueError, sandbox.SandboxError) as exc:
            logger.info("test sul codice di partenza non eseguito: %s", exc)
            return []

    def chiudi(self) -> None:
        if self._cartella is not None:
            try:
                self._cartella.cleanup()
            except OSError:
                pass
        self._cartella = None
        self.radice = None
