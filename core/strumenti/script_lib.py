"""La libreria che il tool ``script`` mette davanti al programma del modello.

Questo file **non viene importato dall'harness**: il suo testo viene letto e
anteposto al codice del modello, e il tutto gira con ``python3 -`` nella
sandbox (o sull'host, se la sandbox e' spenta), con il workspace come cartella
corrente. Per questo usa solo la libreria standard e non importa niente del
pacchetto ``core``.

Le funzioni ricalcano i tool con lo stesso nome, cosi' il modello non deve
imparare un secondo vocabolario:

    read(path, start=None, end=None) -> str
    write(path, content) -> str                 # il percorso relativo
    edit(path, old, new, count=1) -> int        # quante sostituzioni
    search(pattern, glob="*", path=".") -> list[tuple[str, int, str]]
    ls(path=".", pattern="*") -> list[str]
    run(cmd, timeout=120) -> Esito(rc, out, err)

Le regole meccaniche dei tool valgono anche qui:

* niente percorsi fuori dal workspace;
* ``write`` non sovrascrive un file esistente che ne' l'harness ne' lo script
  hanno letto (l'harness passa l'elenco dei file gia' letti);
* ``edit`` pretende che ``old`` compaia esattamente ``count`` volte;
* in un turno di sola lettura si scrive solo nel banco di prova ``.analisi/``.

Alla fine, anche se il programma solleva un'eccezione o chiama ``sys.exit``,
la libreria stampa su stdout una riga marcata con gli effetti (file scritti e
loro impronta, file letti): l'harness la toglie dall'output e la usa per
aggiornare il suo stato come dopo un ``write_file``.
"""

import atexit as _atexit
import fnmatch as _fnmatch
import hashlib as _hashlib
import json as _json
import os as _os
import re as _re
import subprocess as _subprocess
import sys as _sys
from collections import namedtuple as _namedtuple

# Sostituiti dall'harness prima dell'esecuzione (vedi ``script.componi``).
_CONOSCIUTI = set()
_SOLA_LETTURA = False
_PERIMETRO = None
_MARCATORE = "\x1e__HARNESS_EFFETTI__"

_RADICE = _os.path.realpath(_os.getcwd())
_SALTA = {".git", "node_modules", ".venv", "venv", "__pycache__", ".mypy_cache",
          ".pytest_cache", ".ruff_cache", "dist", "build", ".deposito", ".tox"}
# Testo originale dei file scritti, per l'harness (simboli nuovi, copertura).
_MAX_PRIMA = 200_000
_scritti = {}
_prima = {}
_nuovi = set()
_letti = set()
# Gli esiti di ``run()``, con quante scritture c'erano state fino a li'.
_comandi = []
_scritture = [0]

Esito = _namedtuple("Esito", "rc out err")


