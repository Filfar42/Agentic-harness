def _controlla(righe, promozioni, buono):
    if buono < 0 or any(r["prezzo"] < 0 or r["iva"] < 0 or r["quantita"] < 1 for r in righe):
        raise ValueError
    for p in promozioni:
        giusta = {
            "percento": lambda: 0 <= p["percento"] <= 100,
            "quantita": lambda: 0 <= p["paga"] < p["prendi"],
            "insieme": lambda: p["codici"] and p["prezzo"] >= 0,
            "soglia": lambda: p["minimo"] >= 0 and p["sconto"] >= 0,
        }.get(p["tipo"], lambda: False)()
        if not giusta:
            raise ValueError


def _dividi(sconto, pezzi):
    """Toglie ``sconto`` dai pezzi (in ordine di scontrino) in proporzione al prezzo."""
    totale = sum(p["ora"] for p in pezzi)
    if not totale:
        return
    quote = [divmod(sconto * p["ora"], totale) for p in pezzi]
    mancano = sconto - sum(q for q, _ in quote)
    primi = sorted(range(len(pezzi)), key=lambda i: -quote[i][1])[:mancano]
    for i, p in enumerate(pezzi):
        p["ora"] -= quote[i][0] + (i in primi)


def scontrino(righe, promozioni=(), buono=0):
    _controlla(righe, promozioni, buono)
    pezzi = [{"n": 0, "codice": r["codice"], "categoria": r["categoria"], "ora": r["prezzo"], "iva": r["iva"], "preso": False}
             for r in righe for _ in range(r["quantita"])]
    for n, p in enumerate(pezzi):
        p["n"] = n
    prima = sum(p["ora"] for p in pezzi)
    for promo in promozioni:
        liberi = [p for p in pezzi if not p["preso"]]
        if promo["tipo"] == "percento":
            cumula = promo.get("cumulabile")
            for p in pezzi if cumula else liberi:
                if promo["categoria"] in (None, p["categoria"]):
                    p["ora"] -= (2 * p["ora"] * promo["percento"] + 100) // 200
                    p["preso"] = p["preso"] or not cumula
        elif promo["tipo"] == "quantita":
            suoi = sorted((p for p in liberi if promo["categoria"] in (None, p["categoria"])), key=lambda p: -p["ora"])
            for i in range(len(suoi) // promo["prendi"] * promo["prendi"]):
                suoi[i]["preso"] = True
                if i % promo["prendi"] >= promo["paga"]:
                    suoi[i]["ora"] = 0
        elif promo["tipo"] == "insieme":
            while True:
                scelti = []
                for codice in promo["codici"]:
                    scelti += [p for p in pezzi if not p["preso"] and p["codice"] == codice and p not in scelti][:1]
                sconto = sum(p["ora"] for p in scelti) - promo["prezzo"]
                if len(scelti) < len(promo["codici"]) or sconto <= 0:
                    break
                _dividi(sconto, sorted(scelti, key=lambda p: p["n"]))
                for p in scelti:
                    p["preso"] = True
    totale = sum(p["ora"] for p in pezzi)
    sconto = max((p["sconto"] for p in promozioni if p["tipo"] == "soglia" and totale >= p["minimo"]), default=0)
    _dividi(min(sconto, totale), pezzi)
    totale = sum(p["ora"] for p in pezzi)
    iva = {}
    for p in pezzi:
        iva[p["iva"]] = iva.get(p["iva"], 0) + p["ora"]
    for a, lordo in iva.items():
        imponibile = (200 * lordo + 100 + a) // (2 * (100 + a))
        iva[a] = (imponibile, lordo - imponibile)
    usato = min(buono, totale)
    return {"pezzi": [(p["codice"], p["ora"]) for p in pezzi], "totale": totale, "sconto": prima - totale, "iva": iva,
            "da_pagare": totale - usato, "buono_residuo": buono - usato}
