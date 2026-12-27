class Magazzino:
    def __init__(self):
        self.oggi = 0
        self.lotti = {}    # prodotto -> {lotto: [scadenza, arrivo, liberi]}
        self.ordini = {}   # nome -> {eta, priorita, righe, stato, presi {(prodotto, lotto): n}}
        self.attese = {}   # prodotto -> ordini in attesa che lo vogliono

    def _coda(self, prodotto):
        lotti = self.lotti.get(prodotto, {})
        return sorted(lotti, key=lambda n: (lotti[n][0] is None, lotti[n][0] or 0, lotti[n][1]))

    def disponibile(self, prodotto):
        return sum(v[2] for v in self.lotti.get(prodotto, {}).values())

    def _prendi(self, o, mancano):
        if any(self.disponibile(p) < q for p, q in mancano.items()):
            return False
        for p, q in mancano.items():
            for n in self._coda(p):
                k = min(q, self.lotti[p][n][2])
                if k:
                    self.lotti[p][n][2] -= k
                    o["presi"][p, n] = o["presi"].get((p, n), 0) + k
                    q -= k
        return True

    def _cambia(self, nome, stato):
        o = self.ordini[nome]
        o["stato"] = stato
        for p in o["righe"]:
            s = self.attese.setdefault(p, set())
            s.add(nome) if stato == "in attesa" else s.discard(nome)

    def _libera(self, o):
        for (p, n), q in o["presi"].items():
            self.lotti[p][n][2] += q
        o["presi"] = {}

    def _riprova(self, prodotti):
        nomi = set().union(*(self.attese.get(p, set()) for p in prodotti)) if prodotti else set()
        for nome in sorted(nomi, key=lambda n: (-self.ordini[n]["priorita"], self.ordini[n]["eta"])):
            if self._prendi(self.ordini[nome], self.ordini[nome]["righe"]):
                self._cambia(nome, "pronto")

    def carica(self, prodotto, lotto, quantita, scadenza=None):
        if quantita < 1 or (scadenza is not None and scadenza < self.oggi):
            raise ValueError
        lotti = self.lotti.get(prodotto, {})
        if lotto in lotti and lotti[lotto][0] != scadenza:
            raise ValueError
        self.lotti.setdefault(prodotto, lotti).setdefault(lotto, [scadenza, len(lotti), 0])[2] += quantita
        self._riprova([prodotto])

    def ordina(self, ordine, righe, priorita=0):
        if ordine in self.ordini or not righe or any(q < 1 for q in righe.values()):
            raise ValueError
        o = self.ordini[ordine] = {"eta": len(self.ordini), "priorita": priorita, "righe": dict(righe), "presi": {}}
        self._cambia(ordine, "pronto" if self._prendi(o, righe) else "in attesa")
        return o["stato"]

    def spedisci(self, ordine):
        o = self.ordini[ordine]
        if o["stato"] != "pronto":
            raise ValueError
        o["stato"] = "spedito"
        presi, o["presi"] = o["presi"], {}
        return [(p, n, presi[p, n]) for p in sorted(o["righe"]) for n in self._coda(p) if (p, n) in presi]

    def annulla(self, ordine):
        o = self.ordini[ordine]
        if o["stato"] not in ("pronto", "in attesa"):
            raise ValueError
        prodotti = {p for p, _ in o["presi"]}
        self._libera(o)
        self._cambia(ordine, "annullato")
        self._riprova(prodotti)

    def avanza(self, giorni):
        if giorni < 1:
            raise ValueError
        self.oggi += giorni
        scaduti = {(p, n) for p, ls in self.lotti.items() for n, v in ls.items() if v[0] is not None and v[0] < self.oggi}
        for p, n in scaduti:
            self.lotti[p][n][2] = 0
        colpiti, liberati = [], set()
        for nome, o in self.ordini.items():
            persi = {}
            for k in [k for k in o["presi"] if k in scaduti]:
                persi[k[0]] = persi.get(k[0], 0) + o["presi"].pop(k)
            if persi:
                colpiti.append((nome, o, persi))
        for nome, o, persi in colpiti:
            if not self._prendi(o, persi):
                liberati |= {p for p, _ in o["presi"]} | set(o["righe"])
                self._libera(o)
                self._cambia(nome, "in attesa")
        self._riprova(liberati)

    def stato(self, ordine):
        return self.ordini[ordine]["stato"]

    def giacenza(self, prodotto):
        pren = {}
        for o in self.ordini.values():
            for (p, n), q in o["presi"].items():
                if p == prodotto:
                    pren[n] = pren.get(n, 0) + q
        return {n: (v[2], pren.get(n, 0)) for n, v in self.lotti.get(prodotto, {}).items() if v[2] or pren.get(n)}
