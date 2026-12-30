import datetime as dt


class ErroreTurno(ValueError):
    pass


def durata(inizio, fine):
    if fine <= inizio:
        raise ErroreTurno("il turno finisce prima di cominciare")
    return int((fine - inizio).total_seconds() // 60)


def settimane(turni):
    somme = {}
    for matricola, inizio, fine in turni:
        g = inizio.date()
        chiave = str(matricola).zfill(5), g - dt.timedelta((g.weekday() + 1) % 7)
        somme[chiave] = somme.get(chiave, 0) + durata(inizio, fine)
    return [(m, g, f"{x // 60}:{x % 60:02}") for (m, g), x in sorted(somme.items())]
