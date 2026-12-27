SBAGLIATE = [
    ("scambio al prezzo di chi arriva", "riferimento", "scambi.append((x[\"nome\"], prezzo, q))", "scambi.append((x[\"nome\"], o[\"prezzo\"] or prezzo, q))"),
    ("la nuova parte mostrata non va in fondo", "riferimento", "                self._togli(x)\n                if x[\"resta\"]:\n                    self._metti(x)", "                x[\"resta\"] or self._togli(x)\n                if x[\"resta\"]:\n                    self._metti(x)"),
    ("tutto non guarda le parti nascoste", "riferimento", "sum(x[\"resta\"] for p, livello", "sum(x[\"mostrata\"] for p, livello"),
    ("tutto conta anche il proprio conto", "riferimento", "if x[\"conto\"] is None or x[\"conto\"] != o[\"conto\"])", ")"),
    ("due senza conto non si scambiano", "riferimento", "if x[\"conto\"] is not None and x[\"conto\"] == o[\"conto\"]:", "if x[\"conto\"] == o[\"conto\"]:"),
    ("modificare in meno fa perdere il posto", "riferimento", "if prezzo == o[\"prezzo\"] and quantita <= o[\"resta\"]:", "if prezzo == o[\"prezzo\"] and quantita == o[\"resta\"]:"),
    ("modificare in piu' tiene il posto", "riferimento", "and quantita <= o[\"resta\"]:", "and True:"),
    ("modifica dimentica gli scambi di prima", "riferimento", "o.update(resta=quantita, prezzo=prezzo)", "o.update(resta=quantita, prezzo=prezzo, fatta=0)"),
    ("solo_libro modificato viene rifiutato", "riferimento", "        if o[\"tipo\"] == \"solo_libro\" and self._incrocia({**o, \"prezzo\": prezzo}):\n            raise ValueError\n", ""),
    ("residuo dichiarato anche se annullato", "riferimento", "o[\"resta\"] if o[\"stato\"] == \"aperto\" else 0", "o[\"resta\"]"),
    ("nome riusabile dopo la fine", "riferimento", "if ordine in self.ordini or lato", "if (ordine in self.ordini and self.ordini[ordine][\"stato\"] == \"aperto\") or lato"),
]
