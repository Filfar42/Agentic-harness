SBAGLIATE = [
    ("l'ultimo elemento ignora le parentesi che lo seguono", "alternativa", "self.scrivi(v, colonna, dopo if ultimo else 1, livello)", "self.scrivi(v, colonna, 1, livello)"),
    ("compatto senza contare la chiusura", "alternativa", "                intera -= dopo\n                resta -= dopo", "                pass"),
    ("dizionari sempre ordinati", "alternativa", "if self.ordina else list(d.items())", "if True else []"),
    ("testi lunghi mai spezzati", "alternativa", "if t is str and v:", "if False:"),
    ("a capo del testo non rispettati", "alternativa", "righe = testo.splitlines(True)", "righe = [testo]"),
    ("byte mai spezzati", "alternativa", "if t is bytes and len(v) > 4:", "if False:"),
    ("niente parentesi al testo piu' esterno", "alternativa", "return self._testo(v, colonna, dopo, livello == 0)", "return self._testo(v, colonna, dopo, False)"),
    ("insiemi nell'ordine di Python", "alternativa", "self._elenco(sorted(v, key=_chiave),", "self._elenco(v,"),
    ("frozenset rientrato come set", "alternativa", "colonna + len(apre) - 1, dopo", "colonna, dopo"),
    ("numeri separati anche senza opzione", "alternativa", "if t is int and self.trattini:", "if t is int:"),
    ("profondita' sbagliata di uno", "alternativa", "livello >= self.fondo", "livello > self.fondo"),
]
