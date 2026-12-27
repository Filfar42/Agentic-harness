import copy
import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, nome, righe, promozioni=(), buono=0):
    args = (righe, promozioni, buono)

    def nostro():
        from cassa import scontrino
        return scontrino(*copy.deepcopy(args))
    caso(cat, f"{nome}: scontrino{args}", esito(lambda: rif.scontrino(*args), (ValueError,)), nostro)


def R(testo):
    """``"a/x 250x2 4"``: codice, categoria, prezzo, quantita', IVA."""
    fuori = []
    for r in testo.split(","):
        c, p, iva = r.split()
        fuori.append({"codice": c.split("/")[0], "categoria": c.split("/")[1], "prezzo": int(p.split("x")[0]), "quantita": int(p.split("x")[1]), "iva": int(iva)})
    return fuori


def perc(n, c=None, **k):
    return {"tipo": "percento", "categoria": c, "percento": n, **k}


def quan(a, b, c=None):
    return {"tipo": "quantita", "categoria": c, "prendi": a, "paga": b}


def ins(p, *codici):
    return {"tipo": "insieme", "codici": list(codici), "prezzo": p}


def sog(m, s):
    return {"tipo": "soglia", "minimo": m, "sconto": s}


B = R("a/x 250x2 4,b/x 199x1 22,c/y 1000x1 10,d/y 333x3 22")
P = {
    "conti": [("niente", []), ("semplice", B), ("buono", B, [], 500), ("buono grande", B, [], 9999), ("buono esatto", R("a/x 100x1 4"), [], 100), ("iva zero", R("a/x 99x1 0,b/x 105x1 10")), ("iva a meta'", R("a/x 1x1 100,b/x 3x1 100")), ("prezzo zero", R("a/x 0x2 22"), [sog(0, 50)])],
    "percento": [("tutti", B, [perc(15)]), ("categoria", B, [perc(15, "x")]), ("mezzo centesimo", R("a/x 5x1 4,b/x 15x1 4,c/x 25x1 4"), [perc(10)]), ("cento", B, [perc(100)]), ("zero impegna", B, [perc(0), perc(50)]), ("due di fila", B, [perc(10), perc(10)]),
                 ("cumulabile", B, [perc(10), perc(10, cumulabile=True)]), ("cumulabile prima", B, [perc(10, cumulabile=True), perc(10)]), ("cumulabile falso", B, [perc(10), perc(10, cumulabile=False)]), ("due cumulabili", B, [perc(33, cumulabile=True), perc(33, "x", cumulabile=True)])],
    "quantita": [("tre per due", B, [quan(3, 2)]), ("categoria", B, [quan(3, 2, "x")]), ("avanza il meno caro", R("a/x 100x1 4,b/x 300x1 4,c/x 200x1 4,d/x 50x1 4"), [quan(3, 2)]), ("due gruppi", R("a/x 100x2 4,b/x 300x2 4,c/x 200x2 4"), [quan(3, 1)]), ("gli avanzi restano liberi", R("a/x 100x4 4"), [quan(3, 2), perc(50)]),
                 ("parita'", R("a/x 100x1 4,b/x 100x1 22,c/x 100x1 10"), [quan(3, 2)]), ("pochi pezzi", R("a/x 100x2 4"), [quan(3, 2), perc(50)]), ("paga zero", R("a/x 100x5 4"), [quan(2, 0)]), ("dopo un percento cumulabile", R("a/x 200x1 4,b/y 150x1 4,c/y 150x1 4"), [perc(50, "x", cumulabile=True), quan(3, 2)])],
    "insieme": [("uno", B, [ins(1000, "a", "c")]), ("piu' volte", B, [ins(500, "a", "d")]), ("codice ripetuto", B, [ins(500, "d", "d")]), ("ripetuto di troppo", B, [ins(500, "a", "a", "a")]), ("non conviene", B, [ins(449, "a", "b"), perc(50)]), ("conviene di uno", B, [ins(448, "a", "b"), perc(50)]),
                ("prezzo zero", B, [ins(0, "a", "b")]), ("resti uguali", R("a/x 100x1 4,b/x 100x1 4,c/x 100x1 4"), [ins(200, "c", "b", "a")]), ("resti", R("a/x 101x1 4,b/x 57x1 4,c/x 33x1 4"), [ins(100, "c", "a", "b")]), ("prezzi diversi", R("a/x 100x1 4,a/x 300x1 4,b/x 50x1 4,b/x 60x1 4"), [ins(140, "a", "b")]),
                ("prima caro poi no", R("a/x 300x1 4,a/x 100x1 4,a/x 300x1 4,b/x 50x3 4"), [ins(200, "a", "b"), perc(50)]), ("pezzo gia' preso", B, [perc(10, "x"), ins(100, "a", "d")])],
    "soglia": [("raggiunta", B, [sog(1000, 100)]), ("esatta", R("a/x 500x2 4"), [sog(1000, 1)]), ("mancata", R("a/x 500x2 4"), [sog(1001, 100)]), ("la migliore", B, [sog(100, 300), sog(1000, 200), sog(99999, 900)]), ("piu' del totale", R("a/x 70x2 4,b/x 1x1 22"), [sog(0, 500)]), ("dopo le altre", B, [sog(2600, 100), perc(10)]),
               ("resti", R("a/x 100x3 4"), [sog(0, 100)]), ("un centesimo", R("a/x 1x1 4,b/x 99x1 4,c/x 99x1 4"), [sog(0, 1)]), ("pezzi a zero", R("a/x 100x3 4,b/x 10x1 4"), [quan(3, 1, "x"), sog(0, 7)])],
    "errori": [("prezzo", R("a/x -1x1 4")), ("quantita'", R("a/x 1x0 4")), ("iva", R("a/x 1x1 -4")), ("buono", B, [], -1), ("percento", B, [perc(101)]), ("percento negativo", B, [perc(-1)]), ("paga", B, [quan(2, 2)]), ("paga negativo", B, [quan(2, -1)]), ("codici", B, [ins(5)]), ("insieme negativo", B, [ins(-5, "a")]),
               ("minimo", B, [sog(-1, 5)]), ("sconto", B, [sog(5, -1)]), ("tipo", B, [{"tipo": "regalo"}]), ("errore in fondo", B, [perc(10), {"tipo": "boh"}])],
}
for cat, prove in P.items():
    for args in prove:
        prova(cat, *args)
