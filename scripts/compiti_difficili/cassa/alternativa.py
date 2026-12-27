"""Prezzi in una lista, pezzi come indici, quote come frazioni."""
from collections import deque
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction


def _meta_in_su(f):
    return (2 * f.numerator + f.denominator) // (2 * f.denominator)


def _ripartisci(prezzi, indici, sconto):
    totale = sum(prezzi[i] for i in indici)
    if totale == 0:
        return
    quote = {i: Fraction(sconto * prezzi[i], totale) for i in indici}
    for i in indici:
        prezzi[i] -= int(quote[i])
    resto = sconto - sum(int(q) for q in quote.values())
    coda = deque(sorted(indici, key=lambda i: (int(quote[i]) - quote[i], i)))
    while resto:
        prezzi[coda.popleft()] -= 1
        resto -= 1


class _Conto:
    def __init__(self, righe):
        self.pezzi = [r for r in righe for _ in range(r["quantita"])]
        self.prezzi = [r["prezzo"] for r in self.pezzi]
        self.liberi = set(range(len(self.pezzi)))

    def della(self, categoria, fra):
        return [i for i in sorted(fra) if categoria is None or self.pezzi[i]["categoria"] == categoria]

    def percento(self, categoria, percento, cumulabile=False, **_):
        suoi = self.della(categoria, range(len(self.pezzi)) if cumulabile else self.liberi)
        for i in suoi:
            self.prezzi[i] -= _meta_in_su(Fraction(self.prezzi[i] * percento, 100))
        if not cumulabile:
            self.liberi -= set(suoi)

    def quantita(self, categoria, prendi, paga, **_):
        suoi = self.della(categoria, self.liberi)
        suoi.sort(key=self.prezzi.__getitem__, reverse=True)
        while len(suoi) >= prendi:
            gruppo, suoi = suoi[:prendi], suoi[prendi:]
            self.liberi -= set(gruppo)
            for i in gruppo[paga:]:
                self.prezzi[i] = 0

    def insieme(self, codici, prezzo, **_):
        while True:
            restano, scelti = sorted(self.liberi), []
            for codice in codici:
                trovato = next((i for i in restano if self.pezzi[i]["codice"] == codice), None)
                if trovato is None:
                    return
                restano.remove(trovato)
                scelti.append(trovato)
            somma = sum(self.prezzi[i] for i in scelti)
            if somma <= prezzo:
                return
            _ripartisci(self.prezzi, sorted(scelti), somma - prezzo)
            self.liberi -= set(scelti)


def _valida(righe, promozioni, buono):
    negativi = [buono, *(r[k] for r in righe for k in ("prezzo", "iva")), *(r["quantita"] - 1 for r in righe)]
    for p in promozioni:
        if p["tipo"] == "percento":
            negativi += [p["percento"], 100 - p["percento"]]
        elif p["tipo"] == "quantita":
            negativi += [p["paga"], p["prendi"] - p["paga"] - 1]
        elif p["tipo"] == "insieme":
            negativi += [p["prezzo"], len(p["codici"]) - 1]
        elif p["tipo"] == "soglia":
            negativi += [p["minimo"], p["sconto"]]
        else:
            raise ValueError(f"promozione sconosciuta: {p['tipo']}")
    if min(negativi) < 0:
        raise ValueError("valori non validi")


def scontrino(righe, promozioni=(), buono=0):
    _valida(righe, promozioni, buono)
    conto = _Conto(righe)
    partenza = sum(conto.prezzi)
    soglie = []
    for p in promozioni:
        if p["tipo"] == "soglia":
            soglie.append((p["sconto"], p["minimo"]))
        else:
            getattr(conto, p["tipo"])(**p)
    totale = sum(conto.prezzi)
    raggiunte = [s for s, minimo in soglie if minimo <= totale]
    if raggiunte:
        _ripartisci(conto.prezzi, range(len(conto.prezzi)), min(max(raggiunte), totale))
        totale = sum(conto.prezzi)
    iva = {}
    for aliquota in {r["iva"] for r in righe}:
        lordo = sum(c for r, c in zip(conto.pezzi, conto.prezzi) if r["iva"] == aliquota)
        netto = int((Decimal(lordo) * 100 / (100 + aliquota)).quantize(Decimal(1), ROUND_HALF_UP))
        iva[aliquota] = (netto, lordo - netto)
    return {"pezzi": [(r["codice"], c) for r, c in zip(conto.pezzi, conto.prezzi)], "totale": totale, "sconto": partenza - totale,
            "iva": iva, "da_pagare": max(0, totale - buono), "buono_residuo": max(0, buono - totale)}
