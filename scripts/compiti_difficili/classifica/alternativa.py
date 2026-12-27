"""Ogni partita diventa due righe viste da una squadra; la classifica e' un ordinamento ripetuto finche' cambia."""
from itertools import groupby


def _righe(partite, ritirate):
    """``(righe, da giocare)``: riga = (squadra, avversaria, fatti, subiti, cartellini)."""
    def fatta(p):
        return not (p.get("gol") is None and p.get("tavolino") is None)

    quante = {s: [fatta(p) for p in partite if s == p["casa"] or s == p["ospite"]] for s in ritirate}
    sparite = {s for s, q in quante.items() if q.count(True) < q.count(False)}
    righe, attese = [], set()
    for p in partite:
        coppia = a, b = p["casa"], p["ospite"]
        if sparite.intersection(coppia):
            continue
        if not fatta(p):
            perdenti = {s for s in coppia if s in quante}
            if not perdenti:
                attese.add(frozenset(coppia))
                continue
            for s, o in (coppia, (b, a)):
                righe.append((s, o, *((0, 3) if s in perdenti else (3, 0)), 0))
            continue
        ga, gb = p.get("gol") or (0, 0)
        if p.get("tavolino") == "casa" and gb - ga < 3:
            ga, gb = 0, 3
        elif p.get("tavolino") == "ospite" and ga - gb < 3:
            ga, gb = 3, 0
        (gialli_a, gialli_b), (rossi_a, rossi_b) = p.get("gialli") or (0, 0), p.get("rossi") or (0, 0)
        righe.append((a, b, ga, gb, gialli_a + 3 * rossi_a))
        righe.append((b, a, gb, ga, gialli_b + 3 * rossi_b))
    return righe, attese


def _somma(righe):
    esiti = [(r[2] > r[3]) - (r[2] < r[3]) for r in righe]
    fatti, subiti = sum(r[2] for r in righe), sum(r[3] for r in righe)
    v, n, p = esiti.count(1), esiti.count(0), esiti.count(-1)
    return {"punti": 3 * v + n, "g": len(righe), "v": v, "n": n, "p": p, "fatti": fatti, "subiti": subiti, "c": sum(r[4] for r in righe)}


def classifica(squadre, partite, penalita={}, ritirate=()):
    note = set(squadre)
    if len(note) < len(squadre) or set(penalita) - note or set(ritirate) - note:
        raise ValueError("squadre non valide")
    for p in partite:
        numeri = [n for k in ("gol", "gialli", "rossi") if p.get(k) is not None for n in p[k]]
        if p["casa"] not in note or p["ospite"] not in note or p["casa"] == p["ospite"] or min(numeri, default=0) < 0 \
                or p.get("tavolino", "casa") not in (None, "casa", "ospite"):
            raise ValueError(f"partita non valida: {p}")
    righe, attese = _righe(partite, ritirate)
    sue = {s: [r for r in righe if r[0] == s] for s in squadre}
    tot = {s: _somma(sue[s]) for s in squadre}
    # la chiave di ogni squadra si allunga a ogni giro: chi ha la stessa chiave e' ancora in gruppo
    chiave = {s: (penalita.get(s, 0) - tot[s]["punti"],) for s in squadre}
    chiuse = set()
    while True:
        gruppi = {}
        for s in squadre:
            gruppi.setdefault(chiave[s], set()).add(s)
        aperti = [g for k, g in gruppi.items() if len(g) > 1 and k not in chiuse]
        if not aperti:
            break
        for g in aperti:
            avulsa = {s: _somma([r for r in sue[s] if r[1] in g]) for s in g}
            nuove = {s: (-x["punti"], x["subiti"] - x["fatti"], -x["fatti"]) for s, x in avulsa.items()}
            utile = any(x["g"] for x in avulsa.values()) and not any(c <= g for c in attese)
            if not utile or len(set(nuove.values())) == 1:
                nuove = {s: (tot[s]["subiti"] - tot[s]["fatti"], -tot[s]["fatti"], -tot[s]["v"], tot[s]["c"]) for s in g}
                chiuse |= {chiave[s] + nuove[s] for s in g}
            for s in g:
                chiave[s] += nuove[s]
    fuori = []
    for _, pari in groupby(sorted(squadre, key=lambda s: (chiave[s], s)), key=chiave.get):
        posto = len(fuori) + 1
        for s in pari:
            t = tot[s]
            fuori.append((posto, s, -chiave[s][0], t["g"], t["v"], t["n"], t["p"], t["fatti"], t["subiti"]))
    return fuori
