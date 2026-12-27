"""Tutto in minuti da una mezzanotte di lunedi': le fasce diventano intervalli di una settimana."""
from collections import defaultdict
from datetime import datetime, timedelta

LUNEDI = datetime(1900, 1, 1)
SETTIMANA = 7 * 1440


def _pasquetta(anno):
    """Il lunedi' dopo la domenica dopo il plenilunio di primavera (tavole gregoriane)."""
    secolo = anno // 100
    epatta = (15 + (3 * secolo + 3) // 4 - (8 * secolo + 13) // 25 + 19 * (anno % 19)) % 30
    if epatta == 29 or (epatta == 28 and anno % 19 > 10):
        epatta -= 1
    plenilunio = datetime(anno, 3, 21) + timedelta(days=epatta)
    # se il plenilunio e' di domenica, Pasqua e' quella dopo
    return plenilunio + timedelta(days=(6 - plenilunio.weekday()) % 7 or 7) + timedelta(days=1)


def _festivo(giorno):
    if giorno.strftime("%d/%m") in "01/01 06/01 25/04 01/05 02/06 15/08 01/11 08/12 25/12 26/12".split():
        return True
    return giorno == _pasquetta(giorno.year)


def _fasce(abbonamenti):
    fuori = []
    for giorni, inizio, fine in abbonamenti:
        da = inizio.hour * 60 + inizio.minute + inizio.second / 60 + inizio.microsecond / 6e7
        a = fine.hour * 60 + fine.minute + fine.second / 60 + fine.microsecond / 6e7
        fuori += [(g * 1440 + da, g * 1440 + (a if a > da else a + 1440)) for g in giorni]
    return fuori


def sosta(ingresso, uscita, abbonamenti=(), gratis=0, perso=False):
    da, a = ((t - LUNEDI) // timedelta(minutes=1) for t in (ingresso, uscita))
    if a < da or gratis < 0:
        raise ValueError("sosta non valida")
    minimo = 2000 if perso else 0
    if a - da <= 15:
        return minimo, []
    fasce, festivi = _fasce(abbonamenti), {}
    notti, giornate = defaultdict(int), defaultdict(int)
    for t in range(da, a, 30):
        giornata = (t - da) // 1440
        giornate[giornata] += 0
        nella_settimana = t % SETTIMANA
        if t - da < gratis or any(x <= nella_settimana + k < y for x, y in fasce for k in (0, SETTIMANA)):
            continue
        giorno, minuto = divmod(t, 1440)
        if 480 <= minuto < 1200:
            if giorno not in festivi:
                festivi[giorno] = _festivo(LUNEDI + timedelta(days=giorno))
            giornate[giornata] += 60 if festivi[giorno] or giorno % 7 == 6 else 90 if giorno % 7 == 5 else 120
        else:
            notte = giorno - (minuto < 480)
            prima = min(notti[notte], 200)
            notti[notte] += 30
            giornate[giornata] += min(notti[notte], 200) - prima
    importi = [min(giornate[g], 1000) for g in sorted(giornate)]
    settimane = defaultdict(int)
    for i, importo in enumerate(importi):
        settimane[i // 7] += importo
    return max(minimo, sum(min(s, 4500) for s in settimane.values())), importi
