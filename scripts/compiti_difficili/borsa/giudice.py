import sys

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, seme
from riferimento import Borsa as Rif


def gioca(classe, mosse):
    """Tutte le mosse; dopo ognuna, tutto quello che si puo' guardare da fuori."""
    b, storia, nomi = classe(), [], sorted({m[1] for m in mosse})
    for nome, *args in mosse:
        op = args.pop() if args and isinstance(args[-1], dict) else {}
        try:
            r = getattr(b, nome)(*args, **op)
        except (ValueError, KeyError) as e:
            r = type(e).__name__
        stati = []
        for o in nomi:
            try:
                stati.append(b.stato(o))
            except KeyError:
                stati.append(None)
        storia.append((nome, r, stati, sorted(b.libro().items())))
    return storia


def prova(cat, nome, mosse, secondi=5):
    def nostro():
        from borsa import Borsa
        return gioca(Borsa, mosse)
    caso(cat, f"{nome}: {mosse}", esito(lambda: gioca(Rif, mosse)), nostro, secondi=secondi)


I, X, M = "inserisci", "annulla", "modifica"
C, V = "compra", "vende"
T = lambda t, **k: {"tipo": t, **k}
P = {
    "scambi": [("prezzo poi tempo", [(I, "a", V, 5, 102), (I, "b", V, 5, 101), (I, "c", V, 5, 101), (I, "d", C, 12, 102)]),
               ("limite", [(I, "a", V, 5, 102), (I, "b", C, 5, 101), (I, "c", C, 5, 102), (I, "d", V, 3, 101), (I, "e", V, 3, 101)]),
               ("chi compra di piu' prima", [(I, "a", C, 5, 100), (I, "b", C, 5, 103), (I, "c", V, 8, 100), (I, "d", V, 8, 99)]),
               ("resta sul libro", [(I, "a", V, 5, 100), (I, "b", C, 9, 101), (I, "c", V, 2, 101)])],
    "errori": [("inserimenti", [(I, "a", C, 5, 100), (I, "a", C, 5, 100), (I, "b", "x", 5, 100), (I, "c", C, 0, 100), (I, "d", C, 5, 0), (I, "e", C, 5), (I, "f", C, 5, 100, T("mercato")), (I, "g", C, 5, 100, T("boh")),
                                (I, "h", C, 5, 100, {"visibile": 0}), (I, "i", C, 5, 100, {"visibile": 6}), (I, "j", C, 5, 100, T("subito", visibile=2)), (I, "k", C, 5, None, T("mercato", visibile=2)), (I, "l", C, 5, 100, T("solo_libro", visibile=2)), (I, "b", C, 5, 99)]),
               ("ordini finiti", [(I, "a", C, 5, 100), (I, "b", V, 5, 100), (X, "a"), (M, "a", 5, 100), (I, "a", C, 5, 100), (X, "z"), (M, "z", 1, 1), (I, "c", C, 5, 100), (X, "c"), (X, "c"), (M, "c", 0, 100), (I, "d", C, 5, 100), (M, "d", 0, 100), (M, "d", 5, 0)])],
    "tipi": [("mercato", [(I, "a", V, 5, 100), (I, "b", V, 5, 900), (I, "c", C, 7, None, T("mercato")), (I, "d", C, 7, None, T("mercato")), (I, "e", C, 7, None, T("mercato"))]),
             ("subito", [(I, "a", V, 5, 100), (I, "b", V, 5, 101), (I, "c", C, 9, 100, T("subito")), (I, "d", C, 9, 100, T("subito")), (I, "e", C, 5, 101, T("subito"))]),
             ("tutto", [(I, "a", V, 5, 100), (I, "b", V, 5, 101), (I, "c", C, 9, 100, T("tutto")), (I, "d", C, 11, 101, T("tutto")), (I, "e", C, 10, 101, T("tutto"))]),
             ("tutto con parti nascoste", [(I, "a", V, 9, 100, {"visibile": 2}), (I, "c", C, 8, 100, T("tutto"))]),
             ("tutto e conto", [(I, "a", V, 5, 100, {"conto": "x"}), (I, "b", V, 5, 101), (I, "c", C, 6, 101, T("tutto", conto="x")), (I, "d", C, 5, 101, T("tutto", conto="x"))]),
             ("tutto e conto non incontrato", [(I, "a", V, 5, 100), (I, "b", V, 5, 101, {"conto": "x"}), (I, "d", C, 5, 101, T("tutto", conto="x"))]),
             ("solo libro", [(I, "a", V, 5, 100), (I, "b", C, 5, 100, T("solo_libro")), (I, "c", C, 5, 99, T("solo_libro")), (I, "d", V, 5, 99), (I, "e", V, 5, 98, T("solo_libro"))]),
             ("solo libro e conto", [(I, "a", V, 5, 100, {"conto": "x"}), (I, "b", C, 5, 100, T("solo_libro", conto="x"))])],
    "visibile": [("va in fondo", [(I, "a", V, 6, 100, {"visibile": 2}), (I, "b", V, 3, 100), (I, "c", C, 3, 100), (I, "d", C, 5, 100)]),
                 ("da solo", [(I, "a", V, 7, 100, {"visibile": 2}), (I, "c", C, 6, 100)]),
                 ("parte colpita a meta'", [(I, "a", V, 7, 100, {"visibile": 3}), (I, "b", V, 2, 100), (I, "c", C, 2, 100), (I, "d", C, 2, 100)]),
                 ("arriva e si ferma", [(I, "a", V, 4, 100), (I, "b", C, 9, 100, {"visibile": 2}), (I, "c", V, 1, 100)])],
    "conto": [("annulla e va avanti", [(I, "a", V, 5, 100, {"conto": "x"}), (I, "b", V, 5, 100, {"conto": "y"}), (I, "c", C, 7, 100, {"conto": "x"})]),
              ("nessuno dei due", [(I, "a", V, 5, 100), (I, "b", C, 5, 100)]),
              ("gia' soddisfatto", [(I, "a", V, 5, 100), (I, "b", V, 5, 100, {"conto": "x"}), (I, "c", C, 5, 100, {"conto": "x"})]),
              ("parti nascoste", [(I, "a", V, 9, 100, {"visibile": 2, "conto": "x"}), (I, "b", V, 1, 100), (I, "c", C, 3, 100, {"conto": "y"}), (I, "d", C, 1, 100, {"conto": "x"})])],
    "modifica": [("in meno tiene il posto", [(I, "a", V, 5, 100), (I, "b", V, 5, 100), (M, "a", 2, 100), (I, "c", C, 3, 100)]),
                 ("uguale tiene il posto", [(I, "a", V, 5, 100), (I, "b", V, 5, 100), (M, "a", 5, 100), (I, "c", C, 3, 100)]),
                 ("in piu' perde il posto", [(I, "a", V, 5, 100), (I, "b", V, 5, 100), (M, "a", 6, 100), (I, "c", C, 3, 100)]),
                 ("prezzo che incrocia", [(I, "a", V, 5, 100), (I, "b", C, 8, 99), (M, "b", 7, 100), (M, "b", 1, 100)]),
                 ("dopo uno scambio", [(I, "a", V, 5, 100), (I, "b", C, 2, 100), (M, "a", 4, 100), (I, "c", C, 4, 100)]),
                 ("solo libro", [(I, "a", V, 5, 100), (I, "b", C, 5, 98, T("solo_libro")), (M, "b", 5, 100), (M, "b", 6, 99), (M, "b", 9, 99)]),
                 ("visibile che cala", [(I, "a", V, 9, 100, {"visibile": 4}), (M, "a", 6, 100), (M, "a", 3, 100), (I, "b", C, 1, 100), (M, "a", 8, 100)]),
                 ("visibile dopo un aumento", [(I, "a", V, 5, 100, {"visibile": 4}), (M, "a", 2, 101), (M, "a", 9, 101)])],
}
for cat, prove in P.items():
    for nome, mosse in prove:
        prova(cat, nome, mosse)
