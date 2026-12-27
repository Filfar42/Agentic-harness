SBAGLIATE = [
    ("i primi 15 minuti si scalano sempre", "riferimento", "range(0, durata if durata > 15 else 0, 30)", "range(0, durata - 15, 30)"),
    ("sabato festivo a tariffa di sabato", "riferimento", "    if t.weekday() == 6 or", "    if t.weekday() == 5:\n        return 90\n    if t.weekday() == 6 or"),
    ("Pasquetta dimenticata", "riferimento", " or t.date() == pasqua(t.year) + timedelta(1)", ""),
    ("il giorno dell'abbonamento dopo mezzanotte e' quello nuovo", "riferimento", "(t.weekday() - 1) % 7 in giorni", "t.weekday() in giorni"),
    ("fascia di 24 ore vuota", "riferimento", "if inizio < fine:", "if inizio <= fine:"),
    ("il tetto della notte riparte a mezzanotte", "riferimento", "notte = (t - timedelta(hours=8)).date()", "notte = t.date()"),
    ("il tetto della notte riparte con la giornata", "riferimento", "notte = (t - timedelta(hours=8)).date()", "notte = (t - timedelta(hours=8)).date(), len(giornate)"),
    ("le frazioni gratis consumano il tetto della notte", "riferimento", "        if minuto < gratis or _coperta(t, abbonamenti):\n            continue\n", "        if minuto < gratis or _coperta(t, abbonamenti):\n            if _prezzo(t) == 30:\n                n = (t - timedelta(hours=8)).date()\n                notti[n] = min(200, notti.get(n, 0) + 30)\n            continue\n"),
    ("giornate senza costo saltate", "riferimento", "giornate = [min(g, 1000) for g in giornate]", "giornate = [min(g, 1000) for g in giornate if g]"),
    ("settimana senza tetto", "riferimento", "min(sum(giornate[i:i + 7]), 4500)", "sum(giornate[i:i + 7])"),
    ("secondi contati nella durata", "riferimento", "(t.replace(second=0, microsecond=0) for t in (ingresso, uscita))", "(ingresso, uscita)"),
    ("le 20:00 ancora giorno", "riferimento", "t.time() < time(20)", "t.time() <= time(20)"),
]
