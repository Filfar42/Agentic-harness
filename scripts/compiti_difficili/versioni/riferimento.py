import re

NUM = r"(0|[1-9][0-9]*)"
PEZZO = r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
ANTE = rf"(?:-({PEZZO}(?:\.{PEZZO})*))"
VERSIONE = re.compile(rf"{NUM}\.{NUM}\.{NUM}{ANTE}?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?")
P = r"(0|[1-9][0-9]*|[xX*])"
PARZIALE = re.compile(rf"{P}(?:\.{P}(?:\.{P}{ANTE}?)?)?")
INFINITO = (1,)


def _ante(testo):
    """Chiave di un'anteprima; chi non ce l'ha viene dopo."""
    if testo is None:
        return INFINITO
    return (0, tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in testo.split(".")))


def _leggi(v):
    m = VERSIONE.fullmatch(v)
    if not m:
        raise ValueError(f"versione non valida: {v!r}")
    return int(m[1]), int(m[2]), int(m[3]), _ante(m[4])


def confronta(a, b):
    a, b = _leggi(a), _leggi(b)
    return (a > b) - (a < b)


def _parziale(t):
    """``(parti scritte, anteprima)``."""
    m = PARZIALE.fullmatch(t)
    if not m:
        raise ValueError(f"vincolo non valido: {t!r}")
    parti = [None if p is None or p in "xX*" else int(p) for p in m.groups()[:3]]
    scritte = [p for p in parti if p is not None]
    if parti[:len(scritte)] != scritte or (m[4] and len(scritte) < 3):
        raise ValueError(f"vincolo non valido: {t!r}")
    return scritte, m[4]


def _dopo(parti):
    """Il primo numero dopo tutti quelli che cominciano cosi'."""
    parti = [*parti[:-1], parti[-1] + 1]
    return (*parti, *[0] * (3 - len(parti)), INFINITO)


def _condizione(t):
    """``(minimo compreso, massimo escluso, massimo compreso, anteprima ammessa)``."""
    op = re.match(r"(?:>=|<=|[=><^~])?", t)[0]
    parti, ante = _parziale(t[len(op):])
    base = (*parti, *[0] * (3 - len(parti)), _ante(ante))
    ammessa = tuple(parti) if ante else None
    intera = len(parti) == 3
    if not parti:
        return (None, (0, 0, 0, (0, ())), None, None) if op in ("<", ">") else (None, None, None, None)
    if op == ">=":
        return base, None, None, ammessa
    if op == "<":
        return None, base, None, ammessa
    if op == ">":
        return ((*base, 1) if intera else _dopo(parti)), None, None, ammessa
    if op == "<=":
        return (None, None, base, ammessa) if intera else (None, _dopo(parti), None, ammessa)
    if op == "~":
        return base, _dopo(parti[:2]), None, ammessa
    if op == "^":
        k = next((i for i, p in enumerate(parti) if p), len(parti) - 1)
        return base, _dopo(parti[:k + 1]), None, ammessa
    return (base, None, base, ammessa) if intera else (base, _dopo(parti), None, ammessa)


def _alternative(vincolo):
    fuori = []
    for alt in vincolo.split("||"):
        pezzi = alt.split()
        if "-" in pezzi:
            if len(pezzi) != 3 or pezzi[1] != "-":
                raise ValueError(f"intervallo non valido: {alt!r}")
            _parziale(pezzi[0]), _parziale(pezzi[2])
            pezzi = [">=" + pezzi[0], "<=" + pezzi[2]]
        fuori.append([_condizione(p) for p in pezzi or ["*"]])
    return fuori


def _va_bene(v, alternative):
    for condizioni in alternative:
        if v[3] != INFINITO and v[:3] not in [c[3] for c in condizioni]:
            continue
        if all((da is None or v >= da) and (a is None or v < a) and (fino is None or v <= fino) for da, a, fino, _ in condizioni):
            return True
    return False


def soddisfa(versione, vincolo):
    v, alternative = _leggi(versione), _alternative(vincolo)
    return _va_bene(v, alternative)


def risolvi(pacchetti, richieste):
    letti = {n: sorted(((_leggi(v), v, {d: _alternative(c) for d, c in dip.items()}) for v, dip in vs.items()), key=lambda x: x[0], reverse=True)
             for n, vs in pacchetti.items()}
    chieste = {n: _alternative(c) for n, c in richieste.items()}
    nomi = sorted(letti)
    if set(chieste) - set(nomi):
        return None
    scelta = {}

    def raggiunti():
        visti, coda = set(), list(chieste)
        while coda:
            n = coda.pop()
            if n not in visti:
                visti.add(n)
                coda += scelta[n][2]
        return visti

    def prova(i):
        """Decide i nomi in ordine alfabetico: la prima scelta che arriva in fondo e' la migliore."""
        if i == len(nomi):
            return raggiunti() == {n for n, x in scelta.items() if x}
        n = nomi[i]
        vincoli = [x[2][n] for x in scelta.values() if x and n in x[2]] + ([chieste[n]] if n in chieste else [])
        for x in ([] if vincoli else [None]) + letti[n]:
            if x:
                if not all(_va_bene(x[0], v) for v in vincoli) or any(d not in letti for d in x[2]):
                    continue
                if any(d in scelta and (not scelta[d] or not _va_bene(scelta[d][0], v)) for d, v in x[2].items()):
                    continue
                if n in x[2] and not _va_bene(x[0], x[2][n]):
                    continue
            scelta[n] = x
            if prova(i + 1):
                return True
            del scelta[n]
        return False

    return {n: x[1] for n, x in scelta.items() if x} if prova(0) else None
