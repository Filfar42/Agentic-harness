"""Mese per mese: prima l'insieme dei giorni buoni, poi le ore."""
import string
from datetime import datetime, timedelta

SCORCIATOIE = {"@annuale": "0 0 1 1 *", "@mensile": "0 0 1 * *", "@settimanale": "0 0 * * lun", "@giornaliero": "0 0 * * *", "@orario": "0 * * * *"}
NOMI = {"mese": ["", *"gen feb mar apr mag giu lug ago set ott nov dic".split()], "settimana": "dom lun mar mer gio ven sab".split()}
LIMITI = {"minuto": (0, 59), "ora": (0, 23), "giorno": (1, 31), "mese": (1, 12), "settimana": (0, 6)}


def _numero(t, minimo, massimo):
    if not t or t.strip(string.digits) or not minimo <= int(t) <= massimo:
        raise ValueError(f"numero non valido: {t!r}")
    return int(t)


def _uno(campo, t):
    if t and t in NOMI.get(campo, ()):
        return NOMI[campo].index(t)
    return _numero(t, *LIMITI[campo])


def _voce(campo, t):
    """Una funzione ``(primo, quanti giorni) -> insieme`` per giorno e settimana, un insieme per gli altri."""
    basso, alto = LIMITI[campo]
    if campo == "giorno" and t in ("l", "lw") or campo == "giorno" and t[:2] == "l-":
        if t == "lw":
            return lambda primo, n: {_feriale(n, primo, n)}
        meno = _numero(t[2:], 1, 30) if t != "l" else 0
        return lambda primo, n: {n - meno}
    if campo == "giorno" and t[-1:] == "w":
        a = _uno(campo, t[:-1])
        return lambda primo, n: {_feriale(a, primo, n)} if a <= n else set()
    if campo == "settimana" and "#" in t:
        nome, _, k = t.partition("#")
        a, k = _uno(campo, nome), _numero(k, 1, 5)
        return lambda primo, n: set(_giorni(a, primo, n)[k - 1:k])
    if campo == "settimana" and t[-1:] == "l":
        a = _uno(campo, t[:-1])
        return lambda primo, n: set(_giorni(a, primo, n)[-1:])
    corpo, barra, passo = t.partition("/")
    passo = _numero(passo, 1, 10**9) if barra else 1
    if corpo == "*":
        da, quanti = basso, alto - basso + 1
    else:
        a, meno, b = corpo.partition("-")
        da = _uno(campo, a)
        fino = _uno(campo, b) if meno else alto if barra else da
        quanti = (fino - da) % (alto - basso + 1) + 1
    valori = {basso + (da - basso + k) % (alto - basso + 1) for k in range(0, quanti, passo)}
    if campo == "giorno":
        return lambda primo, n: valori
    if campo == "settimana":
        return lambda primo, n: {g for v in valori for g in _giorni(v, primo, n)}
    return valori


def _giorni(a, primo, n):
    """I giorni del mese che cadono in ``a``; ``primo`` e' il giorno della settimana dell'1."""
    return list(range(1 + (a - primo) % 7, n + 1, 7))


def _feriale(a, primo, n):
    s = (primo + a - 1) % 7
    if s == 6:
        return a - 1 if a > 1 else 3
    if s == 0:
        return a + 1 if a < n else a - 2
    return a


def prossimi(espressione, dopo, quanti=1):
    pezzi = espressione.lower().split()
    if len(pezzi) == 1:
        pezzi = SCORCIATOIE.get(pezzi[0], "").split()
    if len(pezzi) != 5 or quanti < 1:
        raise ValueError("espressione o quantita' non valide")
    campi = [[_voce(campo, v) for v in p.split(",")] for campo, p in zip(LIMITI, pezzi)]
    minuti, ore, mesi = (sorted(set().union(*campi[i])) for i in (0, 1, 3))
    insieme = pezzi[2].startswith("*") or pezzi[4].startswith("*")
    fuori, anno, mese = [], dopo.year, dopo.month
    while anno < 2100:
        if mese in mesi:
            inizio = datetime(anno, mese, 1)
            n = (datetime(anno + mese // 12, mese % 12 + 1, 1) - inizio).days
            primo = (inizio.weekday() + 1) % 7
            a, b = (set().union(*(f(primo, n) for f in campi[i])) for i in (2, 4))
            for g in sorted(a & b if insieme else a | b):
                if not 1 <= g <= n or (inizio + timedelta(days=g)) <= dopo:
                    continue
                for h in ore:
                    for m in minuti:
                        t = datetime(anno, mese, g, h, m)
                        if t > dopo:
                            fuori.append(t)
                            if len(fuori) >= quanti:
                                return fuori
        anno, mese = anno + mese // 12, mese % 12 + 1
    return fuori
