"""Un heap per lato; un ordine sul libro e' valido solo se il suo gettone e' ancora l'ultimo."""
import heapq
import itertools
from dataclasses import dataclass


@dataclass
class _Ordine:
    nome: str
    segno: int            # 1 compra, -1 vende
    resta: int
    prezzo: int
    tipo: str
    visibile: int
    conto: object
    fatta: int = 0
    mostrata: int = 0
    stato: str = "aperto"
    gettone: int = -1     # posto in coda; -1 se non e' sul libro


class Borsa:
    def __init__(self):
        self._tutti = {}
        self._code = {1: [], -1: []}
        self._conta = itertools.count()

    def _in_coda(self, o):
        o.gettone, o.stato = next(self._conta), "aperto"
        o.mostrata = o.resta if o.visibile is None else min(o.visibile, o.resta)
        # il migliore in cima: prezzo alto per chi compra, basso per chi vende
        heapq.heappush(self._code[o.segno], (-o.segno * o.prezzo, o.gettone, o))

    def _cima(self, segno):
        coda = self._code[segno]
        while coda and coda[0][2].gettone != coda[0][1]:
            heapq.heappop(coda)
        return coda[0][2] if coda else None

    @staticmethod
    def _incontra(segno, limite, x):
        return x is not None and (limite is None or segno * (limite - x.prezzo) >= 0)

    def _entra(self, o):
        cima = self._cima(-o.segno)
        if o.tipo == "solo_libro" and self._incontra(o.segno, o.prezzo, cima):
            o.stato = "rifiutato"
            return []
        if o.tipo == "tutto":
            c_e = sum(x.resta for _, g, x in self._code[-o.segno]
                      if g == x.gettone and self._incontra(o.segno, o.prezzo, x) and (o.conto is None or x.conto != o.conto))
            if c_e < o.resta:
                o.stato = "rifiutato"
                return []
        scambi = []
        while o.resta and self._incontra(o.segno, o.prezzo, x := self._cima(-o.segno)):
            if o.conto is not None and x.conto == o.conto:
                x.gettone, x.stato = -1, "annullato"
                continue
            q = min(o.resta, x.mostrata)
            o.resta, o.fatta = o.resta - q, o.fatta + q
            x.resta, x.fatta, x.mostrata = x.resta - q, x.fatta + q, x.mostrata - q
            scambi.append((x.nome, x.prezzo, q))
            if x.mostrata == 0:
                x.gettone, x.stato = -1, "eseguito"
                if x.resta:
                    self._in_coda(x)
        if not o.resta:
            o.stato = "eseguito"
        elif o.tipo in ("mercato", "subito"):
            o.stato = "annullato"
        else:
            self._in_coda(o)
        return scambi

    def inserisci(self, ordine, lato, quantita, prezzo=None, tipo="normale", visibile=None, conto=None):
        segno = {"compra": 1, "vende": -1}.get(lato)
        giusto = (ordine not in self._tutti and segno and quantita >= 1
                  and tipo in {"normale", "mercato", "subito", "tutto", "solo_libro"}
                  and (prezzo is None if tipo == "mercato" else prezzo is not None and prezzo >= 1)
                  and (visibile is None or (tipo == "normale" and 1 <= visibile <= quantita)))
        if not giusto:
            raise ValueError("ordine non valido")
        o = self._tutti[ordine] = _Ordine(ordine, segno, quantita, prezzo, tipo, visibile, conto)
        return self._entra(o)

    def _aperto(self, ordine):
        o = self._tutti[ordine]
        if o.gettone < 0:
            raise ValueError("l'ordine non e' aperto")
        return o

    def annulla(self, ordine):
        o = self._aperto(ordine)
        o.gettone, o.stato = -1, "annullato"

    def modifica(self, ordine, quantita, prezzo):
        o = self._aperto(ordine)
        if min(quantita, prezzo) < 1:
            raise ValueError("valori non validi")
        if (prezzo, max(quantita, o.resta)) == (o.prezzo, o.resta):
            o.resta, o.mostrata = quantita, min(quantita, o.mostrata)
            return []
        if o.tipo == "solo_libro" and self._incontra(o.segno, prezzo, self._cima(-o.segno)):
            raise ValueError("si scambierebbe subito")
        o.gettone, o.resta, o.prezzo = -1, quantita, prezzo
        return self._entra(o)

    def stato(self, ordine):
        o = self._tutti[ordine]
        return o.stato, o.fatta, o.resta if o.gettone >= 0 else 0

    def libro(self):
        fuori = {}
        for lato, segno in (("compra", 1), ("vende", -1)):
            livelli = {}
            for chiave, g, o in self._code[segno]:
                if g == o.gettone:
                    livelli[chiave] = livelli.get(chiave, 0) + o.mostrata
            fuori[lato] = [(-segno * k, livelli[k]) for k in sorted(livelli)]
        return fuori
