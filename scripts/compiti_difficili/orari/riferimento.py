import calendar
import re
from datetime import date, datetime, timedelta

MESI = dict(zip("gen feb mar apr mag giu lug ago set ott nov dic".split(), range(1, 13)))
GIORNI = dict(zip("dom lun mar mer gio ven sab".split(), range(7)))
CAMPI = ((0, 59, {}), (0, 23, {}), (1, 31, {}), (1, 12, MESI), (0, 6, GIORNI))
MACRO = {"@annuale": "0 0 1 1 *", "@mensile": "0 0 1 * *", "@settimanale": "0 0 * * lun", "@giornaliero": "0 0 * * *", "@orario": "0 * * * *"}
VOCE = re.compile(r"(?:(\*)|([a-z]+|[0-9]+)(?:-([a-z]+|[0-9]+))?)(?:/([0-9]+))?")


def _valore(t, campo):
    basso, alto, nomi = CAMPI[campo]
    if t in nomi:
        return nomi[t]
    if not re.fullmatch("[0-9]+", t) or not basso <= int(t) <= alto:
        raise ValueError(f"valore non valido: {t!r}")
    return int(t)


def _campo(testo, campo):
    """``(valori, regole speciali)``; una regola speciale e' ``(tipo, a, k)``."""
    basso, alto, _ = CAMPI[campo]
    valori, speciali = set(), []
    for voce in testo.lower().split(","):
        if campo == 2 and (m := re.fullmatch(r"l(?:-([0-9]+))?", voce)):
            n = int(m[1]) if m[1] else 0
            if m[1] and not 1 <= n <= 30:
                raise ValueError(voce)
            speciali.append(("L", n, 0))
        elif campo == 2 and (m := re.fullmatch(r"(l|[0-9]+)w", voce)):
            speciali.append(("LW", 0, 0) if m[1] == "l" else ("W", _valore(m[1], 2), 0))
        elif campo == 4 and (m := re.fullmatch(r"(.+)#([0-9]+)", voce)):
            if not 1 <= int(m[2]) <= 5:
                raise ValueError(voce)
            speciali.append(("#", _valore(m[1], 4), int(m[2])))
        elif campo == 4 and voce not in GIORNI and (m := re.fullmatch(r"(.+)l", voce)):
            speciali.append(("ultimo", _valore(m[1], 4), 0))
        else:
            m = VOCE.fullmatch(voce)
            if not m or (m[4] and int(m[4]) < 1):
                raise ValueError(f"voce non valida: {voce!r}")
            if m[1]:
                elenco = list(range(basso, alto + 1))
            else:
                a = _valore(m[2], campo)
                b = _valore(m[3], campo) if m[3] else alto if m[4] else a
                elenco = list(range(a, b + 1)) if a <= b else [*range(a, alto + 1), *range(basso, b + 1)]
            valori.update(elenco[::int(m[4] or 1)])
    return valori, speciali


def _speciale(g, tipo, a, k):
    ultimo = calendar.monthrange(g.year, g.month)[1]
    settimana = g.isoweekday() % 7
    if tipo == "L":
        return g.day == ultimo - a
    if tipo == "#":
        return settimana == a and (g.day - 1) // 7 + 1 == k
    if tipo == "ultimo":
        return settimana == a and g.day + 7 > ultimo
    if tipo == "LW":
        a = ultimo
    if a > ultimo:
        return False
    bersaglio = date(g.year, g.month, a)
    if bersaglio.weekday() == 5:
        bersaglio += timedelta(days=-1 if a > 1 else 2)
    elif bersaglio.weekday() == 6:
        bersaglio += timedelta(days=1 if a < ultimo else -2)
    return g == bersaglio


def prossimi(espressione, dopo, quanti=1):
    if quanti < 1:
        raise ValueError("quanti")
    testo = espressione.strip()
    testi = MACRO.get(testo.lower(), testo).split()
    if len(testi) != 5:
        raise ValueError(f"servono cinque campi: {espressione!r}")
    (minuti, _), (ore, _), giorno, (mesi, _), settimana = (_campo(t, i) for i, t in enumerate(testi))
    uno_basta = testi[2][0] != "*" and testi[4][0] != "*"
    tempi = [(h, m) for h in sorted(ore) for m in sorted(minuti)]
    fuori, g = [], dopo.date()
    while g.year <= 2099:
        if g.month in mesi:
            a = g.day in giorno[0] or any(_speciale(g, *s) for s in giorno[1])
            b = g.isoweekday() % 7 in settimana[0] or any(_speciale(g, *s) for s in settimana[1])
            if (a or b) if uno_basta else (a and b):
                for h, m in tempi:
                    t = datetime(g.year, g.month, g.day, h, m)
                    if t > dopo:
                        fuori.append(t)
                        if len(fuori) == quanti:
                            return fuori
        g += timedelta(days=1)
    return fuori
