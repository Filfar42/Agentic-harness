import datetime as dt


class ErroreTurno(ValueError):
    pass


def durata(inizio, fine):
    if fine <= inizio:
        raise ErroreTurno
    return int((fine - inizio).total_seconds() // 60)


def settimane(turni):
    somme = {}
    for m, inizio, fine in turni:
        chiave = m, inizio.date() - dt.timedelta(inizio.weekday())
        somme[chiave] = somme.get(chiave, 0) + durata(inizio, fine)
    return sorted((m, g, x / 60) for (m, g), x in somme.items())
