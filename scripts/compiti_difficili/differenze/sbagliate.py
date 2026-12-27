SBAGLIATE = [
    ("elementi comuni mai saltati", "alternativa", "if salta_comuni and len(b) >= 200:", "if False:"),
    ("elementi comuni saltati anche in corto", "alternativa", "if salta_comuni and len(b) >= 200:", "if salta_comuni and len(b) >= 20:"),
    ("soglia dei comuni sbagliata di uno", "alternativa", "<= len(b) // 100 + 1", "<= len(b) // 100"),
    ("i comuni non allungano il tratto", "alternativa", "a[bi - 1] == b[bj - 1]", "a[bi - 1] in posti and a[bi - 1] == b[bj - 1]"),
    ("a parita' vince l'ultimo tratto", "alternativa", "if k > bk:", "if k >= bk:"),
    ("tratto unificato vuoto con la riga dopo", "alternativa", "f\"{da + (quante > 0)},{quante}\"", "f\"{da + 1},{quante}\""),
    ("una riga sola scritta con la virgola", "alternativa", "str(da + 1) if quante == 1 else ", ""),
    ("gruppi separati troppo presto", "alternativa", "i1 - ultimo[2] > 2 * n:", "i1 - ultimo[2] > n:"),
    ("contestuale con le due parti sempre scritte", "alternativa", "if any(p[0] in (\"replace\", \"delete\") for p in g):", "if True:"),
    ("simili a parita' in ordine alfabetico", "alternativa", "sorted((v for v in voti if v[0] >= cutoff), reverse=True)", "sorted((v for v in voti if v[0] >= cutoff), key=lambda v: (-v[0], v[1]))"),
    ("somiglianza con gli operandi scambiati", "alternativa", "(somiglianza(p, parola), p)", "(somiglianza(parola, p), p)"),
    ("intestazione anche senza differenze", "alternativa", "    fuori = []\n    for g in _gruppi(a, b, n):\n        if not fuori:\n            fuori = _testate((\"---\"", "    fuori = _testate((\"---\", \"+++\"), (fromfile, tofile), (fromfiledate, tofiledate), lineterm)\n    for g in _gruppi(a, b, n):\n        if not fuori:\n            fuori = _testate((\"---\""),
]