r = seme(20261227)
for i in range(1500):
    righe = [{"codice": r.choice("abcde"), "categoria": r.choice("xyz"), "prezzo": r.choice([r.randint(1, 50), r.randint(50, 2000), 100, 199]), "quantita": r.choice([1, 1, 2, 3, 5]), "iva": r.choice([4, 5, 10, 22])} for _ in range(r.randint(1, 6))]
    promo = []
    for _ in range(r.randint(0, 5)):
        c = r.choice([None, "x", "y", "z"])
        promo.append(r.choice([lambda: perc(r.choice([5, 10, 15, 33, 50]), c, **r.choice([{}, {"cumulabile": True}])), lambda: quan(*r.choice([(3, 2), (2, 1), (4, 2), (5, 3)]), c),
                               lambda: ins(r.choice([10, 150, 500, 1000]), *r.choices("abcde", k=r.choice([1, 2, 2, 3]))), lambda: sog(r.choice([0, 500, 1500, 3000]), r.choice([7, 100, 333, 1000]))])())
    prova("casuali", f"scontrino {i}", righe, promo, r.choice([0, 0, 50, 1000, 5000]))


def intatti():
    from cassa import scontrino
    args = (copy.deepcopy(B), [perc(10), ins(5, "a"), sog(0, 9)], 10)
    prima = copy.deepcopy(args)
    scontrino(*args)
    return args == prima


caso("dati", "i dati ricevuti restano com'erano", ("valore", True), intatti)
fine()
