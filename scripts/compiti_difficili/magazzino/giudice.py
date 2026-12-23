import random
import sys

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine
from riferimento import Magazzino as Rif


def gioca(classe, mosse):
    """Tutte le mosse; dopo ognuna, tutto quello che si puo' guardare da fuori."""
    m, storia = classe(), []
    for nome, args in mosse:
        try:
            r = getattr(m, nome)(*args)
        except (ValueError, KeyError) as e:
            r = type(e).__name__
        visti = sorted({a[0] for n, a in mosse if n == "ordina"})
        stati = []
        for o in visti:
            try:
                stati.append(m.stato(o))
            except KeyError:
                stati.append(None)
        storia.append((nome, r, stati, [(m.disponibile(p), sorted(m.giacenza(p).items())) for p in "ABC"]))
    return storia


def prova(cat, nome, mosse, secondi=5):
    def nostro():
        from magazzino import Magazzino
        return gioca(Magazzino, mosse)
    caso(cat, f"{nome}: {mosse}", esito(lambda: gioca(Rif, mosse)), nostro, secondi=secondi)


C, O, S, X, V = "carica", "ordina", "spedisci", "annulla", "avanza"
P = {
    "lotti": [("scadenza prima", [(C, ("A", "1", 2)), (C, ("A", "2", 2, 5)), (C, ("A", "3", 2, 3)), (O, ("o", {"A": 5})), (S, ("o",))]),
              ("parita' di scadenza", [(C, ("A", "z", 1, 4)), (C, ("A", "a", 1, 4)), (O, ("o", {"A": 1})), (S, ("o",))]),
              ("ricarico tiene il posto", [(C, ("A", "1", 1)), (C, ("A", "2", 1)), (O, ("o", {"A": 1})), (S, ("o",)), (C, ("A", "1", 1)), (O, ("p", {"A": 1})), (S, ("p",))]),
              ("ricarico altra scadenza", [(C, ("A", "1", 1, 3)), (C, ("A", "1", 1, 4)), (C, ("A", "1", 1)), (O, ("o", {"A": 1})), (S, ("o",)), (C, ("A", "1", 1, 5))]),
              ("ultimo giorno", [(C, ("A", "1", 1, 2)), (V, (2,)), (C, ("A", "2", 1, 2)), (C, ("A", "3", 1, 1)), (V, (1,)), (C, ("A", "1", 1, 2))]),
              ("errori", [(C, ("A", "1", 0)), (V, (0,)), (O, ("o", {})), (O, ("o", {"A": 0})), (O, ("o", {"A": 1})), (O, ("o", {"A": 1})), (S, ("o",)), (S, ("q",)), (X, ("q",))]),
              ("spedizione ordinata", [(C, ("B", "1", 1)), (C, ("A", "9", 1)), (C, ("A", "1", 1, 9)), (O, ("o", {"B": 1, "A": 2})), (S, ("o",)), (S, ("o",)), (X, ("o",))])],
    "attese": [("tutto o niente", [(C, ("A", "1", 5)), (O, ("o", {"A": 3, "B": 1})), (O, ("p", {"A": 5}))]),
               ("priorita' ed eta'", [(O, ("o", {"A": 2})), (O, ("p", {"A": 2}, 5)), (O, ("q", {"A": 2}, 5)), (C, ("A", "1", 3)), (C, ("A", "1", 1)), (C, ("A", "1", 2))]),
               ("si salta chi non si copre", [(O, ("o", {"A": 9}, 9)), (O, ("p", {"A": 1})), (C, ("A", "1", 2))]),
               ("annullare libera", [(C, ("A", "1", 2)), (O, ("o", {"A": 2})), (O, ("p", {"A": 1})), (O, ("q", {"A": 1})), (X, ("o",)), (X, ("o",))]),
               ("annullare chi aspetta", [(O, ("o", {"A": 1}, 3)), (O, ("p", {"A": 1})), (X, ("o",)), (C, ("A", "1", 1))]),
               ("sorpasso", [(C, ("A", "1", 1)), (O, ("o", {"A": 2}, 9)), (O, ("p", {"A": 1}))])],
    "scadenze": [("rimpiazzo", [(C, ("A", "1", 2, 1)), (O, ("o", {"A": 2})), (C, ("A", "2", 2)), (V, (2,)), (S, ("o",))]),
                 ("rimpiazzo parziale", [(C, ("A", "1", 1, 1)), (C, ("A", "2", 3, 5)), (O, ("o", {"A": 2})), (V, (2,)), (S, ("o",))]),
                 ("torna in attesa e libera", [(C, ("A", "1", 1, 1)), (C, ("B", "1", 1)), (O, ("o", {"A": 1, "B": 1})), (O, ("p", {"B": 1})), (V, (2,)), (C, ("A", "2", 1)), (X, ("p",))]),
                 ("liberati per i dopo", [(C, ("A", "1", 2, 1)), (C, ("A", "2", 1)), (O, ("o", {"A": 3})), (C, ("A", "3", 1, 1)), (O, ("p", {"A": 1})), (V, (3,)), (S, ("p",))]),
                 ("conserva l'eta'", [(C, ("A", "1", 1, 1)), (O, ("o", {"A": 1})), (O, ("p", {"A": 1})), (V, (2,)), (C, ("A", "2", 1))]),
                 ("spedito non cambia", [(C, ("A", "1", 1, 1)), (O, ("o", {"A": 1})), (S, ("o",)), (V, (5,))])],
}
for cat, prove in P.items():
    for nome, mosse in prove:
        prova(cat, nome, mosse)
r = random.Random(20261223)
for i in range(400):
    mosse, oggi, n = [], 0, 0
    for _ in range(r.randint(5, 30)):
        t = r.random()
        if t < .35:
            mosse.append((C, (r.choice("ABC"), r.choice("1234"), r.randint(1, 5), r.choice([None, oggi + r.randint(0, 6), oggi + r.randint(-1, 3)]))))
        elif t < .7:
            n += 1
            mosse.append((O, (f"o{n}", {p: r.randint(1, 5) for p in r.sample("ABC", r.choice([1, 1, 2, 3]))}, r.choice([0, 0, 1, 2]))))
        elif t < .8:
            mosse.append((S, (f"o{r.randint(1, n + 1)}",)))
        elif t < .9:
            mosse.append((X, (f"o{r.randint(1, n + 1)}",)))
        else:
            g = r.randint(1, 3)
            oggi += g
            mosse.append((V, (g,)))
    prova("casuali", f"sequenza {i}", mosse)


def carico():
    from magazzino import Magazzino
    m = Magazzino()
    for i in range(20000):
        m.ordina(f"o{i}", {"B": 1 + i % 3})
    for i in range(5000):
        m.carica("A", f"L{i % 50}", 1)
    return m.disponibile("A"), m.stato("o0")


caso("prestazioni", "20000 in attesa, 5000 carichi d'altro", ("valore", (5000, "in attesa")), carico, secondi=20)
fine()
