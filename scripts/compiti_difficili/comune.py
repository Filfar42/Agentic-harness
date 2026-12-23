"""Il giudice comune: gira nel container, un esito per caso, nessun LLM.

Ogni ``giudice.py`` chiama ``caso(categoria, nome, atteso, funzione)`` e chiude
con ``fine()``. Un caso che non finisce entro il suo tempo e' un errore di quel
caso, non di tutto il compito.
"""

from __future__ import annotations

import ast
import json
import signal
import sys
import time
from pathlib import Path
from typing import Any

CONSEGNA = Path("/consegna")
sys.path.insert(0, str(CONSEGNA))
sys.setrecursionlimit(1000)
ESITI: list[dict[str, Any]] = []


class Scaduto(BaseException):
    pass


def _scade(*_: Any) -> None:
    raise Scaduto


signal.signal(signal.SIGALRM, _scade)


def normale(v: Any) -> Any:
    """Un valore confrontabile che distingue 1, 1.0 e True, e regge i NaN."""
    if isinstance(v, dict):
        return {k: normale(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [normale(x) for x in v]
    return f"{type(v).__name__}:{v!r}"


def esito(funzione: Any, errori: tuple[type[BaseException], ...] = ()) -> tuple[str, Any]:
    try:
        return "valore", funzione()
    except errori:
        return "errore", None


def caso(categoria: str, nome: str, atteso: tuple[str, Any], funzione: Any,
         errori: tuple[type[BaseException], ...] = (ValueError,), secondi: float = 5) -> bool:
    inizio = time.perf_counter()
    signal.setitimer(signal.ITIMER_REAL, secondi)
    try:
        avuto = esito(funzione, errori)
        signal.setitimer(signal.ITIMER_REAL, 0)
        ok = avuto[0] == atteso[0] and normale(avuto[1]) == normale(atteso[1])
        dettaglio = "" if ok else f"atteso {str(atteso)[:300]} avuto {str(avuto)[:300]}"
    except Scaduto:
        ok, dettaglio = False, f"oltre {secondi} s"
    except BaseException as exc:  # noqa: BLE001 - qualunque eccezione e' un caso fallito
        ok, dettaglio = False, f"atteso {str(atteso)[:200]} avuto {type(exc).__name__}: {str(exc)[:200]}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    ESITI.append({"categoria": categoria, "nome": nome[:300], "ok": ok, "dettaglio": dettaglio,
                  "s": round(time.perf_counter() - inizio, 3)})
    return ok


def vietati(file: str, moduli: set[str], nomi: set[str] = frozenset()) -> None:  # type: ignore[assignment]
    """La consegna non usa cio' che la richiesta vieta (guarda tutti i .py consegnati)."""
    trovati = []
    for p in [CONSEGNA / file, *(q for q in CONSEGNA.glob("*.py") if not q.name.startswith("test"))]:
        try:
            albero = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError) as exc:
            trovati.append(f"{p.name}: {exc}")
            continue
        for n in ast.walk(albero):
            if isinstance(n, ast.Import):
                trovati += [a.name for a in n.names if a.name.split(".")[0] in moduli]
            elif isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in moduli:
                trovati.append(str(n.module))
            elif isinstance(n, ast.Name) and n.id in nomi:
                trovati.append(n.id)
    ESITI.append({"categoria": "vincoli", "nome": "niente moduli o funzioni vietati", "ok": not trovati,
                  "dettaglio": ", ".join(sorted(set(trovati)))[:300], "s": 0})


def fine() -> None:
    # Su una riga marcata: la consegna puo' aver stampato altro.
    sys.__stdout__.write("\n@@ESITI@@" + json.dumps(ESITI, ensure_ascii=False) + "\n")
    sys.__stdout__.flush()
