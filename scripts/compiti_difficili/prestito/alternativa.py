"""Conti esatti con le frazioni; gli eventi si assegnano prima alle scadenze."""
import math
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction


def _centesimi(x):
    return math.floor(x + Fraction(1, 2))


def _costante(residuo, tasso, n):
    i = Fraction(tasso, 120_000)
    if not i:
        return _centesimi(Fraction(residuo, n))
    # valore di oggi di n rate da 1: somma geometrica
    sconto = 1 / (1 + i)
    return _centesimi(residuo / ((1 - sconto ** n) / i))


def _mese_dopo(g, giorno):
    """La stessa scadenza un mese piu' avanti."""
    primo = (g.replace(day=28) + timedelta(days=4)).replace(day=1)
    fine = (primo.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return min(primo + timedelta(days=giorno - 1), fine)


class _Prestito:
    def __init__(self, residuo, tasso, restano):
        self.residuo, self.tasso, self.restano = residuo, tasso, restano
        self.ricalcola()

    def ricalcola(self):
        self.rata = _costante(self.residuo, self.tasso, self.restano)

    def interessi(self, giorni=30):
        return _centesimi(Fraction(self.residuo * self.tasso * giorni, 3_600_000))

    def paga(self, interessi):
        dovuto = self.residuo + interessi
        pagato = dovuto if self.restano == 1 or dovuto <= self.rata else max(self.rata, interessi)
        self.residuo = dovuto - pagato
        self.restano -= 1
        return pagato

    def quante(self):
        prova = object.__new__(_Prestito)
        prova.__dict__.update(self.__dict__)
        while prova.residuo > 0:
            prova.paga(prova.interessi())
        return self.restano - prova.restano


def _controlla(capitale, tasso, rate, erogato, prima, eventi):
    if min(capitale, rate) < 1 or tasso < 0 or not erogato < prima:
        raise ValueError("prestito non valido")
    for tipo, _, *resto in eventi:
        if tipo not in {"tasso", "salta", "extra"} or (tipo == "tasso" and resto[0] < 0) \
                or (tipo == "extra" and (resto[0] < 1 or resto[1] not in {"rata", "durata"})):
            raise ValueError(f"evento non valido: {tipo}")


def piano(capitale, tasso, rate, erogato, prima, eventi=()):
    _controlla(capitale, tasso, rate, erogato, prima, eventi)
    p = _Prestito(capitale, tasso, rate)
    # chiave: la prima scadenza a cui l'evento tocca, trovata scorrendo i giorni in ordine
    in_coda = sorted(((e[1] + timedelta(days=e[0] == "tasso"), k) for k, e in enumerate(eventi)), reverse=True)
    commerciale = lambda g: g.year * 360 + g.month * 30 + min(g.day, 30)
    giorni, g, righe = commerciale(prima) - commerciale(erogato), prima, []
    while p.residuo:
        tocca = defaultdict(list)
        while in_coda and in_coda[-1][0] <= g:
            _, k = in_coda.pop()
            tocca[eventi[k][0]].append((k, eventi[k]))
        if tocca["tasso"]:
            p.tasso = tocca["tasso"][-1][1][2]
            p.ricalcola()
        interessi, prima_della_riga = p.interessi(giorni), p.residuo
        if tocca["salta"]:
            pagato = 0
            p.residuo += interessi
        else:
            pagato = p.paga(interessi)
        quota, extra = prima_della_riga - p.residuo, 0
        for _, (_, _, importo, modo) in sorted(tocca["extra"]):
            versato = min(importo, p.residuo)
            extra += versato
            p.residuo -= versato
            if not p.residuo:
                break
            if modo == "rata":
                p.ricalcola()
            else:
                p.restano = p.quante()
        righe.append((len(righe) + 1, g, pagato, interessi, quota, extra, p.residuo))
        giorni, g = 30, _mese_dopo(g, prima.day)
    return righe
