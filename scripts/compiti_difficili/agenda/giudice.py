import sys
from datetime import date as G
from datetime import datetime as D
from datetime import time as H
from datetime import timedelta

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, seme
from riferimento import Agenda as Rif


def gioca(classe, mosse, domande):
    """Le mosse con il loro esito, poi le domande."""
    a, storia = classe(), []
    for nome, args, *op in [*mosse, *domande]:
        try:
            r = getattr(a, nome)(*args, **(op[0] if op else {}))
        except (ValueError, KeyError) as e:
            r = type(e).__name__
        storia.append((nome, args, r))
    return storia


def prova(cat, nome, mosse, domande=None, secondi=5):
    da, a = D(2026, 3, 1), D(2026, 5, 10)
    domande = domande or [("eventi", (da, a)), ("eventi", (D(2026, 3, 9, 9, 30), D(2026, 3, 16, 9, 30))), ("conflitti", (da, a)), ("liberi", (D(2026, 3, 8, 12), D(2026, 3, 18, 11)) + (45, H(9), H(17, 30)))]

    def nostro():
        from agenda import Agenda
        return gioca(Agenda, mosse, domande)
    caso(cat, f"{nome}: {mosse}", esito(lambda: gioca(Rif, mosse, domande)), nostro, secondi=secondi)


A, S, C, Q = "aggiungi", "sposta", "cancella", "da_qui"
L9 = D(2026, 3, 2, 9)      # lunedi'
sett = {"ogni": "settimana"}


def g(giorno, mese=3):
    return G(2026, mese, giorno)


