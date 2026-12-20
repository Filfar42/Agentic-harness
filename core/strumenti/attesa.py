"""Comandi che continuano in background mentre il modello lavora.

Con Qwen4 veloce (16/12/2026) circa un terzo del tempo di un turno e' attesa
di comandi e test: il modello genera in pochi secondi, poi resta fermo mentre
``pytest`` gira. Qui ``run_command`` non aspetta piu' oltre ``soglia_s``: il
comando continua in un thread, il modello riceve ``esito: "IN CORSO"`` e un
id, e il ciclo gli porta l'esito completo come ``<notifica>`` all'inizio del
primo passo dopo la fine.

Il modello non sceglie niente: nei log di Qwen4 il background esplicito non
compare mai, quindi lo decide il tempo. Tre regole:

- il thread **esegue e basta** (``ComandoInCorso.lavoro``): l'esito per il
  modello, che tocca ``ToolContext`` (comandi falliti, deposito, dubbi sulla
  verifica), si compone nel thread del ciclo quando si consegna;
- le scritture del modello mentre il comando gira si annotano sul comando
  (``annota_scritture``): un esito su file cambiati nel frattempo e' "da
  rifare", e un verde cosi' non vale come verifica;
- a fine turno i comandi rimasti si annullano: sull'host ``run_bounded`` uccide
  l'albero dei processi; in Docker cade il client e il comando nel container
  si ferma al suo ``timeout``.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any
from collections.abc import Callable

MAX_IN_CORSO = 2
SOGLIA_S = 8.0


@dataclass
class ComandoInCorso:
    id: str
    comando: str
    avviato: float
    # (esito grezzo, durata). L'esito e' un ``CompletedProcess`` o una stringa
    # JSON di errore gia' pronta (timeout, sandbox assente).
    risultato: tuple[Any, float] | None = None
    fatto: threading.Event = field(default_factory=threading.Event)
    annullato: threading.Event = field(default_factory=threading.Event)
    scritti: set[str] = field(default_factory=set)
    thread: threading.Thread | None = None

    def finito(self) -> bool:
        return self.fatto.is_set()


def _registro(ctx: Any) -> dict[str, ComandoInCorso]:
    reg = getattr(ctx, "comandi_in_corso", None)
    if reg is None:
        reg = {}
        ctx.comandi_in_corso = reg
    return reg


def in_corso(ctx: Any) -> list[ComandoInCorso]:
    return list(_registro(ctx).values())


def cerca(ctx: Any, comando: str) -> ComandoInCorso | None:
    chiave = " ".join(comando.split())
    return next((c for c in _registro(ctx).values()
                 if " ".join(c.comando.split()) == chiave), None)


def avvia(ctx: Any, comando: str, lavoro: Callable[[Callable[[], bool]], Any]) -> ComandoInCorso:
    """Fa partire ``lavoro(annullato)`` in un thread e lo registra.

    ``lavoro`` riceve una funzione da interrogare per sapere se fermarsi.
    """
    reg = _registro(ctx)
    ctx.contatore_comandi = int(getattr(ctx, "contatore_comandi", 0) or 0) + 1
    c = ComandoInCorso(id=f"cmd-{ctx.contatore_comandi}", comando=comando, avviato=time.monotonic())

    def corpo() -> None:
        esito: Any = RuntimeError("il comando si e' interrotto senza esito")
        try:
            esito = lavoro(c.annullato.is_set)
        except Exception as exc:  # noqa: BLE001 - l'esito deve arrivare comunque
            esito = exc
        finally:
            # Sempre, anche su un'uscita brusca: chi aspetta non resta appeso.
            c.risultato = (esito, time.monotonic() - c.avviato)
            c.fatto.set()

    c.thread = threading.Thread(target=corpo, name=f"harness-{c.id}", daemon=True)
    reg[c.id] = c
    c.thread.start()
    return c


def aspetta(c: ComandoInCorso, secondi: float | None,
            ferma: Callable[[], bool] | None = None) -> bool:
    """Aspetta a scatti (uno stop deve arrivare subito). True se e' finito."""
    fine = None if secondi is None else time.monotonic() + secondi
    while not c.fatto.is_set():
        if ferma is not None and ferma():
            return False
        resto = 0.1 if fine is None else min(0.1, fine - time.monotonic())
        if resto <= 0:
            return c.fatto.is_set()
        c.fatto.wait(resto)
    return True


def togli(ctx: Any, c: ComandoInCorso) -> None:
    _registro(ctx).pop(c.id, None)


def finiti(ctx: Any) -> list[ComandoInCorso]:
    """I comandi finiti, in ordine di avvio, tolti dal registro."""
    pronti = [c for c in _registro(ctx).values() if c.finito()]
    for c in pronti:
        togli(ctx, c)
    return pronti


def annulla_tutti(ctx: Any, attesa_s: float = 3.0) -> list[ComandoInCorso]:
    """Fine del turno o stop: chiede ai thread di smettere e li dimentica."""
    tutti = in_corso(ctx)
    for c in tutti:
        c.annullato.set()
    fine = time.monotonic() + attesa_s
    for c in tutti:
        c.fatto.wait(max(0.0, fine - time.monotonic()))
        togli(ctx, c)
    return tutti


def annota_scritture(ctx: Any, percorsi: list[str]) -> None:
    for c in _registro(ctx).values():
        if not c.finito():
            c.scritti.update(p for p in percorsi if p)