def _percorso(path):
    """(assoluto, relativo POSIX) di ``path``, rifiutando le uscite dal workspace."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError("percorso vuoto")
    assoluto = _os.path.realpath(_os.path.join(_RADICE, path))
    if assoluto != _RADICE and not assoluto.startswith(_RADICE + _os.sep):
        raise PermissionError(f"'{path}' e' fuori dal workspace")
    relativo = _os.path.relpath(assoluto, _RADICE).replace(_os.sep, "/")
    return assoluto, relativo


def _leggi_testo(assoluto):
    with open(assoluto, encoding="utf-8", errors="replace", newline="") as fh:
        return fh.read()


def read(path, start=None, end=None):
    """Il testo del file. ``start``/``end``: righe 1-based, ``end`` inclusa."""
    assoluto, relativo = _percorso(path)
    testo = _leggi_testo(assoluto)
    _letti.add(relativo)
    if start is None and end is None:
        return testo
    righe = testo.splitlines(keepends=True)
    inizio = max(1, int(start or 1)) - 1
    fine = len(righe) if end is None else int(end)
    return "".join(righe[inizio:fine])


def _nel_perimetro(relativo):
    if _PERIMETRO is None or relativo.startswith(".analisi/"):
        return True
    for g in _PERIMETRO:
        base = g.rstrip("/*")
        if _fnmatch.fnmatchcase(relativo, g) or relativo == g.rstrip("/") \
                or relativo.startswith(base + "/"):
            return True
    return False


def _puo_scrivere(relativo, esiste):
    if not _nel_perimetro(relativo):
        raise PermissionError(f"'{relativo}' e' fuori dal perimetro: {_PERIMETRO}")
    if _SOLA_LETTURA and not relativo.startswith(".analisi/"):
        raise PermissionError(
            f"richiesta di sola lettura: si scrive solo in .analisi/ ('{relativo}')")
    if esiste and relativo not in _CONOSCIUTI and relativo not in _letti \
            and relativo not in _scritti:
        raise PermissionError(
            f"'{relativo}' esiste e non l'hai letto: chiama read('{relativo}') prima di riscriverlo")


def _scrivi(assoluto, relativo, testo, esiste):
    _scritture[0] += 1
    if relativo not in _prima:
        if not esiste:
            _nuovi.add(relativo)
        prima = _leggi_testo(assoluto) if esiste else None
        _prima[relativo] = prima if prima is None or len(prima) <= _MAX_PRIMA else None
    cartella = _os.path.dirname(assoluto)
    if cartella:
        _os.makedirs(cartella, exist_ok=True)
    temporaneo = assoluto + ".script-tmp"
    with open(temporaneo, "w", encoding="utf-8", newline="") as fh:
        fh.write(testo)
    _os.replace(temporaneo, assoluto)
    _scritti[relativo] = _hashlib.sha256(testo.encode("utf-8")).hexdigest()
    _letti.add(relativo)


def write(path, content):
    """Crea o riscrive il file. Un file esistente va prima letto."""
    if not isinstance(content, str):
        raise TypeError("content deve essere una stringa")
    assoluto, relativo = _percorso(path)
    esiste = _os.path.exists(assoluto)
    _puo_scrivere(relativo, esiste)
    _scrivi(assoluto, relativo, content, esiste)
    return relativo


def edit(path, old, new, count=1):
    """Sostituisce ``old`` con ``new``. ``old`` deve comparire ``count`` volte
    esatte (``count=None``: tutte, almeno una). Torna quante sostituzioni."""
    if not isinstance(old, str) or not old:
        raise ValueError("old deve essere una stringa non vuota")
    assoluto, relativo = _percorso(path)
    if not _os.path.exists(assoluto):
        raise FileNotFoundError(relativo)
    testo = _leggi_testo(assoluto)
    volte = testo.count(old)
    if volte == 0:
        raise ValueError(f"in '{relativo}' il testo da sostituire non c'e'")
    if count is not None and volte != count:
        raise ValueError(
            f"in '{relativo}' il testo da sostituire compare {volte} volte, non {count}")
    # Trovare ``old`` e' gia' la prova di conoscere il file: niente read prima.
    _letti.add(relativo)
    _puo_scrivere(relativo, True)
    _scrivi(assoluto, relativo, testo.replace(old, new), True)
    return volte


def _cammina(path):
    assoluto, _ = _percorso(path)
    if _os.path.isfile(assoluto):
        yield assoluto
        return
    for cartella, sotto, file in _os.walk(assoluto):
        sotto[:] = sorted(d for d in sotto if d not in _SALTA)
        for nome in sorted(file):
            yield _os.path.join(cartella, nome)


def ls(path=".", pattern="*"):
    """I file sotto ``path`` (ricorsivo), relativi al workspace, filtrati per nome."""
    return [
        _os.path.relpath(f, _RADICE).replace(_os.sep, "/")
        for f in _cammina(path)
        if _fnmatch.fnmatch(_os.path.basename(f), pattern)
    ]


def search(pattern, glob="*", path=".", ignorecase=True, limit=2000):
    """(file, riga, testo) per ogni riga che contiene la regex ``pattern``."""
    rx = _re.compile(pattern, _re.I if ignorecase else 0)
    trovati = []
    for f in _cammina(path):
        if not _fnmatch.fnmatch(_os.path.basename(f), glob):
            continue
        try:
            if _os.path.getsize(f) > 2_000_000:
                continue
            with open(f, encoding="utf-8", errors="strict") as fh:
                righe = fh.read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        relativo = _os.path.relpath(f, _RADICE).replace(_os.sep, "/")
        for numero, riga in enumerate(righe, 1):
            if rx.search(riga):
                trovati.append((relativo, numero, riga))
                if len(trovati) >= limit:
                    return trovati
    return trovati


def run(cmd, timeout=120):
    """Esegue un comando di shell nel workspace. Non solleva se fallisce: guarda ``rc``."""
    try:
        proc = _subprocess.run(cmd, shell=True, cwd=_RADICE, capture_output=True,
                               text=True, errors="replace", timeout=timeout)
    except _subprocess.TimeoutExpired as exc:
        _comandi.append((str(cmd), 124, _scritture[0]))
        return Esito(124, exc.stdout or "", f"timeout dopo {timeout}s")
    _comandi.append((str(cmd), proc.returncode, _scritture[0]))
    return Esito(proc.returncode, proc.stdout, proc.stderr)


def _effetti():
    try:
        _sys.stdout.flush()
    except Exception:  # noqa: BLE001 - stdout chiuso dal programma: si prova lo stesso
        pass
    dati = {"scritti": _scritti, "prima": _prima, "nuovi": sorted(_nuovi),
            "letti": sorted(_letti), "comandi": _comandi[-50:], "scritture": _scritture[0]}
    _sys.__stdout__.write("\n" + _MARCATORE + _json.dumps(dati, ensure_ascii=False) + "\n")
    _sys.__stdout__.flush()


# Solo quando gira come programma (``python3 -``): importata per sbaglio --
# un test che scorre i moduli di ``core`` -- non deve stampare niente.
if __name__ == "__main__":
    _atexit.register(_effetti)
