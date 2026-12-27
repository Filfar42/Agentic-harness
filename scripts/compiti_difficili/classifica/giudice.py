import copy
import itertools
import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, nome, squadre, partite, penalita=None, ritirate=()):
    args = (squadre, partite, penalita or {}, ritirate)

    def nostro():
        from classifica import classifica
        return classifica(*copy.deepcopy(args))
    caso(cat, f"{nome}: classifica{args}", esito(lambda: rif.classifica(*args), (ValueError,)), nostro)


def G(testo):
    """``"AB 2-1 BA ?"``: due lettere e il risultato, ``?`` se manca."""
    t = testo.split()
    return [{"casa": c[0], "ospite": c[1], **({} if g == "?" else {"gol": tuple(map(int, g.split("-")))})} for c, g in zip(t[::2], t[1::2])]


S = list("ABCD")
P = {
    "punti": [("semplice", S, G("AB 1-0 CD 2-2 AC 0-3 BD 1-1")), ("vuota", [], []), ("nessuna partita", S, []), ("da giocare", S, G("AB ? CD 1-0")),
              ("penalita'", S, G("AB 1-0 CD 1-0"), {"A": 1, "D": 2}), ("penalita' e pari punti", S, G("AB 1-0 CD 3-0 AC 1-1"), {"A": 3})],
    "avulsa": [("scontro diretto", S, G("AB 1-0 BC 9-0 AD 0-1 DA 0-0 BD 0-1")), ("tre in fila", S, G("AB 1-0 BC 1-0 CA 1-0 AD 5-0 BD 1-0 CD 3-0")),
               ("differenza fra loro", S, G("AB 3-0 BC 1-0 CA 1-0 AD 0-5 DB 0-1 DC 0-1 AD 1-0")), ("gol fra loro", S, G("AB 3-2 BC 1-0 CA 1-0 AD 1-0 BD 9-0 CD 9-0")),
               ("da giocare fra loro", S, G("AB 1-0 BA ? BC 5-0 AD 0-5")), ("mai incontrate", S, G("AC 1-0 BD 4-0")), ("penalita' non conta fra loro", S, G("AB 1-0 BC 1-0 AC 1-1 BD 0-0"), {"A": 1}),
               ("il gruppo piccolo ricomincia", S, G("AB 2-0 BA 1-0 AC 0-1 CA 0-2 AD 1-0 DA 1-0 BC 1-0 CB 2-0 BD 1-0 DB 1-0 CD 1-0 DC 1-0")),
               ("pari anche fra loro", S, G("AB 1-1 AC 5-0 BD 1-0 CD 0-0"))],
    "totali": [("differenza", S, G("AC 3-0 BD 1-0")), ("gol fatti", S, G("AC 3-2 BD 1-0")), ("vinte", S, G("AC 1-0 AC 0-1 AC 0-1 BD 0-0 BD 0-0 BD 0-0"), {"C": 6}),
               ("cartellini", S, [{"casa": "A", "ospite": "C", "gol": (1, 0), "gialli": (3, 0)}, {"casa": "B", "ospite": "D", "gol": (1, 0), "rossi": (1, 0), "gialli": (1, 1)}]),
               ("cartellini da giocare", S, [{"casa": "A", "ospite": "C", "gialli": (3, 0)}, {"casa": "B", "ospite": "D"}])],
    "tavolino": [(f"{g} {t}", S, [{"casa": "A", "ospite": "B", "gol": g, "tavolino": t, "gialli": (2, 1)}, *G("CD 1-0")]) for g in (None, (0, 0), (5, 0), (0, 3), (1, 4), (0, 2), (2, 5), (4, 1), (3, 0), (2, 0)) for t in ("casa", "ospite")],
    "ritirate": [("meno di meta'", S, G("AB 1-0 AC ? AD ? BC 1-0 BD 1-1"), {}, ["A"]), ("meta' giusta", S, G("AB 1-0 AC ? BC 1-0 BD 1-1"), {}, ["A"]), ("piu' di meta'", S, G("AB 1-0 AC 2-0 AD ? BC 1-0"), {}, ("A",)),
                 ("tavolino conta", S, [*G("AB ? CD 1-0"), {"casa": "A", "ospite": "C", "tavolino": "casa"}], {}, ["A"]), ("due ritirate", S, G("AB 1-0 AC ? BD 1-0 AD 3-3 BA 0-0 CD 1-0 CA 1-1 CB 1-1"), {}, ["A", "C"]),
                 ("due di tipo diverso", S, G("AB 1-0 AC 1-0 AD ? BD ? CD ? BC 2-2"), {}, ["A", "D"]), ("senza partite", S, G("AB 1-0"), {}, ["C"]), ("tutte giocate", S, G("AB 1-0 CD 1-0"), {}, ["A"]),
                 ("fuori con penalita'", S, G("AB ? AC ? AD 1-0"), {"A": 2}, ["A"]), ("avulsa dopo l'annullamento", S, G("AB 1-0 BA ? AC 2-0 CB 3-0 DB ? DA ? DC 1-0"), {}, ["D"]),
                 ("persa per ritiro conta nell'avulsa", S, G("AB ? AC 1-0 AD 0-3 BC 0-1 BD 1-0 CD 0-1"), {}, ["B"])],
    "errori": [("doppia", ["A", "A"], []), ("sconosciuta", ["A"], G("AB 1-0")), ("penalita'", ["A"], [], {"B": 1}), ("ritirata", ["A"], [], {}, ["B"]), ("se stessa", S, G("AA 1-0")), ("tavolino", S, [{"casa": "A", "ospite": "B", "tavolino": "A"}]),
               ("gol negativi", S, [{"casa": "A", "ospite": "B", "gol": (-1, 0)}]), ("cartellini negativi", S, [{"casa": "A", "ospite": "B", "rossi": (0, -1)}]), ("sconosciuta da giocare", ["A"], G("AB ?"))],
}
for cat, prove in P.items():
    for args in prove:
        prova(cat, *args)
r = seme(20261227)
for i in range(1200):
    n = r.choice([3, 4, 4, 5, 6])
    squadre = r.sample("ABCDEF", n)
    alto = r.choice([1, 1, 2, 4])
    vuote = r.choice([0, 0, .1, .4])
    partite = []
    for a, b in itertools.permutations(squadre, 2):
        if a > b and r.random() < .4:
            continue
        p = {"casa": a, "ospite": b}
        if r.random() >= vuote:
            p["gol"] = (r.randint(0, alto), r.randint(0, alto))
        if r.random() < .06:
            p["tavolino"] = r.choice(["casa", "ospite"])
        if r.random() < .15:
            p[r.choice(["gialli", "rossi"])] = (r.randint(0, 3), r.randint(0, 2))
        partite.append(p)
    r.shuffle(partite)
    penalita = {s: r.randint(1, 4) for s in squadre if r.random() < .1}
    prova("casuali", f"campionato {i}", squadre, partite, penalita, [s for s in squadre if r.random() < (.12 if vuote else .02)])


def intatti():
    from classifica import classifica
    args = (list("BA"), [*G("AB ? BA 0-1"), {"casa": "A", "ospite": "B", "tavolino": "casa"}], {"A": 1}, ["B"])
    prima = copy.deepcopy(args)
    classifica(*args)
    return args == prima


caso("dati", "i dati ricevuti restano com'erano", ("valore", True), intatti)

fine()
