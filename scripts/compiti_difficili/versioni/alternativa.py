"""Le condizioni sono funzioni; la scelta cresce dalle richieste e si tiene la migliore."""
import functools
import string

ALFA = set(string.ascii_letters + string.digits + "-")
OPERATORI = (">=", "<=", ">", "<", "=", "^", "~")


def _numero(t):
    if not t or not set(t) <= set(string.digits) or (t[0] == "0" and t != "0"):
        raise ValueError(f"numero non valido: {t!r}")
    return int(t)


def _pezzi(t, anteprima):
    fuori = []
    for p in t.split("."):
        if not p or not set(p) <= ALFA:
            raise ValueError(f"pezzo non valido: {p!r}")
        fuori.append(_numero(p) if anteprima and set(p) <= set(string.digits) else p)
    return fuori


def _spezza(v):
    """``([X, Y, Z], anteprima o None)``."""
    resto, piu, build = v.partition("+")
    if piu:
        _pezzi(build, False)
    numeri, meno, ante = resto.partition("-")
    parti = [_numero(p) for p in numeri.split(".")]
    if len(parti) != 3:
        raise ValueError(f"versione non valida: {v!r}")
    return parti, _pezzi(ante, True) if meno else None


def _ordine(a, b):
    (na, pa), (nb, pb) = a, b
    if na != nb:
        return 1 if na > nb else -1
    if pa is None or pb is None:
        return (pa is None) - (pb is None)
    for x, y in zip(pa, pb):
        if x != y:
            if isinstance(x, int) != isinstance(y, int):
                return -1 if isinstance(x, int) else 1
            return 1 if x > y else -1
    return (len(pa) > len(pb)) - (len(pa) < len(pb))


def confronta(a, b):
    return _ordine(_spezza(a), _spezza(b))


def _parti(t):
    numeri, meno, ante = t.partition("-")
    pezzi = numeri.split(".")
    if len(pezzi) > 3:
        raise ValueError(f"vincolo non valido: {t!r}")
    scritte = []
    for i, p in enumerate(pezzi):
        if p in ("x", "X", "*"):
            if any(q not in ("x", "X", "*") for q in pezzi[i:]):
                raise ValueError(f"vincolo non valido: {t!r}")
            break
        scritte.append(_numero(p))
    if meno and len(scritte) != 3:
        raise ValueError(f"anteprima fuori posto: {t!r}")
    return scritte, _pezzi(ante, True) if meno else None


def _regola(op, parti, ante):
    """Una funzione versione -> logico."""
    n = len(parti)
    base = (parti + [0, 0, 0])[:3], ante

    def almeno(v):
        return _ordine(v, base) >= 0

    def uguali(k):
        return lambda v: v[0][:k] == parti[:k]

    def sotto(k):
        """Prima del numero che segue le prime ``k`` parti."""
        alto = parti[:k - 1] + [parti[k - 1] + 1]
        return lambda v: _ordine(v, ((alto + [0, 0, 0])[:3], None)) < 0

    if n == 0:
        return lambda v: op not in ("<", ">")
    if op == ">=":
        return almeno
    if op == "<":
        return lambda v: _ordine(v, base) < 0
    if op == ">":
        return (lambda v: _ordine(v, base) > 0) if n == 3 else (lambda v: not sotto(n)(v))
    if op == "<=":
        return (lambda v: _ordine(v, base) <= 0) if n == 3 else sotto(n)
    if op == "~":
        return lambda v: almeno(v) and sotto(min(n, 2))(v)
    if op == "^":
        fermo = 1
        while fermo < n and parti[fermo - 1] == 0:
            fermo += 1
        return lambda v: almeno(v) and sotto(fermo)(v)
    if n == 3:
        return lambda v: _ordine(v, base) == 0
    return lambda v: almeno(v) and sotto(n)(v) or (v[1] is None and uguali(n)(v))


@functools.lru_cache(maxsize=None)
def _vincolo(testo):
    alternative = []
    for alt in testo.split("||"):
        parole = alt.split()
        if len(parole) == 3 and parole[1] == "-":
            condizioni = [(">=", *_parti(parole[0])), ("<=", *_parti(parole[2]))]
        else:
            condizioni = []
            for p in parole:
                op = next((o for o in OPERATORI if p.startswith(o)), "")
                condizioni.append((op, *_parti(p[len(op):])))
        alternative.append(([_regola(*c) for c in condizioni], [c[1] for c in condizioni if c[2] is not None]))

    def accetta(v):
        return any(all(f(v) for f in regole) and (v[1] is None or v[0] in ammesse) for regole, ammesse in alternative)
    return accetta


def soddisfa(versione, vincolo):
    v = _spezza(versione)
    return _vincolo(vincolo)(v)


def risolvi(pacchetti, richieste):
    per_versione = functools.cmp_to_key(lambda a, b: _ordine(_spezza(a), _spezza(b)))
    posto = {n: {v: i for i, v in enumerate(sorted(vs, key=per_versione, reverse=True))} for n, vs in pacchetti.items()}
    for vs in pacchetti.values():
        for v, dip in vs.items():
            _spezza(v)
            for c in dip.values():
                _vincolo(c)
    nomi = sorted(pacchetti)
    migliore = [None, None]

    def voto(scelta):
        # piu' basso e' meglio: chi non installa sta davanti a tutte le versioni
        return [posto[n][scelta[n]] if n in scelta else -1 for n in nomi]

    def cresci(scelta, vincoli):
        """``vincoli``: nome -> insieme di vincoli. Aggiunge un pacchetto che serve, in tutti i modi possibili."""
        possibili = {}
        for n in vincoli:
            if n not in scelta:
                possibili[n] = [v for v in posto.get(n, ()) if all(_vincolo(c)(_spezza(v)) for c in vincoli[n])]
        if not possibili:
            v = voto(scelta)
            if migliore[1] is None or v < migliore[1]:
                migliore[:] = dict(scelta), v
            return
        n = min(possibili, key=lambda k: len(possibili[k]))
        for v in possibili[n]:
            nuova, nuovi = {**scelta, n: v}, dict(vincoli)
            for d, c in pacchetti[n][v].items():
                nuovi[d] = nuovi.get(d, frozenset()) | {c}
            if all(_vincolo(c)(_spezza(nuova[d])) for d in pacchetti[n][v] if d in nuova for c in nuovi[d]):
                cresci(nuova, nuovi)

    cresci({}, {n: frozenset([c]) for n, c in richieste.items()})
    return migliore[0]
