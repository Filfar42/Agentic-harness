def leggi(testo):
    righe = [r.split(";") for r in testo.splitlines() if r.strip()]
    return [(c, int(q)) for c, q in righe]


def sotto_scorta(movimenti, minimi):
    giacenze = {}
    for c, q in movimenti:
        giacenze[c] = giacenze.get(c, 0) + q
    fuori = [(c, max(0, giacenze.get(c, 0)), m - max(0, giacenze.get(c, 0))) for c, m in minimi.items()]
    return sorted(x for x in fuori if x[2] > 0)
