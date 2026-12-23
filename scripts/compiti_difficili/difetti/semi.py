"""I difetti seminati: nome -> (testo giusto, testo sbagliato). Il modello non li vede."""

DIFETTI = {
    "mesi_dalla_precedente": (
        "        k = 0\n        while True:\n            yield aggiungi_mesi(inizio, k * passo * (12 if ogni == \"anno\" else 1))\n            k += 1\n",
        "        giorno = inizio\n        while True:\n            yield giorno\n            giorno = aggiungi_mesi(giorno, passo * (12 if ogni == \"anno\" else 1))\n"),
    "sottrai_resto": ("            inizio = torna\n            if inizio >= fine:\n                break\n        if inizio < fine:\n",
                      "            inizio = max(torna, fine) if via > inizio else torna\n            if inizio >= fine:\n                break\n        if inizio < fine:\n"),
    "pasqua_secolo": ("    f = (b + 8) // 25\n", "    f = 1\n"),
    "san_francesco": (" and giorno.year >= 2026:", ":"),
    "patrono_nel_sabato": ("    if festivo(giorno, patrono):\n", "    if festivo(giorno):\n"),
    "zero_lavorativi": ("    if n == 0:\n        while not lavorativo(giorno, **opzioni):\n            giorno += UN_GIORNO\n        return giorno\n", ""),
    "conta_rovescio": ("        return -conta_lavorativi(a, da, **opzioni)\n", "        return -conta_lavorativi(a, da)\n"),
    "anno_iso": ("    return iso[0], iso[1]\n", "    return giorno.year, iso[1]\n"),
    "ennesimo_dalla_fine": (" if 1 <= numero <= ultimo else None", " if numero <= ultimo else None"),
    "settimane_alterne": ("        lunedi = inizio - timedelta(days=inizio.weekday())\n        while True:\n            for g in giorni:\n                giorno = lunedi + timedelta(days=g)\n",
                          "        lunedi = inizio\n        while True:\n            for g in sorted((g - inizio.weekday()) % 7 for g in giorni):\n                giorno = lunedi + timedelta(days=g)\n"),
    "salta_non_conta": ("    for k, giorno in enumerate(_grezze(regola)):\n", "    for k, giorno in enumerate(g for g in _grezze(regola) if g not in salta):\n"),
    "margine": ("    margine = timedelta(days=15)\n", "    margine = timedelta(days=1)\n"),
    "si_toccano": ("        if fusi and inizio <= fusi[-1][1]:\n", "        if fusi and inizio < fusi[-1][1]:\n"),
    "contenuto": ("max(fusi[-1][1], fine)", "fine"),
    "minimo_uguale": (" if f - i >= minimo]", " if f - i > minimo]"),
    "durata_negativa": ("    durata = timedelta(hours=float(ore or h or 0), minutes=int(minuti or mm or 0))\n    return -durata if segno else durata\n",
                        "    return timedelta(hours=float(segno + (ore or h or \"0\")), minutes=int(minuti or mm or 0))\n"),
    "minuti_59": ("([0-5][0-9])", "([0-9]{1,2})"),
    "mezzo_minuto": ("    minuti = int((secondi + 30) // 60)\n", "    minuti = round(secondi / 60)\n"),
    "meno_zero": (" and minuti else \"\"", " else \"\""),
    "prima_sabato": ("        if not lavorativo(giorno):\n            if modo", "        if festivo(giorno):\n            if modo"),
}


def applica(sorgente, nomi):
    for n in nomi:
        giusto, sbagliato = DIFETTI[n]
        if sorgente.count(giusto) != 1:
            raise ValueError(n)
        sorgente = sorgente.replace(giusto, sbagliato)
    return sorgente
