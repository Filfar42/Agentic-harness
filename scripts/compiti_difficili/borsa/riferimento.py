TIPI = ("normale", "mercato", "subito", "tutto", "solo_libro")


class Borsa:
    """Per ogni lato: prezzo -> {nome: ordine}, dove l'ordine del dizionario e' quello della coda."""

    def __init__(self):
        self.ordini = {}
        self.lati = {"compra": {}, "vende": {}}

    # --- libro ---
    def _migliore(self, lato):
        livelli = self.lati[lato]
        return (max if lato == "compra" else min)(livelli) if livelli else None

    def _togli(self, o):
        livello = self.lati[o["lato"]][o["prezzo"]]
        del livello[o["nome"]]
        if not livello:
            del self.lati[o["lato"]][o["prezzo"]]

    def _metti(self, o):
        o["mostrata"] = min(o["visibile"] or o["resta"], o["resta"])
        self.lati[o["lato"]].setdefault(o["prezzo"], {})[o["nome"]] = o

    @staticmethod
    def _va_bene(o, prezzo):
        if o["prezzo"] is None:
            return True
        return prezzo <= o["prezzo"] if o["lato"] == "compra" else prezzo >= o["prezzo"]

    # --- arrivo ---
    def _incrocia(self, o):
        p = self._migliore("vende" if o["lato"] == "compra" else "compra")
        return p is not None and self._va_bene(o, p)

    def _basta(self, o):
        contro = self.lati["vende" if o["lato"] == "compra" else "compra"]
        return o["resta"] <= sum(x["resta"] for p, livello in contro.items() if self._va_bene(o, p)
                                 for x in livello.values() if x["conto"] is None or x["conto"] != o["conto"])

    def _arriva(self, o):
        if (o["tipo"] == "tutto" and not self._basta(o)) or (o["tipo"] == "solo_libro" and self._incrocia(o)):
            o["stato"] = "rifiutato"
            return []
        contro, scambi = "vende" if o["lato"] == "compra" else "compra", []
        while o["resta"] and self._incrocia(o):
            prezzo = self._migliore(contro)
            x = next(iter(self.lati[contro][prezzo].values()))
            if x["conto"] is not None and x["conto"] == o["conto"]:
                self._togli(x)
                x["stato"] = "annullato"
                continue
            q = min(o["resta"], x["mostrata"])
            for y in (o, x):
                y["resta"] -= q
                y["fatta"] += q
            x["mostrata"] -= q
            scambi.append((x["nome"], prezzo, q))
            if not x["mostrata"]:
                self._togli(x)
                if x["resta"]:
                    self._metti(x)
                else:
                    x["stato"] = "eseguito"
        if not o["resta"]:
            o["stato"] = "eseguito"
        elif o["tipo"] in ("normale", "solo_libro"):
            o["stato"] = "aperto"
            self._metti(o)
        else:
            o["stato"] = "annullato"
        return scambi

    def inserisci(self, ordine, lato, quantita, prezzo=None, tipo="normale", visibile=None, conto=None):
        if ordine in self.ordini or lato not in self.lati or tipo not in TIPI or quantita < 1:
            raise ValueError
        if (prezzo is None) != (tipo == "mercato") or (prezzo is not None and prezzo < 1):
            raise ValueError
        if visibile is not None and (tipo != "normale" or not 1 <= visibile <= quantita):
            raise ValueError
        o = self.ordini[ordine] = {"nome": ordine, "lato": lato, "resta": quantita, "prezzo": prezzo, "tipo": tipo,
                                   "visibile": visibile, "conto": conto, "fatta": 0, "mostrata": 0}
        return self._arriva(o)

    # --- il resto ---
    def _aperto(self, ordine):
        o = self.ordini[ordine]
        if o["stato"] != "aperto":
            raise ValueError
        return o

    def annulla(self, ordine):
        o = self._aperto(ordine)
        self._togli(o)
        o["stato"] = "annullato"

    def modifica(self, ordine, quantita, prezzo):
        o = self._aperto(ordine)
        if quantita < 1 or prezzo < 1:
            raise ValueError
        if prezzo == o["prezzo"] and quantita <= o["resta"]:
            o["resta"] = quantita
            o["mostrata"] = min(o["mostrata"], quantita)
            return []
        if o["tipo"] == "solo_libro" and self._incrocia({**o, "prezzo": prezzo}):
            raise ValueError
        self._togli(o)
        o.update(resta=quantita, prezzo=prezzo)
        return self._arriva(o)

    def stato(self, ordine):
        o = self.ordini[ordine]
        return o["stato"], o["fatta"], o["resta"] if o["stato"] == "aperto" else 0

    def libro(self):
        return {lato: [(p, sum(o["mostrata"] for o in livelli[p].values())) for p in sorted(livelli, reverse=lato == "compra")]
                for lato, livelli in self.lati.items()}
