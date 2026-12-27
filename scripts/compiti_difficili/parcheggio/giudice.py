import sys
from datetime import datetime as D
from datetime import time as H
from datetime import timedelta

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, a, b, *args, secondi=5, **op):
    if isinstance(b, int):
        b = a + timedelta(minutes=b)

    def nostro():
        from parcheggio import sosta
        return sosta(a, b, *args, **op)
    caso(cat, f"sosta({a}, {b}, {args}, {op})", esito(lambda: rif.sosta(a, b, *args, **op), (ValueError,)), nostro, secondi=secondi)


MAR, SAB, DOM = D(2026, 3, 10, 10), D(2026, 3, 14, 10), D(2026, 3, 15, 10)
for m in (0, 1, 15, 16, 30, 31, 60, 61, 240, 241, 600, 1440, 1441, 1455, 2880):
    for t in (MAR, SAB, DOM):
        prova("durate", t, m)
prova("durate", MAR, D(2026, 3, 10, 9, 59))
prova("durate", MAR.replace(second=50), D(2026, 3, 10, 10, 0, 10))
prova("durate", MAR.replace(second=50), D(2026, 3, 10, 9, 59, 59))
prova("durate", MAR.replace(second=1), D(2026, 3, 10, 10, 15, 59))
prova("durate", MAR.replace(second=59), D(2026, 3, 10, 10, 16, 0))
prova("durate", MAR.replace(microsecond=5), D(2026, 3, 10, 10, 30, 0, 9))
for h, m in ((7, 30), (7, 45), (8, 0), (19, 30), (19, 45), (20, 0), (23, 50), (0, 0), (2, 10)):
    for g in (13, 14, 15, 16):
        for minuti in (30, 60, 200, 500, 800):
            prova("fasce", D(2026, 3, g, h, m), minuti)
for g in ("1/1", "6/1", "25/4", "1/5", "2/6", "15/8", "1/11", "8/12", "25/12", "26/12", "24/12", "2/11", "31/12", "7/1"):
    d, m = map(int, g.split("/"))
    for anno in (2025, 2026, 2027):
        prova("festivi", D(anno, m, d, 11), 90)
for anno in [*range(2019, 2045), 1954, 1981, 2049, 2076, 2100, 1900, 2000]:
    for k in (0, 1, 2):
        g = rif.pasqua(anno) + timedelta(days=k)
        prova("pasqua", D(g.year, g.month, g.day, 11), 60)
for gratis in (0, 1, 29, 30, 31, 60, 90, 2000, -1):
    prova("gratis", MAR, 100, (), gratis)
    prova("gratis", D(2026, 3, 10, 19, 0), 900, (), gratis)
A = [[({1}, H(9), H(11))], [({1}, H(10), H(10, 30))], [({1}, H(10, 1), H(10, 30))], [({0, 1, 2, 3, 4}, H(20), H(8))], [({0}, H(20), H(8))], [({1}, H(22), H(2)), ({2}, H(3), H(5))], [({1}, H(0), H(0))], [({1}, H(12), H(12))], [({6}, H(18), H(9))], [(set(), H(9), H(11))], [({1}, H(23), H(0))], [({2}, H(0), H(8))]]
for ab in A:
    for t in (MAR, D(2026, 3, 9, 21, 15), D(2026, 3, 10, 23, 0), D(2026, 3, 15, 23, 30), D(2026, 3, 11, 1, 0)):
        prova("abbonamenti", t, 900, ab)
        prova("abbonamenti", t, 3000, ab)
for t in (D(2026, 3, 10, 20), D(2026, 3, 10, 23), D(2026, 3, 11, 1), D(2026, 3, 11, 5), D(2026, 3, 10, 19, 45), D(2026, 3, 11, 3, 40)):
    for m in (150, 180, 200, 210, 240, 720, 1500, 3000):
        prova("tetto_notte", t, m)
        prova("tetto_notte", t, m, [({1}, H(20), H(21, 30))])
for giorni in (1, 2, 5, 6, 7, 8, 13, 14, 15, 22):
    for t in (MAR, D(2026, 12, 22, 21, 20), D(2026, 3, 28, 3)):
        prova("settimane", t, giorni * 1440)
        prova("settimane", t, giorni * 1440 + 100)
for m in (0, 10, 100, 1000, 4000):
    prova("perso", MAR, m, perso=True)
prova("perso", MAR, 100, [({1}, H(0), H(0))], perso=True)
r = seme(20261227)
for i in range(1000):
    t = D(r.choice([2025, 2026, 2027]), r.choice([1, 4, 4, 5, 6, 8, 12, 12, r.randint(1, 12)]), r.randint(1, 28), r.randint(0, 23), r.choice([0, 0, 15, 30, r.randint(0, 59)]))
    m = r.choice([r.randint(0, 60), r.randint(0, 1500), r.randint(0, 1500), r.randint(1000, 30_000)])
    ab = [(set(r.sample(range(7), r.randint(1, 5))), H(r.randint(0, 23), r.choice([0, 0, 30, 10])), H(r.randint(0, 23), r.choice([0, 0, 30, 10]))) for _ in range(r.choice([0, 0, 0, 1, 2]))]
    prova("casuali", t, m, ab, r.choice([0, 0, 0, 30, 45, 120]), r.random() < .05)
prova("prestazioni", MAR, 365 * 1440, [({1, 2}, H(20), H(9))], secondi=15)
fine()
