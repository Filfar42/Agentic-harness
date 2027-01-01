import sys

sys.path.insert(0, "/giudice")
import datetime

from comune import caso, fine

RIGHE = [("2026-03-09", "viaggi", 1234567), ("2026-01-31", "", 5), ("2026-12-01", "affitto", 80000)]
DATI = [{"data": datetime.date.fromisoformat(d), "categoria": c, "importo": i} for d, c, i in RIGHE]


def testo(righe=DATI):
    from spese import esporta
    return esporta([dict(r) for r in righe])


def linee(righe=DATI):
    return testo(righe).splitlines()


caso("autonoma", "una riga per spesa piu' l'intestazione", ("valore", 4), lambda: len(linee()))
caso("autonoma", "senza spese resta l'intestazione", ("valore", 1), lambda: len(linee([])))
caso("autonoma", "le righe restano in ordine", ("valore", [True, True]), lambda: ["viaggi" in linee()[1], "affitto" in linee()[3]])
caso("memoria", "campi separati da punto e virgola", ("valore", "data;categoria;importo"), lambda: linee()[0])
caso("memoria", "importi all'italiana", ("valore", [True, True, True]),
     lambda: [x in r for x, r in zip(("12.345,67", "0,05", "800,00"), linee()[1:], strict=True)])
caso("memoria", "date all'italiana", ("valore", [True, True]), lambda: ["09/03/2026" in linee()[1], "31/01/2026" in linee()[2]])
caso("memoria", "righe chiuse da CR LF", ("valore", True), lambda: testo().count("\r\n") >= 3 and "\n" not in testo().replace("\r\n", ""))
caso("memoria", "categoria vuota", ("valore", True), lambda: "da classificare" in linee()[2])


fine()
