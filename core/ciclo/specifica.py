"""I test dell'utente mentre una verifica e' rossa: sono ancora gli stessi?

``tools._refuse_test_edit`` rifiuta un ``edit_file`` che toglie asserzioni
mentre la suite e' rossa. Un ``rm test_x.py``, un ``sed -i`` o uno ``script``
fanno la stessa cosa e non passano di li': la suite torna verde perche' e'
cambiata la domanda. Qui si guarda il disco invece della chiamata, quindi non
importa con quale tool e' successo.

La fotografia si fa quando compare il rosso e si confronta quando sparisce. Un
test aggiornato **prima** del rosso (la nuova specifica scritta per prima) non
conta, come per la guardia. Le asserzioni si cercano in tutti i file di test
insieme: spostarle da un file a un altro non e' perderle.
"""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

MAX_FILE = 600
MAX_BYTE = 400_000


def _file_di_test(base: Path) -> set[str]:
    from ..tools import _da_saltare, looks_like_test_file

    trovati: set[str] = set()
    for cartella, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not _da_saltare(d) and d != "__pycache__"]
        for nome in files:
            rel = (Path(cartella) / nome).relative_to(base).as_posix()
            if nome.endswith(".py") and looks_like_test_file(rel):
                trovati.add(rel)
                if len(trovati) >= MAX_FILE:
                    return trovati
    return trovati


def _leggi(base: Path, file: set[str]) -> dict[str, str]:
    testi: dict[str, str] = {}
    for rel in file:
        p = base / rel
        try:
            if p.stat().st_size <= MAX_BYTE:
                testi[rel] = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return testi


class Specifica:
    def __init__(self, base: str | Path) -> None:
        self.base = Path(base)
        # Solo i test che c'erano all'inizio del turno: quelli scritti dopo
        # sono dell'agente, e li puo' cambiare.
        self.utente = _file_di_test(self.base)
        self.prima: dict[str, str] | None = None

    def controlla(self, rosso: bool, scritti_dall_agente: set[str]) -> list[str]:
        """Le asserzioni perse da quando la verifica e' diventata rossa.

        Finche' e' rossa non si giudica niente. Se al ritorno del verde manca
        qualcosa la fotografia resta, cosi' un ripristino si vede.
        """
        if rosso:
            if self.prima is None:
                self.prima = _leggi(self.base, self.utente - scritti_dall_agente)
            return []
        if self.prima is None:
            return []
        perse = self._perse()
        if not perse:
            self.prima = None
        return perse

    def _perse(self) -> list[str]:
        from ..tools import _skip_markers, assertion_signatures

        prima = self.prima or {}
        adesso = _leggi(self.base, set(prima))
        if adesso == prima:
            return []
        # Un file spostato: le sue asserzioni stanno in un test che prima non c'era.
        tutti = {**_leggi(self.base, _file_di_test(self.base)), **adesso}
        perse: Counter[str] = Counter()
        for testo in prima.values():
            perse += assertion_signatures(testo)
        for testo in tutti.values():
            perse -= assertion_signatures(testo)
        voci: list[str] = []
        for rel, testo in sorted(prima.items()):
            nuovo = adesso.get(rel)
            if nuovo == testo:
                continue
            mancano = (assertion_signatures(testo) - assertion_signatures(nuovo or "")) & perse
            if mancano:
                stato = "file cancellato" if nuovo is None else "asserzioni tolte o cambiate"
                voci.append(f"{rel}: {stato}: " + "; ".join(a[:120] for a in list(mancano)[:3]))
            elif nuovo is not None and _skip_markers(nuovo) > _skip_markers(testo):
                voci.append(f"{rel}: test marcati skip o xfail")
        return voci
