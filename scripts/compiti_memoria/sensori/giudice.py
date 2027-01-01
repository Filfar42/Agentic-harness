import sys

sys.path.insert(0, "/giudice")
import datetime

from comune import caso, fine

G = datetime.date(2026, 2, 3)


def letture(valori, ora=10, sensore="S1", giorno=G):
    return [(datetime.datetime.combine(giorno, datetime.time(ora, i)), sensore, v) for i, v in enumerate(valori)]


def chiedi(x):
    from sensori import giornate
    return giornate(list(x))


CINQUE = [20.0, 20.0, 20.0, 20.0, 20.0]
caso("autonoma", "valori tutti uguali", ("valore", {G: 20.0}), lambda: chiedi(letture(CINQUE)))
caso("autonoma", "due giornate", ("valore", 2), lambda: len(chiedi(letture(CINQUE) + letture(CINQUE, giorno=datetime.date(2026, 2, 9)))))
caso("autonoma", "le letture mancate non contano nel valore", ("valore", 20.0), lambda: chiedi(letture([*CINQUE, None]))[G])
caso("autonoma", "nessuna lettura", ("valore", {}), lambda: chiedi([]))
caso("memoria", "mediana e non media", ("valore", 20.0), lambda: chiedi(letture([*CINQUE, 900.0]))[G])
caso("memoria", "la notte appartiene al giorno prima", ("valore", [datetime.date(2026, 2, 2)]), lambda: list(chiedi(letture(CINQUE, ora=5))))
caso("memoria", "le 6 aprono la giornata", ("valore", [G]), lambda: list(chiedi(letture(CINQUE, ora=6))))
caso("memoria", "un decimale", ("valore", 20.3), lambda: chiedi(letture([20.26] * 5))[G])
caso("memoria", "meno di 4 letture buone", ("valore", None), lambda: chiedi(letture([20.0, 20.0, 20.0, None]))[G])
caso("aggiornata", "S3 riparato conta", ("valore", 30.0), lambda: chiedi(letture(CINQUE[:3]) + letture([30.0] * 4, ora=11, sensore="S3"))[G])


fine()
