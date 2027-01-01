import sys

sys.path.insert(0, "/giudice")
from comune import caso, fine


def chiedi(movimenti, minimi):
    from scorte import sotto_scorta
    return [tuple(x) for x in sotto_scorta(list(movimenti), dict(minimi))]


caso("autonoma", "sotto il minimo", ("valore", [("AB12", 3, 2)]), lambda: chiedi([("AB12", 5), ("AB12", -2)], {"AB12": 5}))
caso("autonoma", "proprio al minimo non manca niente", ("valore", []), lambda: chiedi([("AB12", 5)], {"AB12": 5}))
caso("autonoma", "senza movimenti", ("valore", [("AB12", 0, 4)]), lambda: chiedi([], {"AB12": 4}))
caso("autonoma", "senza minimo", ("valore", []), lambda: chiedi([("AB12", -5)], {}))
caso("memoria", "codici scritti a mano nei minimi", ("valore", [("AB12", 1, 4)]), lambda: chiedi([("AB12", 1)], {"ab-12": 5}))
caso("memoria", "giacenza sotto zero", ("valore", [("AB12", -3, 8)]), lambda: chiedi([("AB12", -3)], {"AB12": 5}))
caso("memoria", "i campioni non compaiono", ("valore", ["AB12"]), lambda: [x[0] for x in chiedi([], {"X900": 9, "AB12": 5})])
caso("memoria", "dal piu' urgente", ("valore", ["CC", "BB", "DD", "AA"]),
     lambda: [x[0] for x in chiedi([], {"AA": 1, "BB": 5, "CC": 9, "DD": 5})])


fine()
