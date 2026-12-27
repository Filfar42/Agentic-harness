SBAGLIATE = [
    ("mezzo centesimo in giu'", "riferimento", "promo[\"percento\"] + 100) // 200", "promo[\"percento\"] + 99) // 200"),
    ("il cumulabile impegna", "riferimento", "p[\"preso\"] = p[\"preso\"] or not cumula", "p[\"preso\"] = True"),
    ("cumulabile solo sui pezzi liberi", "riferimento", "for p in pezzi if cumula else liberi:", "for p in liberi:"),
    ("i gruppi partono dal meno caro", "riferimento", "key=lambda p: -p[\"ora\"])", "key=lambda p: p[\"ora\"])"),
    ("gli avanzi restano impegnati", "riferimento", "            for i in range(len(suoi) // promo", "            for p in suoi:\n                p[\"preso\"] = True\n            for i in range(len(suoi) // promo"),
    ("solo chi va a zero e' impegnato", "riferimento", "                suoi[i][\"preso\"] = True\n                if i % promo[\"prendi\"] >= promo[\"paga\"]:\n", "                if i % promo[\"prendi\"] >= promo[\"paga\"]:\n                    suoi[i][\"preso\"] = True\n"),
    ("insieme applicato una volta sola", "riferimento", "                for p in scelti:\n                    p[\"preso\"] = True\n", "                for p in scelti:\n                    p[\"preso\"] = True\n                break\n"),
    ("insieme anche se costa uguale", "riferimento", "or sconto <= 0:", "or sconto < 0:"),
    ("resti in ordine di elenco e non di scontrino", "riferimento", "_dividi(sconto, sorted(scelti, key=lambda p: p[\"n\"]))", "_dividi(sconto, scelti)"),
    ("centesimi mancanti ai primi", "riferimento", "key=lambda i: -quote[i][1])", "key=lambda i: 0)"),
    ("tutte le soglie insieme", "riferimento", "sconto = max((p[\"sconto\"] for p in promozioni if p[\"tipo\"] == \"soglia\" and totale >= p[\"minimo\"]), default=0)", "sconto = sum(p[\"sconto\"] for p in promozioni if p[\"tipo\"] == \"soglia\" and totale >= p[\"minimo\"])"),
    ("il buono abbassa il totale", "riferimento", "    usato = min(buono, totale)\n", "    usato = min(buono, totale)\n    totale, buono = totale - usato, buono - usato\n    usato = 0\n"),
]
