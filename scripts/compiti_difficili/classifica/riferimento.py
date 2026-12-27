def _controlla(squadre, partite, penalita, ritirate):
    if len(set(squadre)) != len(squadre) or not {*penalita, *ritirate} <= set(squadre):
        raise ValueError
    for p in partite:
        if p["casa"] == p["ospite"] or not {p["casa"], p["ospite"]} <= set(squadre):
            raise ValueError
        if p.get("tavolino") not in (None, "casa", "ospite"):
            raise ValueError
        if any(n < 0 for k in ("gol", "gialli", "rossi") for n in p.get(k) or ()):
            raise ValueError


def _risultati(partite, ritirate):
    """``(partite che contano, coppie ancora da giocare)``; una partita e' ((a, fatti, subiti), (b, fatti, subiti), cartellini)."""
    giocata = [p.get("gol") is not None or p.get("tavolino") is not None for p in partite]
    fuori = set()
    for s in ritirate:
        sue = [g for p, g in zip(partite, giocata) if s in (p["casa"], p["ospite"])]
        if 2 * sum(sue) < len(sue):
            fuori.add(s)
    contano, mancano = [], []
    for p, g in zip(partite, giocata):
        a, b = p["casa"], p["ospite"]
        if a in fuori or b in fuori:
            continue
        cartellini = [(p.get("gialli") or (0, 0))[i] + 3 * (p.get("rossi") or (0, 0))[i] for i in (0, 1)]
        if not g:
            if a not in ritirate and b not in ritirate:
                mancano.append((a, b))
                continue
            contano.append(((a, 0 if a in ritirate else 3, 3 if a in ritirate else 0),
                            (b, 0 if b in ritirate else 3, 3 if b in ritirate else 0), (0, 0)))
            continue
        gol, perde = p.get("gol"), p.get("tavolino")
        if perde:
            scarto = 0 if gol is None else (gol[1] - gol[0]) * (1 if perde == "casa" else -1)
            if scarto < 3:
                gol = (0, 3) if perde == "casa" else (3, 0)
        contano.append(((a, gol[0], gol[1]), (b, gol[1], gol[0]), cartellini))
    return contano, mancano


def _conta(squadre, partite):
    """squadra -> [punti, giocate, vinte, pari, perse, fatti, subiti, cartellini]."""
    t = {s: [0] * 8 for s in squadre}
    for uno, due, cartellini in partite:
        if uno[0] in t and due[0] in t:
            for (s, fatti, subiti), c in zip((uno, due), cartellini):
                r = t[s]
                r[1] += 1
                r[2 if fatti > subiti else 3 if fatti == subiti else 4] += 1
                r[0] += 3 if fatti > subiti else fatti == subiti
                r[5] += fatti
                r[6] += subiti
                r[7] += c
    return t


def _a_gruppi(squadre, chiave):
    gruppi = {}
    for s in squadre:
        gruppi.setdefault(chiave(s), []).append(s)
    return [gruppi[k] for k in sorted(gruppi, reverse=True)]


def classifica(squadre, partite, penalita={}, ritirate=()):
    _controlla(squadre, partite, penalita, ritirate)
    contano, mancano = _risultati(partite, set(ritirate))
    tutto = _conta(squadre, contano)

    def punti(s):
        return tutto[s][0] - penalita.get(s, 0)

    def ordina(gruppo):
        """Il gruppo diviso in posizioni."""
        if len(gruppo) == 1:
            return [gruppo]
        dentro = [p for p in contano if p[0][0] in gruppo and p[1][0] in gruppo]
        if dentro and not any(a in gruppo and b in gruppo for a, b in mancano):
            t = _conta(gruppo, dentro)
            pezzi = _a_gruppi(gruppo, lambda s: (t[s][0], t[s][5] - t[s][6], t[s][5]))
            if len(pezzi) > 1:
                return [g for pezzo in pezzi for g in ordina(pezzo)]
        return _a_gruppi(gruppo, lambda s: (tutto[s][5] - tutto[s][6], tutto[s][5], tutto[s][2], -tutto[s][7]))

    righe = []
    for gruppo in _a_gruppi(squadre, punti):
        for pari in ordina(gruppo):
            posto = len(righe) + 1
            righe += [(posto, s, punti(s), *tutto[s][1:7]) for s in sorted(pari)]
    return righe