P = {
    "ripetizioni": [("singolo", [(A, ("a", L9, 60))]), ("giorno", [(A, ("a", L9, 60), {"ogni": "giorno"})]), ("ogni tre giorni", [(A, ("a", L9, 60), {"ogni": "giorno", "passo": 3, "volte": 5})]), ("settimana", [(A, ("a", L9, 60), sett)]),
                    ("due settimane e piu' giorni", [(A, ("a", D(2026, 3, 4, 9), 60), {**sett, "passo": 2, "giorni": {0, 2, 6}})]), ("giorni prima dell'inizio e volte", [(A, ("a", D(2026, 3, 4, 9), 60), {**sett, "giorni": {0, 2}, "volte": 4})]),
                    ("inizio di domenica", [(A, ("a", D(2026, 3, 1, 9), 60), {**sett, "passo": 2, "giorni": {6, 0}})]), ("mese", [(A, ("a", D(2026, 1, 15, 9), 60), {"ogni": "mese"})]), ("mese che manca", [(A, ("a", D(2026, 1, 31, 9), 60), {"ogni": "mese", "volte": 3})]),
                    ("mese che manca, uno si' e uno no", [(A, ("a", D(2025, 12, 31, 9), 60), {"ogni": "mese", "passo": 2, "volte": 4}), (A, ("b", D(2025, 10, 30, 9), 60), {"ogni": "mese", "passo": 5, "volte": 2})]), ("fino", [(A, ("a", L9, 60), {**sett, "fino": g(23)})]), ("fino in mezzo", [(A, ("a", L9, 60), {**sett, "fino": g(22)})]),
                    ("fino al primo giorno", [(A, ("a", L9, 60), {**sett, "fino": g(2)})]), ("una volta", [(A, ("a", L9, 60), {**sett, "volte": 1})]), ("a cavallo di mezzanotte", [(A, ("a", D(2026, 3, 2, 23), 180), {"ogni": "giorno"})]), ("piu' lungo della ripetizione", [(A, ("a", L9, 3000), {"ogni": "giorno", "volte": 12})])],
    "errori": [("aggiungi", [(A, ("a", L9, 60)), (A, ("a", L9, 60)), (A, ("b", L9, 0)), *[(A, ("b", L9, 60), op) for op in ({"passo": 2}, {"volte": 1}, {"fino": g(3)}, {"giorni": {0}}, {"ogni": "anno"}, {"ogni": "giorno", "passo": 0}, {"ogni": "giorno", "volte": 0}, {"ogni": "giorno", "volte": 2, "fino": g(9)}, {"ogni": "giorno", "fino": g(1)},
                             {"ogni": "giorno", "giorni": {0}}, {**sett, "giorni": set()}, {**sett, "giorni": {1}}, {**sett, "giorni": {0, 7}}, {**sett, "giorni": {0, -1}}, {"passo": 1})]]),
               ("volte che non ci sono", [(A, ("a", L9, 60), {**sett, "volte": 3}), *[(op, ("a", d, *resto)) for d in (g(3), g(23), G(2026, 2, 23)) for op, resto in ((S, (L9,)), (C, ()), (Q, ("n", H(9))))], (S, ("z", g(2), L9)), (C, ("z",)), (C, ("z", g(2))), (Q, ("z", g(2), "n", H(9)))]),
               ("cancellata", [(A, ("a", L9, 60), sett), (C, ("a", g(9))), (C, ("a", g(9))), (S, ("a", g(9), L9)), (Q, ("a", g(9), "n", H(9))), (S, ("a", g(9), L9, 0)), (S, ("a", g(16), L9, 0)), (Q, ("a", g(16), "a", H(9))), (Q, ("a", g(9), "a", H(9)))]),
               ("nome occupato", [(A, ("a", L9, 60)), (C, ("a", g(2))), (A, ("a", L9, 60)), (C, ("a",)), (A, ("a", L9, 60))]), ("periodi", [(A, ("a", L9, 60))], [("eventi", (L9, L9)), ("conflitti", (L9, L9)), ("liberi", (L9, L9, 5, H(9), H(10))), ("liberi", (L9, D(2026, 3, 3), 5, H(10), H(10))), ("eventi", (L9, D(2026, 3, 1)))])],
    "spostamenti": [("semplice", [(A, ("a", L9, 60), sett), (S, ("a", g(9), D(2026, 3, 10, 15)))]), ("di nuovo, col giorno d'origine", [(A, ("a", L9, 60), sett), (S, ("a", g(9), D(2026, 3, 10, 15), 90)), (S, ("a", g(10), L9)), (S, ("a", g(9), D(2026, 3, 11, 8)))]),
                    ("sul giorno di un'altra", [(A, ("a", L9, 60), sett), (S, ("a", g(9), D(2026, 3, 16, 9, 30))), (C, ("a", g(16)))]), ("lontano", [(A, ("a", D(2025, 1, 6, 9), 60), sett), (S, ("a", G(2025, 1, 13), D(2026, 3, 12, 9))), (S, ("a", g(9), D(2027, 1, 1)))]),
                    ("spostata e cancellata", [(A, ("a", L9, 60), {**sett, "volte": 3}), (S, ("a", g(9), D(2026, 3, 10, 15))), (C, ("a", g(9)))]), ("cancellata conta", [(A, ("a", L9, 60), {**sett, "volte": 3}), (C, ("a", g(2)))])],
    "da_qui": [("semplice", [(A, ("a", L9, 60), sett), (Q, ("a", g(16), "b", H(14)))]), ("dal primo giorno", [(A, ("a", L9, 60), sett), (Q, ("a", g(2), "b", H(14))), (C, ("a",)), (A, ("a", L9, 60))]), ("volte che restano", [(A, ("a", L9, 60), {**sett, "volte": 5}), (C, ("a", g(9))), (Q, ("a", g(23), "b", H(14))), (C, ("b", g(30))), (S, ("b", G(2026, 4, 6), L9))]),
               ("spostate e cancellate passano", [(A, ("a", L9, 60), sett), (S, ("a", g(9), D(2026, 3, 9, 11))), (S, ("a", g(23), D(2026, 3, 24, 11), 15)), (C, ("a", g(30))), (Q, ("a", g(16), "b", H(14))), (S, ("b", g(23), D(2026, 3, 25, 11)))]),
               ("due settimane tengono il passo", [(A, ("a", D(2026, 3, 4, 9), 60), {**sett, "passo": 2, "giorni": {0, 2, 4}}), (Q, ("a", g(16), "b", H(14)))]), ("mese del 31", [(A, ("a", D(2025, 12, 31, 9), 60), {"ogni": "mese", "volte": 4}), (Q, ("a", G(2026, 1, 31), "b", H(14)))]),
               ("due volte", [(A, ("a", L9, 60), {**sett, "fino": g(30)}), (Q, ("a", g(9), "b", H(14))), (Q, ("b", g(23), "c", H(16))), (Q, ("b", g(23), "d", H(16))), (S, ("b", g(2), L9))]), ("singolo", [(A, ("a", L9, 60)), (Q, ("a", g(3), "b", H(8))), (Q, ("a", g(2), "b", H(8)))]),
               ("dal giorno di una spostata", [(A, ("a", L9, 60), sett), (S, ("a", g(9), D(2026, 3, 11, 9), 30)), (Q, ("a", g(9), "b", H(14))), (S, ("b", g(9), D(2026, 3, 12, 9)))])],
    "conflitti": [("semplice", [(A, ("b", L9, 60)), (A, ("a", D(2026, 3, 2, 9, 30), 60)), (A, ("c", D(2026, 3, 2, 10, 30), 60))]), ("uno dentro l'altro", [(A, ("a", L9, 300)), (A, ("b", D(2026, 3, 2, 10), 30)), (A, ("c", D(2026, 3, 2, 12), 30))]), ("stesso impegno", [(A, ("a", L9, 2000), {"ogni": "giorno", "volte": 4})]),
                  ("uguali", [(A, ("b", L9, 60)), (A, ("a", L9, 60)), (A, ("c", L9, 60))]),
                  ("la parte in comune fuori dal periodo", [(A, ("a", L9, 180)), (A, ("b", D(2026, 3, 2, 10), 30))], [("conflitti", (D(2026, 3, 2, 10, 45), D(2026, 3, 3))), ("conflitti", (D(2026, 3, 2, 10, 15), D(2026, 3, 3))), ("conflitti", (D(2026, 3, 2, 10, 30), D(2026, 3, 3))), ("conflitti", (D(2026, 3, 2), D(2026, 3, 2, 10))), ("conflitti", (D(2026, 3, 1), D(2026, 3, 2, 10, 1)))])],
    "liberi": [("ore e giorni", [(A, ("a", D(2026, 3, 2, 8), 90)), (A, ("b", D(2026, 3, 3, 16, 30), 120)), (A, ("c", D(2026, 3, 4, 0), 1440)), (A, ("d", D(2026, 3, 5, 9), 60)), (A, ("e", D(2026, 3, 5, 9, 30), 60)), (A, ("f", D(2026, 3, 5, 9, 45), 5))],
                [("liberi", (D(2026, 3, 1), D(2026, 3, 10), m, H(9), H(17))) for m in (1, 30, 390, 450, 480, 481, 0)] + [("liberi", (D(2026, 3, 2, 12), D(2026, 3, 3, 11, 30), 30, H(9), H(17))), ("liberi", (D(2026, 3, 6, 18), D(2026, 3, 9, 9), 1, H(9), H(17)))]),
               ("attaccati", [(A, ("a", D(2026, 3, 2, 9), 60)), (A, ("b", D(2026, 3, 2, 10), 60)), (A, ("c", D(2026, 3, 2, 16), 60))], [("liberi", (D(2026, 3, 2), D(2026, 3, 3), 10, H(9), H(17)))])],
}
for cat, prove in P.items():
    for args in prove:
        prova(cat, *args)
