import datetime


def leggi(testo):
    righe = [r.split(";") for r in testo.splitlines() if r.strip()]
    return [(datetime.datetime.fromisoformat(q), s, None if v == "-999" else float(v)) for q, s, v in righe]


def giornate(letture):
    giorni = {}
    for quando, _, v in letture:
        giorni.setdefault(quando.date(), []).extend([v] if v is not None else [])
    return {g: sum(b) / len(b) if b else None for g, b in giorni.items()}
