"""I numeri di riga nelle letture: li vede il modello, non li vede l'harness.

Senza, il modello che vuole rileggere "attorno a quella funzione" conta le righe
a mano e sbaglia intervallo. I numeri si aggiungono **al confine**, quando la
richiesta parte (``core/backend.py``): la cronologia, le impronte delle righe
lette e la cache delle riletture continuano a lavorare sul testo vero del file.
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Sequence
from typing import Any

TOOL_DI_LETTURA = frozenset({"read_file", "read_files"})
# I marcatori di ``smart_truncate`` e di ``context.clip``.
_TAGLIO = re.compile(r"\[\.\.\.(?:troncato| .* )\.\.\.\]")
_NUMERATA = re.compile(r"[ \t]*(\d+) \|(?: |$)")


def _primo_e_ultimo(voce: dict[str, Any]) -> tuple[int, int | None]:
    totale = voce.get("total_lines")
    totale = totale if isinstance(totale, int) else None
    trovato = re.fullmatch(r"(\d+)-(\d+)", str(voce.get("range") or ""))
    if not trovato:
        return 1, totale
    fine = int(trovato[2])
    return int(trovato[1]), min(fine, totale) if totale is not None else fine


def numera(testo: str, primo: int, ultimo: int | None) -> str:
    """``12 | riga``. Oltre un taglio si riparte dal fondo, che e' noto."""
    righe = testo.splitlines()
    tagli = [i for i, r in enumerate(righe) if _TAGLIO.fullmatch(r.strip())]
    if not tagli:
        return "\n".join(f"{primo + i} | {r}" for i, r in enumerate(righe))
    fuori = [f"{primo + i} | {r}" for i, r in enumerate(righe[: tagli[0]])]
    fuori += righe[tagli[0]: tagli[-1] + 1]
    coda = righe[tagli[-1] + 1:]
    da = None if ultimo is None else ultimo - len(coda) + 1
    return "\n".join([*fuori, *(r if da is None else f"{da + i} | {r}"
                                for i, r in enumerate(coda))])


@functools.lru_cache(maxsize=512)
def _contenuto_numerato(grezzo: str) -> str:
    try:
        esito = json.loads(grezzo)
    except (ValueError, RecursionError):
        return grezzo
    if not isinstance(esito, dict) or esito.get("_compacted"):
        return grezzo
    elenco = esito.get("files")
    cambiato = False
    for voce in elenco if isinstance(elenco, list) else [esito]:
        if not isinstance(voce, dict):
            continue
        testo = voce.get("content")
        if isinstance(testo, str) and testo and "filepath" in voce:
            voce["content"] = numera(testo, *_primo_e_ultimo(voce))
            cambiato = True
    return json.dumps(esito, ensure_ascii=False) if cambiato else grezzo


def con_numeri_di_riga(messages: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """I messaggi con le letture numerate. Non modifica quelli ricevuti."""
    return [
        {**m, "content": _contenuto_numerato(m["content"])}
        if m.get("role") == "tool" and m.get("name") in TOOL_DI_LETTURA
        and isinstance(m.get("content"), str) else m
        for m in messages
    ]


def senza_numeri(old_string: str, new_string: str) -> tuple[str, str] | None:
    """I due testi di una modifica senza i numeri copiati dalla lettura.

    Solo se **ogni** riga di ``old_string`` e' numerata e i numeri sono
    consecutivi: una tabella che comincia per "1 | " resta com'e' se il resto
    non torna. ``None`` se non c'e' niente da togliere.
    """
    righe = old_string.split("\n")
    if righe and not righe[-1].strip():
        righe = righe[:-1]
    trovati = [_NUMERATA.match(r) for r in righe]
    if not trovati or not all(trovati):
        return None
    numeri = [int(t[1]) for t in trovati if t]
    if numeri != list(range(numeri[0], numeri[0] + len(numeri))):
        return None

    def pulisci(testo: str) -> str:
        return "\n".join(_NUMERATA.sub("", r, count=1) for r in testo.split("\n"))

    return pulisci(old_string), pulisci(new_string)
