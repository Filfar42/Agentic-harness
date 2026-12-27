from datetime import date, time, timedelta

FISSI = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


def pasqua(anno):
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mese, giorno = divmod(h + m - 7 * n + 114, 31)
    return date(anno, mese, giorno + 1)


def _prezzo(t):
    if not time(8) <= t.time() < time(20):
        return 30
    if t.weekday() == 6 or (t.month, t.day) in FISSI or t.date() == pasqua(t.year) + timedelta(1):
        return 60
    return 90 if t.weekday() == 5 else 120


def _coperta(t, abbonamenti):
    for giorni, inizio, fine in abbonamenti:
        ora = t.time()
        if inizio < fine:
            if t.weekday() in giorni and inizio <= ora < fine:
                return True
        elif (t.weekday() in giorni and ora >= inizio) or ((t.weekday() - 1) % 7 in giorni and ora < fine):
            return True
    return False


def sosta(ingresso, uscita, abbonamenti=(), gratis=0, perso=False):
    ingresso, uscita = (t.replace(second=0, microsecond=0) for t in (ingresso, uscita))
    if uscita < ingresso or gratis < 0:
        raise ValueError
    giornate, notti = [], {}
    durata = (uscita - ingresso) // timedelta(minutes=1)
    for minuto in range(0, durata if durata > 15 else 0, 30):
        t = ingresso + timedelta(minutes=minuto)
        if minuto % 1440 < 30 and minuto // 1440 == len(giornate):
            giornate.append(0)
        if minuto < gratis or _coperta(t, abbonamenti):
            continue
        costo = _prezzo(t)
        if costo == 30:
            notte = (t - timedelta(hours=8)).date()
            costo = min(costo, 200 - notti.get(notte, 0))
            notti[notte] = notti.get(notte, 0) + costo
        giornate[-1] += costo
    giornate = [min(g, 1000) for g in giornate]
    totale = sum(min(sum(giornate[i:i + 7]), 4500) for i in range(0, len(giornate), 7))
    return max(totale, 2000) if perso else totale, giornate
