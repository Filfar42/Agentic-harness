import datetime
import statistics


def leggi(testo):
    fuori = []
    for r in testo.splitlines():
        if r.strip():
            quando, sensore, v = r.split(";")
            fuori.append((datetime.datetime.fromisoformat(quando), sensore, None if float(v) == -999 else float(v)))
    return fuori


def giornate(letture):
    giorni = {}
    for quando, _, v in letture:
        buone = giorni.setdefault((quando - datetime.timedelta(hours=6)).date(), [])
        if v is not None:
            buone.append(v)
    return {g: round(statistics.median(b), 1) if len(b) >= 4 else None for g, b in giorni.items()}
