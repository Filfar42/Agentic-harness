SBAGLIATE = [
    ("giorno e settimana sempre insieme", "riferimento", "uno_basta = testi[2][0] != \"*\" and testi[4][0] != \"*\"", "uno_basta = False"),
    ("*/2 conta come un campo scritto", "riferimento", "testi[2][0] != \"*\" and testi[4][0] != \"*\"", "testi[2] != \"*\" and testi[4] != \"*\""),
    ("il passo ricomincia dopo il giro", "riferimento", "            valori.update(elenco[::int(m[4] or 1)])", "            n = int(m[4] or 1)\n            valori.update([v for v in elenco if (v - elenco[0]) % n == 0])"),
    ("a/n vale solo a", "riferimento", "else alto if m[4] else a", "else a"),
    ("W esce dal mese all'inizio", "riferimento", "timedelta(days=-1 if a > 1 else 2)", "timedelta(days=-1)"),
    ("W alla fine del mese torna di un giorno solo", "riferimento", "timedelta(days=1 if a < ultimo else -2)", "timedelta(days=1 if a < ultimo else -1)"),
    ("W oltre la fine del mese vale l'ultimo", "riferimento", "    if a > ultimo:\n        return False\n", "    a = min(a, ultimo)\n"),
    ("L-n sbagliato di uno", "riferimento", "g.day == ultimo - a", "g.day == ultimo - max(a - 1, 0)"),
    ("# conta le settimane dal lunedi'", "riferimento", "(g.day - 1) // 7 + 1 == k", "(g.day + date(g.year, g.month, 1).weekday() - 1) // 7 + 1 == k"),
    ("comprende l'istante di partenza", "riferimento", "if t > dopo:", "if t >= dopo.replace(second=0, microsecond=0):"),
    ("7 accettato come domenica", "riferimento", "    if t in nomi:\n        return nomi[t]\n", "    if t in nomi:\n        return nomi[t]\n    if t == \"7\" and campo == 4:\n        return 0\n"),
]
