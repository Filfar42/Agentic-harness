"""Lo strato decisionale: decisori in cascata, dal meno al piu' caro, che possono astenersi.

Contratto (``Cascata.decidi``):

* ingresso: un dizionario piccolo di fatti gia' noti all'harness, mai la chat;
* uscita: una ``Decisione`` con scelta, confidenza e fonte, oppure astenuta.
  Astenersi vuol dire "decide il modello principale", cioe' il comportamento
  di sempre: nessun guasto qui dentro puo' fermare un turno;
* un decisore che lancia, sfora il tempo o risponde fuori dalle classi
  ammesse e' come se si fosse astenuto; dopo ``GUASTI_MASSIMI`` di fila si spegne.

Permessi, sandbox e guardie sui comandi **non** passano di qui: restano codice
deterministico altrove, e una decisione di questo strato non li scavalca.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GUASTI_MASSIMI = 3

Contesto = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Decisione:
    famiglia: str
    scelta: str | None
    confidenza: float = 0.0
    fonte: str = ""
    ms: float = 0.0
    # Un motivo per ogni decisore passato oltre: serve a capire le astensioni.
    scartati: tuple[str, ...] = ()

    @property
    def astenuta(self) -> bool:
        return self.scelta is None


@dataclass(slots=True)
class Decisore:
    """``fn`` torna una distribuzione sulle classi, o ``None`` per astenersi."""

    nome: str
    fn: Callable[[Contesto], Mapping[str, float] | None]
    soglia: float = 0.8
    # ``None`` per il codice locale; un numero per chi parla con un altro processo.
    tempo_massimo_s: float | None = None
    guasti: int = field(default=0, init=False)

    @property
    def spento(self) -> bool:
        return self.guasti >= GUASTI_MASSIMI

    def chiama(self, contesto: Contesto) -> Mapping[str, float] | None:
        if self.tempo_massimo_s is None:
            return self.fn(contesto)
        esito: list[Any] = []

        def lavoro() -> None:
            try:
                esito.append((True, self.fn(contesto)))
            except Exception as e:  # noqa: BLE001 - qualunque guasto e' un'astensione
                esito.append((False, e))

        t = threading.Thread(target=lavoro, daemon=True, name=f"decisore-{self.nome}")
        t.start()
        t.join(self.tempo_massimo_s)
        if not esito:
            raise TimeoutError(f"oltre {self.tempo_massimo_s} s")
        riuscito, valore = esito[0]
        if not riuscito:
            raise valore
        return valore


def _valida(p: Any, classi: frozenset[str]) -> tuple[str, float]:
    if not isinstance(p, Mapping) or not p:
        raise ValueError("non e' una distribuzione")
    for k, v in p.items():
        if k not in classi:
            raise ValueError(f"classe non ammessa: {str(k)[:40]}")
        if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or not 0 <= v <= 1:
            raise ValueError("probabilita' fuori scala")
    if sum(p.values()) > 1.01:
        raise ValueError("probabilita' che sommano a piu' di 1")
    return max(p.items(), key=lambda t: t[1])


class Cascata:
    def __init__(self, famiglia: str, classi: Sequence[str], decisori: Sequence[Decisore]) -> None:
        self.famiglia = famiglia
        self.classi = frozenset(classi)
        self.decisori = list(decisori)

    def decidi(self, contesto: Contesto) -> Decisione:
        inizio = time.perf_counter()
        scartati: list[str] = []
        for d in self.decisori:
            if d.spento:
                scartati.append(f"{d.nome}: spento dopo {GUASTI_MASSIMI} guasti")
                continue
            try:
                grezza = d.chiama(contesto)
                if grezza is None:
                    d.guasti = 0
                    scartati.append(f"{d.nome}: astenuto")
                    continue
                scelta, p = _valida(grezza, self.classi)
            except Exception as e:  # noqa: BLE001 - un guasto qui non ferma il turno
                d.guasti += 1
                scartati.append(f"{d.nome}: {type(e).__name__}")
                continue
            d.guasti = 0
            if p >= d.soglia:
                return Decisione(self.famiglia, scelta, p, d.nome,
                                 (time.perf_counter() - inizio) * 1000, tuple(scartati))
            scartati.append(f"{d.nome}: sotto soglia ({p:.2f})")
        return Decisione(self.famiglia, None, ms=(time.perf_counter() - inizio) * 1000,
                         scartati=tuple(scartati))


class Registro:
    """Diario JSONL delle decisioni. Categorie e numeri, mai testo della conversazione."""

    def __init__(self, file: Path | None = None) -> None:
        self.file = file
        self.righe: list[dict[str, Any]] = []

    def scrivi(self, **riga: Any) -> None:
        self.righe.append(riga)
        if self.file is None:
            return
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            with self.file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(riga, ensure_ascii=False) + "\n")
        except OSError:
            self.file = None        # disco pieno o percorso sparito: il turno continua
