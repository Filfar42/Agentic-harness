"""Da zero: un numero e' (segno, cifre, esponente); prima il risultato esatto, poi un solo arrotondamento."""
import math
import re

NUMERO = re.compile(r"([-+]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:e([-+]?\d+))?", re.I | re.A)
SPECIALE = re.compile(r"([-+]?)(inf|infinity|s?nan)(\d*)", re.I | re.A)


class Num:
    def __init__(self, segno, cifre=0, esp=0, tipo=""):
        self.s, self.c, self.e, self.tipo = segno, cifre, esp, tipo   # tipo: "", "inf", "nan", "snan"

    def __str__(self):
        meno = "-" if self.s else ""
        if self.tipo == "inf":
            return meno + "Infinity"
        if self.tipo:
            return meno + "NaN" + (str(self.c) if self.c else "")
        cifre = str(self.c)
        prima = self.e + len(cifre)
        punto = prima if self.e <= 0 and prima > -6 else 1
        if punto <= 0:
            testo = "0." + "0" * -punto + cifre
        elif punto >= len(cifre):
            testo = cifre + "0" * (punto - len(cifre))
        else:
            testo = cifre[:punto] + "." + cifre[punto:]
        return meno + testo + ("" if prima == punto else f"E{prima - punto:+d}")


def _leggi(testo):
    t = testo.strip().replace("_", "")
    if m := NUMERO.fullmatch(t):
        segno, intera, dopo, sola, esp = m.groups()
        dopo = dopo or sola or ""
        return Num(segno == "-", int((intera or "") + dopo), int(esp or 0) - len(dopo))
    if (m := SPECIALE.fullmatch(t)) and not (m[2][0] in "iI" and m[3]):
        return Num(m[1] == "-", int(m[3] or 0), 0, "inf" if m[2][0] in "iI" else m[2].lower())
    raise ValueError(f"numero non valido: {testo!r}")


def _su(q, r, base, segno, modo):
    """Vero se ``q + r/base`` va arrotondato lontano dallo zero."""
    if not r:
        return False
    if modo == "ROUND_UP":
        return True
    if modo == "ROUND_DOWN":
        return False
    if modo == "ROUND_CEILING":
        return not segno
    if modo == "ROUND_FLOOR":
        return bool(segno)
    if modo == "ROUND_05UP":
        return q % 5 == 0
    if 2 * r != base:
        return 2 * r > base
    return modo == "ROUND_HALF_UP" or (modo == "ROUND_HALF_EVEN" and q % 2 == 1)


def _taglia(c, quante, segno, modo):
    """``c`` senza le ultime ``quante`` cifre."""
    base = 10 ** quante
    q, r = divmod(c, base)
    return q + _su(q, r, base, segno, modo)


def _lunghe(c):
    return len(str(c))


def _finito(x, prec, modo):
    if x.tipo:
        return x
    troppe = _lunghe(x.c) - prec
    if troppe > 0:
        c = _taglia(x.c, troppe, x.s, modo)
        if _lunghe(c) > prec:
            c, troppe = c // 10, troppe + 1
        return Num(x.s, c, x.e + troppe)
    return x


def _allinea(a, b):
    e = min(a.e, b.e)
    return a.c * 10 ** (a.e - e), b.c * 10 ** (b.e - e), e


def _somma(a, b, modo):
    if a.tipo or b.tipo:
        if a.tipo and b.tipo and a.s != b.s:
            raise ValueError("infinito meno infinito")
        return a if a.tipo else b
    x, y, e = _allinea(a, b)
    v = (-x if a.s else x) + (-y if b.s else y)
    return Num(v < 0 or (v == 0 and (a.s and b.s or (a.s != b.s and modo == "ROUND_FLOOR"))), abs(v), e)


