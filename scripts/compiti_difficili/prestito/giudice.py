import sys
from datetime import date as G
from datetime import timedelta

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, *args, secondi=5):
    def nostro():
        from prestito import piano
        return piano(*args)

    def racconta(atteso, avuto):
        if not isinstance(avuto, list):
            return f"piano{args}", repr(atteso), repr(avuto)
        i = next((i for i, (x, y) in enumerate(zip(atteso, avuto)) if x != y), min(len(atteso), len(avuto)))
        return f"piano{args}, riga {i + 1}", repr(atteso[i:i + 2]), repr(avuto[i:i + 2])
    atteso = esito(lambda: rif.piano(*args), (ValueError,))
    caso(cat, f"piano{args}", atteso, nostro, secondi=secondi, racconta=racconta if atteso[0] == "valore" else None)


E, P = G(2026, 1, 10), G(2026, 2, 10)
for args in [(100_000, 1200, 12), (100_000, 0, 12), (100_000, 0, 7), (100_001, 0, 2), (1, 500, 12), (5, 0, 12), (3, 0, 2), (12_000_000, 385, 240), (100_000, 450, 1), (99_999, 1, 24), (100_000, 120_000, 6), (100_000, 2499, 60), (10, 1200, 3), (150, 400, 3)]:
    prova("piani", *args, E, P)
for a, b in [(G(2026, 1, 31), G(2026, 2, 28)), (G(2026, 1, 1), G(2026, 1, 31)), (G(2026, 1, 30), G(2026, 1, 31)), (G(2025, 12, 31), G(2026, 1, 31)), (G(2026, 1, 15), G(2026, 1, 16)), (G(2025, 6, 20), G(2026, 3, 5)), (G(2023, 1, 1), G(2026, 1, 1)), (G(2028, 1, 10), G(2028, 2, 29)), (G(2027, 11, 5), G(2027, 11, 30)), (G(2026, 2, 28), G(2026, 3, 31)), (G(2015, 1, 1), G(2026, 1, 1))]:
    for tasso in (0, 600, 1200):
        prova("scadenze", 100_000, tasso, 14, a, b)
T = lambda g, n: ("tasso", g, n)
S = lambda g: ("salta", g)
X = lambda g, n, m: ("extra", g, n, m)
M = lambda m, g=10: G(2026, m, g)
EV = {
    "tasso": [[T(M(4), 2400)], [T(M(4, 9), 2400)], [T(M(4, 11), 2400)], [T(M(4), 0)], [T(G(2025, 1, 1), 2400)], [T(E, 2400)], [T(M(4, 20), 600), T(M(4, 15), 2400)], [T(M(4, 15), 600), T(M(4, 15), 2400)], [T(M(4), 2400), T(M(6), 300)], [T(G(2030, 1, 1), 1)], [T(M(12), 9900)], [T(G(2027, 1, 9), 9900)], [T(M(4), 1200)]],
    "salta": [[S(M(4))], [S(M(4, 11))], [S(M(4, 9))], [S(M(4, 1)), S(M(4, 5))], [S(M(4)), S(M(5))], [S(G(2020, 1, 1))], [S(G(2027, 1, 10))], [S(G(2027, 1, 11))], [S(M(2)), S(G(2027, 2, 5))]],
    "extra": [[X(M(4), n, m)] for m in ("rata", "durata") for n in (1, 5_000, 20_000, 60_000, 74_000, 500_000)] + [[X(M(4), 9_000, a), X(M(4, 2), 7_000, b)] for a in ("rata", "durata") for b in ("rata", "durata")] + [[X(G(2027, 1, 10), 100, "rata")], [X(G(2027, 1, 1), 100, "durata")], [X(M(12), 100, "durata")], [X(E, 30_000, "durata")]],
    "insieme": [[X(M(4), 20_000, "durata"), T(M(6), 2400)], [X(M(4), 20_000, "durata"), S(M(6))], [X(M(4), 20_000, "durata"), X(M(6), 10_000, "rata")], [X(M(4), 20_000, "rata"), X(M(6), 10_000, "durata")], [S(M(4)), X(M(4), 10_000, "rata")], [X(M(4), 10_000, "durata"), S(M(4))], [T(M(4, 5), 2400), S(M(4))],
                [T(M(4, 5), 2400), X(M(4), 10_000, "durata")], [S(M(4)), T(M(4), 2400)], [S(M(2)), S(M(3)), S(M(4)), X(M(5), 1_000, "durata")], [S(G(2027, 1, 10)), X(G(2027, 1, 10), 500, "rata")], [S(G(2027, 1, 10)), T(G(2027, 1, 15), 9900)], [S(G(2027, 1, 10)), X(G(2027, 1, 10), 500, "durata")], [X(M(4), 500_000, "durata"), S(M(4))], [T(M(4), 0), X(M(6), 20_000, "durata")]],
}
for cat, elenco in EV.items():
    for ev in elenco:
        prova(cat, 100_000, 1200, 12, E, P, ev)
        prova(cat, 77_777, 333, 12, E, P, ev)
prova("insieme", 100_000, 9000, 360, G(2020, 1, 1), P, [S(M(5)), X(M(6), 100, "durata"), X(M(7), 100, "rata")])
for args in [(0, 1, 1, E, P), (1, -1, 1, E, P), (1, 1, 0, E, P), (1, 1, 1, P, P), (1, 1, 1, P, E), (9, 1, 9, E, P, [T(E, -1)]), (9, 1, 9, E, P, [X(E, 0, "rata")]), (9, 1, 9, E, P, [X(E, 5, "boh")]), (9, 1, 9, E, P, [("pausa", E)]), (9, 1, 9, E, P, [S(E), ("boh", G(2050, 1, 1), 1)])]:
    prova("errori", *args)
r = seme(20261227)
for i in range(1000):
    a = G(2025, 1, 1) + timedelta(days=r.randint(0, 800))
    b = r.choice([a + timedelta(days=r.randint(1, 45)), a + timedelta(days=r.randint(1, 45)), (a.replace(day=1) + timedelta(days=62)).replace(day=1) - timedelta(days=1), a + timedelta(days=r.randint(1, 900))])
    n = r.choice([1, 2, 6, 12, 24, 36])
    ev = []
    for _ in range(r.choice([0, 1, 2, 3, 5])):
        g = b + timedelta(days=r.choice([r.randint(-40, 31 * n + 60), r.randint(0, 100)]))
        ev.append(r.choice([lambda: T(g, r.choice([0, 250, 900, 3000])), lambda: S(g), lambda: X(g, r.choice([1, 500, 5_000, 50_000]), r.choice(["rata", "durata"]))])())
    prova("casuali", r.choice([r.randint(1, 500), r.randint(1_000, 200_000), r.randint(1_000, 200_000)]), r.choice([0, 1, 375, 600, 1200, 2500, 12_000]), n, a, b, ev)
prova("prestazioni", 25_000_000, 417, 480, E, P, [X(M(1 + k), 10_000, "durata") for k in range(2, 11)], secondi=20)
fine()
