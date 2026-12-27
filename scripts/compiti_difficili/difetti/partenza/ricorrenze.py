"""Scadenze, giorni lavorativi e turni. Le regole sono in REGOLE.md."""

import re
from calendar import monthrange
from datetime import date, datetime, time, timedelta

UN_GIORNO = timedelta(days=1)
FESTE = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


def pasqua(anno):
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e = divmod(b, 4)
    f = 1
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mese, giorno = divmod(h + m - 7 * n + 114, 31)
    return date(anno, mese, giorno + 1)


def festivo(giorno, patrono=None):
    if giorno.weekday() == 6 or (giorno.month, giorno.day) in FESTE:
        return True
    if (giorno.month, giorno.day) == (10, 4):
        return True
    if patrono is not None and (giorno.month, giorno.day) == tuple(patrono):
        return True
    return giorno == pasqua(giorno.year) + UN_GIORNO


def lavorativo(giorno, sabato=False, patrono=None):
    if festivo(giorno):
        return False
    return sabato or giorno.weekday() != 5


def aggiungi_lavorativi(giorno, n, **opzioni):
    passo = UN_GIORNO if n > 0 else -UN_GIORNO
    mancano = abs(n)
    while mancano:
        giorno += passo
        if lavorativo(giorno, **opzioni):
            mancano -= 1
    return giorno


def conta_lavorativi(da, a, **opzioni):
    if a < da:
        return -conta_lavorativi(a, da)
    return sum(lavorativo(da + timedelta(days=i), **opzioni) for i in range((a - da).days + 1))


def aggiungi_mesi(giorno, n):
    anno, mese = divmod(giorno.year * 12 + giorno.month - 1 + n, 12)
    mese += 1
    return date(anno, mese, min(giorno.day, monthrange(anno, mese)[1]))


def settimana(giorno):
    iso = giorno.isocalendar()
    return giorno.year, iso[1]


def ennesimo(anno, mese, giorno_settimana, n):
    if n == 0:
        raise ValueError("n non puo' essere 0")
    ultimo = monthrange(anno, mese)[1]
    if n > 0:
        primo = date(anno, mese, 1)
        numero = 1 + (giorno_settimana - primo.weekday()) % 7 + 7 * (n - 1)
    else:
        fine = date(anno, mese, ultimo)
        numero = ultimo - (fine.weekday() - giorno_settimana) % 7 + 7 * (n + 1)
    return date(anno, mese, numero) if numero <= ultimo else None


def _grezze(regola):
    """Le date della regola senza limiti, in ordine."""
    inizio, ogni, passo = regola["inizio"], regola["ogni"], regola.get("passo", 1)
    if passo < 1:
        raise ValueError("passo")
    if ogni == "giorno":
        k = 0
        while True:
            yield inizio + timedelta(days=k * passo)
            k += 1
    elif ogni == "settimana":
        giorni = sorted(set(regola.get("giorni") or [inizio.weekday()]))
        lunedi = inizio
        while True:
            for g in sorted((g - inizio.weekday()) % 7 for g in giorni):
                giorno = lunedi + timedelta(days=g)
                if giorno >= inizio:
                    yield giorno
            lunedi += timedelta(weeks=passo)
    elif ogni in ("mese", "anno"):
        giorno = inizio
        while True:
            yield giorno
            giorno = aggiungi_mesi(giorno, passo * (12 if ogni == "anno" else 1))
    else:
        raise ValueError("ogni")


def espandi(regola, da, a):
    modo = regola.get("se_festivo", "tieni")
    if modo not in ("tieni", "togli", "dopo", "prima"):
        raise ValueError("se_festivo")
    fino, volte = regola.get("fino"), regola.get("volte")
    salta = set(regola.get("salta", ()))
    # Uno spostamento puo' portare dentro l'intervallo una data che ne e' fuori.
    margine = timedelta(days=1)
    trovate = set()
    for k, giorno in enumerate(g for g in _grezze(regola) if g not in salta):
        if giorno > a + margine:
            break
        if fino is not None and giorno > fino:
            break
        if volte is not None and k >= volte:
            break
        if giorno in salta:
            continue
        if festivo(giorno):
            if modo == "togli":
                continue
            if modo == "dopo":
                giorno = aggiungi_lavorativi(giorno, 1)
            elif modo == "prima":
                giorno = aggiungi_lavorativi(giorno, -1)
        if da <= giorno <= a:
            trovate.add(giorno)
    return sorted(trovate)


def unisci(intervalli):
    fusi = []
    for inizio, fine in sorted(intervalli):
        if fine <= inizio:
            continue
        if fusi and inizio < fusi[-1][1]:
            fusi[-1] = (fusi[-1][0], fine)
        else:
            fusi.append((inizio, fine))
    return fusi


def sottrai(intervalli, tolti):
    tolti = unisci(tolti)
    resto = []
    for inizio, fine in unisci(intervalli):
        for via, torna in tolti:
            if torna <= inizio or via >= fine:
                continue
            if via > inizio:
                resto.append((inizio, via))
            inizio = max(torna, fine) if via > inizio else torna
            if inizio >= fine:
                break
        if inizio < fine:
            resto.append((inizio, fine))
    return resto


def liberi(da, a, occupati, minimo=timedelta(0)):
    return [(i, f) for i, f in sottrai([(da, a)], occupati) if f - i > minimo]


def dividi_per_giorno(inizio, fine):
    pezzi = []
    while inizio < fine:
        mezzanotte = datetime.combine(inizio.date() + UN_GIORNO, time())
        taglio = min(mezzanotte, fine)
        pezzi.append((inizio.date(), (taglio - inizio).total_seconds() / 3600))
        inizio = taglio
    return pezzi


_DURATA = re.compile(r"(-?)(?:([0-9]+):([0-9]{1,2})|(?:([0-9]+(?:\.[0-9]+)?)h)?(?:([0-9]+)m)?)")


def leggi_durata(testo):
    m = _DURATA.fullmatch(testo.strip().lower())
    if not m or not any(m.groups()[1:]):
        raise ValueError(testo)
    segno, ore, minuti, h, mm = m.groups()
    return timedelta(hours=float(segno + (ore or h or "0")), minutes=int(minuti or mm or 0))


def scrivi_durata(durata):
    secondi = abs(durata).total_seconds()
    minuti = round(secondi / 60)
    segno = "-" if durata < timedelta(0) else ""
    return f"{segno}{minuti // 60}:{minuti % 60:02d}"


def arrotonda(orario, minuti):
    mezzanotte = datetime.combine(orario.date(), time())
    passo = timedelta(minutes=minuti)
    multipli = (orario - mezzanotte + passo / 2) // passo
    return mezzanotte + multipli * passo
