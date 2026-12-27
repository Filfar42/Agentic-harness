"""Da zero: i tratti uguali con una pila di finestre, poi passi, gruppi e righe."""


def _uguali(a, b, salta_comuni):
    """I tratti uguali ``(i, j, quanti)``, uniti se attaccati."""
    posti = {}
    for j, x in enumerate(b):
        posti.setdefault(x, []).append(j)
    if salta_comuni and len(b) >= 200:
        posti = {x: p for x, p in posti.items() if len(p) <= len(b) // 100 + 1}
    trovati, finestre = [], [(0, len(a), 0, len(b))]
    while finestre:
        da, fino, giu, su = finestre.pop()
        bi, bj, bk, lunghe = da, giu, 0, {}
        for i in range(da, fino):
            nuove = {}
            for j in posti.get(a[i], ()):
                if j >= su:
                    break
                if j >= giu:
                    k = nuove[j] = lunghe.get(j - 1, 0) + 1
                    if k > bk:
                        bi, bj, bk = i - k + 1, j - k + 1, k
            lunghe = nuove
        # gli elementi troppo comuni non fanno partire un tratto, ma lo allungano
        while bi > da and bj > giu and a[bi - 1] == b[bj - 1]:
            bi, bj, bk = bi - 1, bj - 1, bk + 1
        while bi + bk < fino and bj + bk < su and a[bi + bk] == b[bj + bk]:
            bk += 1
        if bk:
            trovati.append((bi, bj, bk))
            finestre += [(da, bi, giu, bj), (bi + bk, fino, bj + bk, su)]
    uniti = []
    for i, j, k in sorted(trovati):
        if uniti and uniti[-1][0] + uniti[-1][2] == i and uniti[-1][1] + uniti[-1][2] == j:
            uniti[-1][2] += k
        else:
            uniti.append([i, j, k])
    return uniti


def passi(a, b, salta_comuni=True):
    fuori, i, j = [], 0, 0
    for x, y, k in [*_uguali(a, b, salta_comuni), (len(a), len(b), 0)]:
        if i < x or j < y:
            fuori.append(("replace" if i < x and j < y else "delete" if i < x else "insert", i, x, j, y))
        if k:
            fuori.append(("equal", x, x + k, y, y + k))
        i, j = x + k, y + k
    return fuori


def somiglianza(a, b, salta_comuni=True):
    tutti = len(a) + len(b)
    return 2.0 * sum(k for _, _, k in _uguali(a, b, salta_comuni)) / tutti if tutti else 1.0


def _gruppi(a, b, n):
    """I cambiamenti con ``n`` righe uguali attorno; chi e' vicino sta insieme."""
    tutti = passi(a, b)
    gruppi, ultimo = [], None
    for k, (tipo, i1, i2, j1, j2) in enumerate(tutti):
        if tipo == "equal":
            continue
        if ultimo is None or i1 - ultimo[2] > 2 * n:
            if ultimo is not None:
                m = min(n, len(a) - ultimo[2])
                gruppi[-1].append(("equal", ultimo[2], ultimo[2] + m, ultimo[4], ultimo[4] + m))
            m = min(n, i1 if ultimo is None else n)
            gruppi.append([("equal", i1 - m, i1, j1 - m, j1)])
        elif tutti[k - 1][0] == "equal":
            gruppi[-1].append(tutti[k - 1])
        gruppi[-1].append(tutti[k])
        ultimo = tutti[k]
    if ultimo is not None:
        m = min(n, len(a) - ultimo[2])
        gruppi[-1].append(("equal", ultimo[2], ultimo[2] + m, ultimo[4], ultimo[4] + m))
    return gruppi


def _testate(segni, nomi, date, lineterm):
    return [f"{s} {nome}" + (f"\t{data}" if data else "") + lineterm for s, nome, data in zip(segni, nomi, date)]


def unificato(a, b, fromfile="", tofile="", fromfiledate="", tofiledate="", n=3, lineterm="\n"):
    def tratto(da, fino):
        quante = fino - da
        return str(da + 1) if quante == 1 else f"{da + (quante > 0)},{quante}"

    fuori = []
    for g in _gruppi(a, b, n):
        if not fuori:
            fuori = _testate(("---", "+++"), (fromfile, tofile), (fromfiledate, tofiledate), lineterm)
        fuori.append(f"@@ -{tratto(g[0][1], g[-1][2])} +{tratto(g[0][3], g[-1][4])} @@{lineterm}")
        for tipo, i1, i2, j1, j2 in g:
            if tipo == "equal":
                fuori += [" " + r for r in a[i1:i2]]
            else:
                fuori += ["-" + r for r in a[i1:i2]] + ["+" + r for r in b[j1:j2]]
    return fuori


def contestuale(a, b, fromfile="", tofile="", fromfiledate="", tofiledate="", n=3, lineterm="\n"):
    def tratto(da, fino):
        return f"{da + 1},{fino}" if fino - da > 1 else str(fino)

    fuori = []
    for g in _gruppi(a, b, n):
        if not fuori:
            fuori = _testate(("***", "---"), (fromfile, tofile), (fromfiledate, tofiledate), lineterm)
        fuori.append("***************" + lineterm)
        fuori.append(f"*** {tratto(g[0][1], g[-1][2])} ****{lineterm}")
        if any(p[0] in ("replace", "delete") for p in g):
            for tipo, i1, i2, _, _ in g:
                fuori += [{"equal": "  ", "replace": "! ", "delete": "- ", "insert": ""}[tipo] + r for r in a[i1:i2]]
        fuori.append(f"--- {tratto(g[0][3], g[-1][4])} ----{lineterm}")
        if any(p[0] in ("replace", "insert") for p in g):
            for tipo, _, _, j1, j2 in g:
                fuori += [{"equal": "  ", "replace": "! ", "insert": "+ ", "delete": ""}[tipo] + r for r in b[j1:j2]]
    return fuori


def simili(parola, possibili, n=3, cutoff=0.6):
    if n <= 0 or not 0 <= cutoff <= 1:
        raise ValueError("n o cutoff non validi")
    voti = [(somiglianza(p, parola), p) for p in possibili]
    return [p for v, p in sorted((v for v in voti if v[0] >= cutoff), reverse=True)[:n]]
