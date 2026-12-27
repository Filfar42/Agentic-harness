"""Da zero: il formato diventa un elenco di campi, i decimali si scompongono con frexp."""
import math

INTERI = {"b": 1, "B": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 4, "L": 4, "q": 8, "Q": 8}
DECIMALI = {"e": (2, 5, 10), "f": (4, 8, 23), "d": (8, 11, 52)}


def _campi(formato):
    """``(ordine, dimensione, [(codice, quanti, posto, passo)])``."""
    ordine, nativo, i = "little", True, 0
    if formato[:1] and formato[0] in "@=<>!":
        nativo, ordine, i = formato[0] == "@", "big" if formato[0] in ">!" else "little", 1
    misure = {**INTERI, **{k: v[0] for k, v in DECIMALI.items()}, "x": 1, "c": 1, "?": 1, "s": 1, "p": 1}
    if nativo:
        misure.update(l=8, L=8, n=8, N=8, P=8)
    campi, posto = [], 0
    while i < len(formato):
        c = formato[i]
        if c.isspace():
            i += 1
            continue
        j = i
        while j < len(formato) and formato[j] in "0123456789":
            j += 1
        quanti = int(formato[i:j]) if j > i else 1
        if j == len(formato):
            raise ValueError("numero senza codice")
        c = formato[j]
        if c not in misure:
            raise ValueError(f"codice {c!r} sconosciuto")
        if nativo:
            posto += -posto % misure[c]
        campi.append((c, quanti, posto, misure[c]))
        posto += quanti * misure[c]
        i = j + 1
    return ordine, posto, campi


def dimensione(formato):
    return _campi(formato)[1]


def _arrotonda(m, scarto):
    """``m / 2**scarto`` all'intero piu' vicino, a parita' pari."""
    if scarto <= 0:
        return m << -scarto
    q, r = m >> scarto, m & ((1 << scarto) - 1)
    meta = 1 << (scarto - 1)
    return q + (r > meta or (r == meta and q & 1))


def _scrivi_decimale(v, codice):
    byte, be, bm = DECIMALI[codice]
    segno = int(math.copysign(1, v) < 0) << (be + bm)
    pieno = (1 << be) - 1
    if math.isnan(v):
        return segno | pieno << bm | 1 << (bm - 1)
    if math.isinf(v):
        return segno | pieno << bm
    if v == 0:
        return segno
    scarto = (1 << (be - 1)) - 1
    f, e = math.frexp(abs(v))
    m, e = int(f * 2 ** 53), e - 53          # v = m * 2**e, con m di 53 cifre
    minimo = 1 - scarto - bm                 # esponente dell'ultima cifra dei numeri piccoli
    ultimo = max(e + 52 - bm, minimo)
    m = _arrotonda(m, ultimo - e)
    # il riporto passa da solo all'esponente
    tutto = m + ((ultimo - minimo) << bm)
    if tutto >= pieno << bm:
        raise ValueError("numero troppo grande")
    return segno | tutto


def _leggi_decimale(n, codice):
    byte, be, bm = DECIMALI[codice]
    segno = -1.0 if n >> (be + bm) else 1.0
    e, m = n >> bm & ((1 << be) - 1), n & ((1 << bm) - 1)
    if e == (1 << be) - 1:
        return math.copysign(math.nan if m else math.inf, segno)
    minimo = 2 - (1 << (be - 1)) - bm
    return segno * (math.ldexp(m, minimo) if e == 0 else math.ldexp(m | 1 << bm, e - 1 + minimo))


def _scrivi(codice, v, misura, ordine):
    if codice == "c":
        if not isinstance(v, bytes) or len(v) != 1:
            raise ValueError("serve un byte")
        return v
    if codice == "?":
        return b"\1" if v else b"\0"
    if codice in DECIMALI:
        if not isinstance(v, (int, float)):
            raise ValueError("serve un numero")
        try:
            v = float(v)
        except OverflowError as e:
            raise ValueError(str(e)) from None
        return _scrivi_decimale(v, codice).to_bytes(misura, ordine)
    if not isinstance(v, int):
        raise ValueError("serve un intero")
    try:
        return int(v).to_bytes(misura, ordine, signed=codice.islower())
    except OverflowError as e:
        raise ValueError(str(e)) from None


def impacchetta(formato, *valori):
    ordine, totale, campi = _campi(formato)
    fuori, valori, k = bytearray(totale), list(valori), 0
    servono = sum(0 if c == "x" else 1 if c in "sp" else n for c, n, _, _ in campi)
    if servono != len(valori):
        raise ValueError(f"servono {servono} valori")
    for c, quanti, posto, misura in campi:
        if c == "x":
            continue
        if c in "sp":
            v, k = valori[k], k + 1
            if not isinstance(v, bytes):
                raise ValueError("servono byte")
            if c == "p":
                v = v[:quanti - 1]
                v = bytes([min(len(v), 255)]) + v
            v = v[:quanti]
            fuori[posto:posto + len(v)] = v
            continue
        for q in range(quanti):
            fuori[posto + q * misura:posto + (q + 1) * misura] = _scrivi(c, valori[k], misura, ordine)
            k += 1
    return bytes(fuori)


def spacchetta(formato, dati):
    ordine, totale, campi = _campi(formato)
    if len(dati) != totale:
        raise ValueError(f"servono {totale} byte")
    fuori = []
    for c, quanti, posto, misura in campi:
        if c == "x":
            continue
        if c == "s":
            fuori.append(dati[posto:posto + quanti])
            continue
        if c == "p":
            n = min(dati[posto], quanti - 1)
            fuori.append(dati[posto + 1:posto + 1 + n])
            continue
        for q in range(quanti):
            pezzo = dati[posto + q * misura:posto + (q + 1) * misura]
            if c == "c":
                fuori.append(pezzo)
            elif c == "?":
                fuori.append(pezzo != b"\0")
            elif c in DECIMALI:
                fuori.append(_leggi_decimale(int.from_bytes(pezzo, ordine), c))
            else:
                fuori.append(int.from_bytes(pezzo, ordine, signed=c.islower()))
    return tuple(fuori)