r = seme(20261227)
for i in range(600):
    mosse, origini = [], []
    for k in range(r.randint(1, 4)):
        t = D(*r.choice([(2026, 1), (2026, 3), (2026, 3), (2025, 12)]), r.choice([1, 2, 9, 30, 31, r.randint(1, 31)]), r.randint(7, 23), r.choice([0, 0, 30]))
        ogni = r.choice([None, "giorno", "settimana", "settimana", "mese"])
        op = {"ogni": ogni} if ogni else {}
        if ogni:
            if r.random() < .5:
                op["passo"] = r.randint(1, 4)
            x = r.random()
            if x < .4:
                op["volte"] = r.randint(1, 8)
            elif x < .6:
                op["fino"] = (t + timedelta(days=r.randint(0, 60))).date()
            if ogni == "settimana" and r.random() < .6:
                op["giorni"] = {t.weekday(), *r.sample(range(7), 2)}
        mosse.append((A, (f"i{k}", t, r.choice([30, 60, 90, 600, 2000])), op))
        sola = Rif()
        sola.aggiungi(*mosse[-1][1], **op)
        origini += [(f"i{k}", e[0].date()) for e in sola.eventi(D(2025, 1, 1), D(2026, 6, 1))[:12]]
    for k in range(r.randint(0, 8)):
        nome, d = r.choice(origini)
        if r.random() < .3:
            nome = r.choice(["n0", "n1", "n2"])
        if r.random() < .1:
            d += timedelta(days=1)
        x = r.random()
        dove = D.combine(d, H(r.randint(8, 18), r.choice([0, 15, 30]))) + timedelta(days=r.choice([0, 0, 1, 7, -3]))
        mosse.append((S, (nome, d, dove) + ((r.choice([15, 45, 120]),) if r.random() < .5 else ())) if x < .45 else (C, (nome, d)) if x < .7 else (Q, (nome, d, f"n{k % 3}", H(r.randint(8, 18)))))
    prova("casuali", f"agenda {i}", mosse)


def carico():
    from agenda import Agenda
    a = Agenda()
    for i in range(300):
        a.aggiungi(f"s{i}", D(2006, 1, 2, 8, i % 60), 30, ogni=("giorno", "settimana", "mese")[i % 3])
    return [len(a.eventi(D(2026, 3, 2 + k), D(2026, 3, 9 + k))) for k in range(5)]


vero = Rif()
for i in range(300):
    vero.aggiungi(f"s{i}", D(2006, 1, 2, 8, i % 60), 30, ogni=("giorno", "settimana", "mese")[i % 3])
caso("prestazioni", "300 serie da vent'anni, 5 settimane", ("valore", [len(vero.eventi(D(2026, 3, 2 + k), D(2026, 3, 9 + k))) for k in range(5)]), carico, secondi=15)
fine()