def _dividi(a, b, prec):
    s = a.s != b.s
    if a.tipo:
        if b.tipo:
            raise ValueError("infinito su infinito")
        return Num(s, tipo="inf")
    if b.tipo:
        return Num(s, 0, -999999 - prec + 1)
    if not b.c:
        raise ValueError("divisione per zero")
    ideale = a.e - b.e
    if not a.c:
        return Num(s, 0, ideale)
    k = max(0, prec + 2 + _lunghe(b.c) - _lunghe(a.c))
    q, r = divmod(a.c * 10 ** k, b.c)
    if r:
        return Num(s, q * 10 + 1, ideale - k - 1)     # la cifra in piu' dice solo che c'e' un resto
    while k and q % 10 == 0:
        q, k = q // 10, k - 1
    return Num(s, q, ideale - k)


def _intera(a, b, prec):
    """Quoziente e resto."""
    if a.tipo or (not b.tipo and not b.c):
        raise ValueError("resto non definito")
    if b.tipo:
        return Num(a.s != b.s), a
    x, y, e = _allinea(a, b)
    q, r = divmod(x, y)
    if q >= 10 ** prec:
        raise ValueError("quoziente troppo lungo")
    return Num(a.s != b.s, q), Num(a.s, r, e)


def _quantizza(a, b, prec, modo):
    if a.tipo or b.tipo:
        if a.tipo != b.tipo:
            raise ValueError("infinito")
        return a
    if b.e <= a.e:
        c = a.c * 10 ** (a.e - b.e)
    else:
        c = _taglia(a.c, b.e - a.e, a.s, modo)
    if _lunghe(c) > prec:
        raise ValueError("troppe cifre")
    return Num(a.s, c, b.e)


def _radice(a, prec):
    if a.s and (a.tipo or a.c):
        raise ValueError("radice di un negativo")
    if a.tipo:
        return a
    ideale = a.e // 2
    c = a.c * 10 if a.e % 2 else a.c
    n = math.isqrt(c)
    if n * n == c:
        return Num(a.s, n, ideale)
    k = prec + 2
    return Num(0, math.isqrt(c * 100 ** k) * 10 + 1, ideale - k - 1)


def calcola(operazione, *operandi, precisione=28, arrotondamento="ROUND_HALF_EVEN"):
    n, prec, modo = [_leggi(t) for t in operandi], precisione, arrotondamento
    if any(x.tipo == "snan" for x in n):
        raise ValueError("sNaN")
    for x in n:
        if x.tipo == "nan":
            return str(Num(x.s, x.c % 10 ** prec, 0, "nan"))
    a, b = n[0], n[-1]
    if operazione in ("somma", "sottrai"):
        r = _somma(a, b if operazione == "somma" else Num(not b.s, b.c, b.e, b.tipo), modo)
    elif operazione == "moltiplica":
        s = a.s != b.s
        if a.tipo or b.tipo:
            if not (a.tipo or a.c) or not (b.tipo or b.c):
                raise ValueError("zero per infinito")
            r = Num(s, tipo="inf")
        else:
            r = Num(s, a.c * b.c, a.e + b.e)
    elif operazione == "dividi":
        r = _dividi(a, b, prec)
    elif operazione == "quoziente":
        r = Num(a.s != b.s, tipo="inf") if a.tipo and not b.tipo else _intera(a, b, prec)[0]
    elif operazione == "resto":
        r = _intera(a, b, prec)[1]
    elif operazione == "quantizza":
        r = _quantizza(a, b, prec, modo)
    elif operazione == "confronta":
        if a.tipo or b.tipo:
            x, y = ((-1 if v.s else 1) if v.tipo else 0 for v in (a, b))
        else:
            x, y, _ = _allinea(a, b)
            x, y = -x if a.s else x, -y if b.s else y
        return str((x > y) - (x < y))
    elif operazione == "radice":
        r, modo = _radice(a, prec), "ROUND_HALF_EVEN"
    elif operazione == "normalizza":
        r = _finito(a, prec, modo)
        if not r.tipo:
            c, e = r.c, r.e
            while c and c % 10 == 0:
                c, e = c // 10, e + 1
            r = Num(r.s, c, e if c else 0)
    elif operazione == "arrotonda":
        r = a if a.tipo or a.c else Num(a.s and modo == "ROUND_FLOOR", 0, a.e)
    else:
        raise ValueError(operazione)
    return str(_finito(r, prec, modo))
