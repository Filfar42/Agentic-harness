"""Da zero: una rete e' (versione, primo indirizzo, prefisso), tutto il resto sono conti su interi."""
BIT = {4: 32, 6: 128}
CIFRE, ESA = set("0123456789"), set("0123456789abcdefABCDEF")


def _leggi4(t):
    parti = t.split(".")
    if len(parti) != 4:
        raise ValueError(f"indirizzo non valido: {t!r}")
    n = 0
    for p in parti:
        if not p or not set(p) <= CIFRE or len(p) > 3 or (len(p) > 1 and p[0] == "0") or int(p) > 255:
            raise ValueError(f"numero non valido: {p!r}")
        n = n << 8 | int(p)
    return n


def _gruppi6(t):
    if not t:
        return []
    fuori = []
    for g in t.split(":"):
        if not g or len(g) > 4 or not set(g) <= ESA:
            raise ValueError(f"gruppo non valido: {g!r}")
        fuori.append(int(g, 16))
    return fuori


def _leggi6(t):
    testa, due, coda = t.rpartition(":")
    if "." in coda:
        n = _leggi4(coda)
        t = f"{testa}{due}{n >> 16:x}:{n & 0xffff:x}"
    if t.count("::") > 1 or ":::" in t:
        raise ValueError(f"indirizzo non valido: {t!r}")
    prima, doppio, dopo = t.partition("::")
    a, b = _gruppi6(prima), _gruppi6(dopo)
    mancano = 8 - len(a) - len(b)
    if (mancano < 1 if doppio else mancano != 0):
        raise ValueError(f"indirizzo non valido: {t!r}")
    n = 0
    for g in a + [0] * mancano + b:
        n = n << 16 | g
    return n


def _scrivi(v, n):
    if v == 4:
        return ".".join(str(n >> k & 255) for k in (24, 16, 8, 0))
    g = [n >> k & 0xffff for k in range(112, -1, -16)]
    lungo, dove = 1, None
    for i in range(8):
        j = i
        while j < 8 and g[j] == 0:
            j += 1
        if j - i > lungo:
            lungo, dove = j - i, i
    esa = [f"{x:x}" for x in g]
    if dove is None:
        return ":".join(esa)
    return ":".join(esa[:dove]) + "::" + ":".join(esa[dove + lungo:])


def _uno(t):
    """``(versione, numero)`` senza zona."""
    return (6, _leggi6(t)) if ":" in t else (4, _leggi4(t))


def indirizzo(testo):
    base, segno, zona = testo.partition("%")
    v, n = _uno(base)
    if segno and (v == 4 or not zona or "%" in zona or "/" in zona):
        raise ValueError(f"zona non valida: {testo!r}")
    return v, n, _scrivi(v, n) + segno + zona


def _prefisso(v, t):
    if t and set(t) <= CIFRE:
        if int(t) <= BIT[v]:
            return int(t)
    elif v == 4:
        m = _leggi4(t)
        for prova in (m, m ^ 0xffffffff):
            for p in range(33):
                if prova == (0xffffffff << (32 - p)) & 0xffffffff:
                    return p
    raise ValueError(f"maschera non valida: {t!r}")


def _rete(testo, stretta=True):
    base, segno, dopo = testo.partition("/")
    v, n = _uno(base)
    p = _prefisso(v, dopo) if segno else BIT[v]
    resto = n & ((1 << (BIT[v] - p)) - 1)
    if resto and stretta:
        raise ValueError(f"{testo} non e' l'inizio della rete")
    return v, n - resto, p


def _testo(v, n, p):
    return f"{_scrivi(v, n)}/{p}"


def rete(testo, stretta=True):
    v, n, p = _rete(testo, stretta)
    inversa = (1 << (BIT[v] - p)) - 1
    return _testo(v, n, p), inversa + 1, _scrivi(v, ((1 << BIT[v]) - 1) ^ inversa), _scrivi(v, inversa), _scrivi(v, n + inversa)


def _copri(v, a, b):
    """Le reti piu' grandi possibili da ``a`` a ``b`` compresi."""
    fuori = []
    while a <= b:
        k = min((a & -a).bit_length() - 1 if a else BIT[v], (b - a + 1).bit_length() - 1)
        fuori.append(_testo(v, a, BIT[v] - k))
        a += 1 << k
    return fuori


def riassumi(reti):
    lette = sorted(_rete(t) for t in reti)
    if lette and lette[0][0] != lette[-1][0]:
        raise ValueError("versioni mescolate")
    tratti = []
    for v, n, p in lette:
        fine = n + (1 << (BIT[v] - p)) - 1
        if tratti and n <= tratti[-1][1] + 1:
            tratti[-1][1] = max(tratti[-1][1], fine)
        else:
            tratti.append([n, fine])
    return [t for a, b in tratti for t in _copri(lette[0][0], a, b)]


def intervallo(primo, ultimo):
    (v, a), (w, b) = _uno(primo), _uno(ultimo)
    if v != w or a > b:
        raise ValueError("intervallo non valido")
    return _copri(v, a, b)


def togli(grande, piccola):
    (v, n, p), (w, m, q) = _rete(grande), _rete(piccola)
    if v != w or q < p or m >> (BIT[v] - p) != n >> (BIT[v] - p):
        raise ValueError(f"{piccola} non sta in {grande}")
    fuori = []
    for k in range(p + 1, q + 1):
        meta = 1 << (BIT[v] - k)
        fuori.append(_testo(v, (m ^ meta) & -meta, k))     # l'altra meta' a ogni passo
    return fuori


def sottoreti(testo, prefisso):
    v, n, p = _rete(testo)
    if p == BIT[v]:
        return [_testo(v, n, p)]
    if not p <= prefisso <= BIT[v]:
        raise ValueError("prefisso non valido")
    passo = 1 << (BIT[v] - prefisso)
    return [_testo(v, n + i * passo, prefisso) for i in range(1 << (prefisso - p))]


def soprarete(testo, prefisso):
    v, n, p = _rete(testo)
    if p == 0:
        return _testo(v, n, p)
    if not 0 <= prefisso <= p:
        raise ValueError("prefisso non valido")
    return _testo(v, n & -(1 << (BIT[v] - prefisso)), prefisso)
