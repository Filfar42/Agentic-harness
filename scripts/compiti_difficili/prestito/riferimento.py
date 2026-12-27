import calendar
from datetime import date

ANNO = 10_000 * 360     # il tasso e' in centesimi di punto, i giorni in trecentosessantesimi


def _tondo(sopra, sotto):
    return (2 * sopra + sotto) // (2 * sotto)


def _rata(residuo, tasso, n):
    if tasso == 0:
        return _tondo(residuo, n)
    q = 120_000
    su = (q + tasso) ** n
    return _tondo(residuo * tasso * su, q * (su - q ** n))


def _scadenza(prima, k):
    mesi = prima.year * 12 + prima.month - 1 + k
    anno, mese = mesi // 12, mesi % 12 + 1
    return date(anno, mese, min(prima.day, calendar.monthrange(anno, mese)[1]))


def _quota(residuo, interessi, rata, restano):
    """Quanto capitale si rimborsa in una riga pagata."""
    if restano == 1 or residuo + interessi <= rata:
        return residuo
    return max(0, rata - interessi)


def _quante(residuo, tasso, rata, restano):
    """Quante rate servono se non succede altro."""
    n = 0
    while residuo:
        interessi = _tondo(residuo * tasso * 30, ANNO)
        residuo -= _quota(residuo, interessi, rata, restano - n)
        n += 1
    return n


def piano(capitale, tasso, rate, erogato, prima, eventi=()):
    if capitale < 1 or rate < 1 or tasso < 0 or prima <= erogato:
        raise ValueError
    for e in eventi:
        if e[0] == "tasso":
            giusto = e[2] >= 0
        elif e[0] == "extra":
            giusto = e[2] >= 1 and e[3] in ("rata", "durata")
        else:
            giusto = e[0] == "salta"
        if not giusto:
            raise ValueError
    tassi = sorted((e for e in eventi if e[0] == "tasso"), key=lambda e: e[1])
    altri = [e for e in eventi if e[0] != "tasso"]
    giorni = 360 * (prima.year - erogato.year) + 30 * (prima.month - erogato.month) + min(prima.day, 30) - min(erogato.day, 30)
    residuo, restano, rata, righe = capitale, rate, _rata(capitale, tasso, rate), []
    while residuo:
        g = _scadenza(prima, len(righe))
        nuovi = [e for e in tassi if e[1] < g]
        if nuovi:
            tasso = nuovi[-1][2]
            tassi = tassi[len(nuovi):]
            rata = _rata(residuo, tasso, restano)
        qui = [e for e in altri if e[1] <= g]
        altri = [e for e in altri if e[1] > g]
        interessi = _tondo(residuo * tasso * giorni, ANNO)
        giorni = 30
        if any(e[0] == "salta" for e in qui):
            pagato, quota = 0, -interessi
        else:
            quota = _quota(residuo, interessi, rata, restano)
            pagato = quota + interessi
            restano -= 1
        residuo -= quota
        extra = 0
        for e in qui:
            if e[0] == "extra" and residuo:
                versato = min(e[2], residuo)
                extra += versato
                residuo -= versato
                if residuo and e[3] == "rata":
                    rata = _rata(residuo, tasso, restano)
                elif residuo:
                    restano = _quante(residuo, tasso, rata, restano)
        righe.append((len(righe) + 1, g, pagato, interessi, quota, extra, residuo))
    return righe
