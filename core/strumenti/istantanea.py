"""Istantanea leggera del workspace: quali file sono cambiati durante un sotto-turno.

Il 15/12/2026, nella prima prova vera del profilo capace, il lavoratore ha
dichiarato come "cambiati" quattro file di cui tre solo letti: ``touched_files``
conta anche le riletture, non e' un elenco di scritture. E il revisore, che
doveva scrivere solo in ``.analisi/``, ha cambiato ``articoli.py`` attraverso un
comando; il padre ha poi rieseguito le prove, le ha viste verdi e ha concluso
che il revisore si era sbagliato.

La risposta giusta a "cosa e' cambiato" e' guardare il disco prima e dopo:
``mtime`` e dimensione per file, senza leggere i contenuti. Le stesse cartelle
che nessun elenco dell'harness mostra (``.git``, ``node_modules``, ``.venv``,
file nascosti) e il banco di prova ``.analisi/`` restano fuori.
"""

from __future__ import annotations

import os
from pathlib import Path

MAX_FILE = 20_000

Istantanea = dict[str, tuple[int, int]]


def fotografa(base: str | Path) -> Istantanea:
    from ..tools import _da_saltare

    radice = Path(base)
    foto: Istantanea = {}
    for cartella, dirs, files in os.walk(radice):
        dirs[:] = [d for d in dirs if not _da_saltare(d) and d != "__pycache__"]
        for nome in files:
            if _da_saltare(nome) or nome.endswith((".pyc", ".pyo")):
                continue
            p = Path(cartella) / nome
            try:
                st = p.stat()
            except OSError:
                continue
            foto[p.relative_to(radice).as_posix()] = (st.st_mtime_ns, st.st_size)
            if len(foto) >= MAX_FILE:
                return foto
    return foto


def cambiati(prima: Istantanea, dopo: Istantanea) -> list[str]:
    """Creati, modificati o cancellati, in ordine."""
    return sorted(k for k in prima.keys() | dopo.keys() if prima.get(k) != dopo.get(k))