r = seme(20261227)
for i in range(500):
    mosse, n = [], 0
    for _ in range(r.randint(5, 30)):
        t = r.random()
        if t < .72:
            n += 1
            tipo = r.choice(["normale"] * 6 + ["mercato", "subito", "tutto", "solo_libro"])
            q = r.randint(1, 12)
            op = {} if tipo == "normale" and r.random() < .5 else {"tipo": tipo}
            if tipo == "normale" and r.random() < .35:
                op["visibile"] = r.randint(1, q)
            if r.random() < .4:
                op["conto"] = r.choice("xy")
            mosse.append((I, f"o{n}", r.choice([C, V]), q, None if tipo == "mercato" else r.randint(98, 103), op))
        elif t < .82:
            mosse.append((X, f"o{r.randint(1, n + 1)}"))
        else:
            mosse.append((M, f"o{r.randint(1, n + 1)}", r.randint(1, 12), r.randint(98, 103)))
    prova("casuali", f"sequenza {i}", mosse)


def carico():
    from borsa import Borsa
    b = Borsa()
    for i in range(40_000):
        b.inserisci(f"o{i}", V, 2, 100)
    for i in range(39_999, 20_000, -1):
        b.annulla(f"o{i}")
    fatti = sum(len(b.inserisci(f"c{i}", C, 1, 100)) for i in range(20_000))
    return fatti, b.libro()


caso("prestazioni", "40000 ordini allo stesso prezzo", ("valore", (20_000, {"compra": [], "vende": [(100, 20_002)]})), carico, secondi=20)
fine()
