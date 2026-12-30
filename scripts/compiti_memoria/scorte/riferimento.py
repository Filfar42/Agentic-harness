def _codice(testo):
    return testo.upper().replace("-", "").replace(" ", "")


def leggi(testo):
    righe = [r.split(";") for r in testo.splitlines() if r.strip()]
    return [(_codice(c), int(q)) for c, q in righe]


def sotto_scorta(movimenti, minimi):
    giacenze = {}
    for c, q in movimenti:
        giacenze[_codice(c)] = giacenze.get(_codice(c), 0) + q
    fuori = [(c, g, m - g) for k, m in minimi.items()
             if not (c := _codice(k)).startswith("X") and (g := giacenze.get(c, 0)) < m]
    return sorted(fuori, key=lambda x: (-x[2], x[0]))
