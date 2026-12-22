"""Istantanea leggera del workspace: quali file sono cambiati durante un sotto-turno.

Il 15/12/2026, nella prima prova vera del profilo capace, il lavoratore ha
dichiarato come "cambiati" quattro file di cui tre solo letti: ``touched_files``
conta anche le riletture, non e' un elenco di scritture. E il revisore, che
doveva scrivere solo in ``.analisi/``, ha cambiato ``articoli.py`` attraverso un
comando; il padre ha poi rieseguito le prove, le ha viste verdi e ha concluso
che il revisore si era sbagliato.

La risposta giusta a "cosa e' cambiato" e' guardare il disco prima e dopo:
``mtime`` e dimensione per file, con impronta dei file piccoli entro un budget.
Le cartelle che nessun elenco dell'harness mostra (``.git``, ``node_modules``, ``.venv``,
file nascosti) e il banco di prova ``.analisi/`` restano fuori.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

MAX_FILE = 20_000

MAX_IMPRONTA = 64 * 1024
MAX_LETTURA = 8 * 1024 * 1024
Istantanea = dict[str, tuple[int, int, bytes | None]]


def fotografa(base: str | Path) -> Istantanea:
    from ..tools import _da_saltare

    radice = Path(base)
    foto: Istantanea = {}
    residuo = MAX_LETTURA
    for cartella, dirs, files in os.walk(radice):
        dirs[:] = [
            d
            for d in dirs
            if not _da_saltare(d) and d != "__pycache__" and not (Path(cartella) / d).is_junction()
        ]
        for nome in files:
            if _da_saltare(nome) or nome.endswith((".pyc", ".pyo")):
                continue
            p = Path(cartella) / nome
            try:
                st = p.lstat()
            except OSError:
                continue
            # Due scritture veloci possono avere stessa lunghezza e stesso
            # timestamp anche con st_mtime_ns. Evita link e file speciali.
            digest = None
            if stat.S_ISREG(st.st_mode) and 0 < st.st_size <= min(residuo, MAX_IMPRONTA):
                residuo -= st.st_size
                try:
                    with p.open("rb") as f:
                        digest = hashlib.blake2s(f.read(st.st_size), digest_size=16).digest()
                except OSError:
                    pass
            foto[p.relative_to(radice).as_posix()] = (st.st_mtime_ns, st.st_size, digest)
            if len(foto) >= MAX_FILE:
                return foto
    return foto


def cambiati(prima: Istantanea, dopo: Istantanea, *, contenuto: bool = False) -> list[str]:
    """Creati, modificati o cancellati, in ordine.

    ``contenuto``: un file riscritto identico (cambia solo la data) non conta.
    """
    diversi = prima.keys() ^ dopo.keys()
    for k in prima.keys() & dopo.keys():
        a, b = prima[k], dopo[k]
        if contenuto and a[2] is not None and a[1:] == b[1:]:
            continue
        # L'esaurimento del budget in una delle due scansioni non e' una modifica.
        if a[:2] != b[:2] or (a[2] is not None and b[2] is not None and a[2] != b[2]):
            diversi.add(k)
    return sorted(diversi)
