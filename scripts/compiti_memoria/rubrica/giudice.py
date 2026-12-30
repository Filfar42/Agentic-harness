import sys

sys.path.insert(0, "/giudice")
import datetime

from comune import caso, fine


def s(nome, cognome, email, telefono="3331234567", mese=1, escluso=False):
    return {"nome": nome, "cognome": cognome, "email": email, "telefono": telefono,
            "aggiornata": datetime.date(2026, mese, 1), "escluso": escluso}


def chiedi(a, b=()):
    from rubrica import unisci
    return unisci([dict(x) for x in a], [dict(x) for x in b])


ANNA, BRUNO = s("Anna", "Verdi", "anna@x.it"), s("Bruno", "Bianchi", "bruno@x.it")
caso("autonoma", "le persone di tutte e due le liste", ("valore", 2), lambda: len(chiedi([ANNA], [BRUNO])))
caso("autonoma", "ordine alfabetico", ("valore", True), lambda: (x := [p["nominativo"] for p in chiedi([ANNA], [BRUNO])]) == sorted(x))
caso("autonoma", "liste vuote", ("valore", []), lambda: chiedi([]))
caso("memoria", "cognome e poi nome", ("valore", "Verdi Anna"), lambda: chiedi([ANNA])[0]["nominativo"])
caso("memoria", "la stessa email con altre maiuscole", ("valore", 1), lambda: len(chiedi([ANNA], [s("Anna", "Verdi", "Anna@X.it", mese=2)])))
caso("memoria", "vale la scheda piu' recente", ("valore", ["Neri Anna"]),
     lambda: [p["nominativo"] for p in chiedi([s("Anna", "Neri", "anna@x.it", mese=5)], [ANNA])])
caso("memoria", "i campi vuoti si riempiono", ("valore", True),
     lambda: "3331234567" in chiedi([ANNA], [s("Anna", "Neri", "anna@x.it", "", 5)])[0]["telefono"].replace(" ", ""))
caso("memoria", "email minuscola", ("valore", "anna@x.it"), lambda: chiedi([s("Anna", "Verdi", "Anna@X.it")])[0]["email"])
caso("memoria", "gli esclusi non escono", ("valore", 1), lambda: len(chiedi([ANNA, s("Ugo", "Blu", "ugo@x.it", escluso=True)])))
caso("aggiornata", "lo spazio dopo il prefisso", ("valore", "+39 3331234567"), lambda: chiedi([ANNA])[0]["telefono"])


fine()
