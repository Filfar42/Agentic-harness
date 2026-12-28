"""Classificatore lineare sparso in Python puro: nessuna dipendenza, microsecondi a decisione.

E' il gradino "discriminativo" piu' piccolo possibile. Serve come termine di
paragone onesto: un encoder o un piccolo LLM deve battere questo, non il nulla.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

VERSIONE = 1


def softmax(v: Sequence[float]) -> list[float]:
    m = max(v)
    e = [math.exp(x - m) for x in v]
    s = sum(e)
    return [x / s for x in e]


class Lineare:
    """Regressione logistica multinomiale con temperatura di calibrazione."""

    def __init__(self, classi: Sequence[str], pesi: dict[str, list[float]] | None = None,
                 temperatura: float = 1.0) -> None:
        self.classi = list(classi)
        self.pesi = pesi or {}
        self.temperatura = temperatura

    def punteggi(self, tratti: Iterable[str]) -> list[float]:
        z = [0.0] * len(self.classi)
        for t in tratti:
            w = self.pesi.get(t)
            if w:
                for k, x in enumerate(w):
                    z[k] += x
        return z

    def probabilita(self, tratti: Iterable[str]) -> dict[str, float]:
        z = [x / self.temperatura for x in self.punteggi(tratti)]
        return dict(zip(self.classi, softmax(z), strict=True))

    def addestra(self, x: Sequence[Sequence[str]], y: Sequence[str], *, epoche: int = 12,
                 passo: float = 0.3, l2: float = 1e-4, minimo: int = 3, seme: int = 0) -> Lineare:
        conta: dict[str, int] = {}
        for tratti in x:
            for t in set(tratti):
                conta[t] = conta.get(t, 0) + 1
        self.pesi = {t: [0.0] * len(self.classi) for t, n in conta.items() if n >= minimo}
        accumulo = dict.fromkeys(self.pesi, 1e-6)
        indice = {c: i for i, c in enumerate(self.classi)}
        ordine = list(range(len(x)))
        r = random.Random(seme)
        for _ in range(epoche):
            r.shuffle(ordine)
            for i in ordine:
                attivi = [t for t in x[i] if t in self.pesi]
                g = softmax(self.punteggi(attivi))
                g[indice[y[i]]] -= 1.0
                norma = sum(v * v for v in g)
                for t in attivi:
                    accumulo[t] += norma
                    s = passo / math.sqrt(accumulo[t])
                    w = self.pesi[t]
                    for k, v in enumerate(g):
                        w[k] -= s * (v + l2 * w[k])
        return self

    def calibra(self, x: Sequence[Sequence[str]], y: Sequence[str]) -> Lineare:
        """Sceglie la temperatura che minimizza la log-loss su esempi mai visti in addestramento."""
        indice = {c: i for i, c in enumerate(self.classi)}
        z = [self.punteggi(t) for t in x]

        def perdita(temp: float) -> float:
            return -sum(math.log(max(1e-12, softmax([v / temp for v in zi])[indice[yi]]))
                        for zi, yi in zip(z, y, strict=True))

        if x:
            self.temperatura = min((0.5 * 1.15 ** k for k in range(20)), key=perdita)
        return self

    def salva(self, percorso: Path, **meta: Any) -> None:
        percorso.write_text(json.dumps({
            "versione": VERSIONE, "classi": self.classi, "temperatura": self.temperatura,
            "pesi": {t: [round(v, 4) for v in w] for t, w in sorted(self.pesi.items())}, **meta,
        }, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def carica(cls, percorso: Path) -> Lineare:
        d = json.loads(percorso.read_text(encoding="utf-8"))
        if d.get("versione") != VERSIONE:
            raise ValueError("versione del modello di decisione non riconosciuta")
        return cls(d["classi"], d["pesi"], float(d["temperatura"]))
