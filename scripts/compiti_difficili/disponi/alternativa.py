"""Da zero: ogni valore diventa una stringa, sapendo da che colonna parte e quanto deve lasciare in fondo."""
import functools


def _prima(a, b):
    try:
        return -1 if a < b else 1 if b < a else 0
    except TypeError:
        ta, tb = str(type(a)), str(type(b))
        return -1 if ta < tb else 1 if tb < ta else 0


_chiave = functools.cmp_to_key(_prima)


def _gruppi(testo):
    """Il testo a pezzi: caratteri non bianchi con i bianchi che li seguono."""
    pezzi, i = [], 0
    while i < len(testo):
        j = i
        while j < len(testo) and not testo[j].isspace():
            j += 1
        while j < len(testo) and testo[j].isspace():
            j += 1
        pezzi.append(testo[i:j])
        i = j
    return pezzi


class _Disposizione:
    def __init__(self, indent, width, depth, compact, sort_dicts, underscore_numbers):
        self.passo, self.largo, self.fondo = indent, width, depth
        self.stretto, self.ordina, self.trattini = compact, sort_dicts, underscore_numbers

    def voci(self, d):
        return sorted(d.items(), key=lambda v: _chiave(v[0])) if self.ordina else list(d.items())

    def riga(self, v, livello):
        """Il valore su una riga sola."""
        t = type(v)
        if t is int and self.trattini:
            return format(v, "_d")
        if t not in (dict, list, tuple) or not v:
            return repr(v)
        a, b = {dict: "{}", list: "[]", tuple: "()"}[t]
        if self.fondo and livello >= self.fondo:
            return a + ("...," if t is tuple and len(v) == 1 else "...") + b
        if t is dict:
            dentro = [self.riga(k, livello + 1) + ": " + self.riga(x, livello + 1) for k, x in self.voci(v)]
        else:
            dentro = [self.riga(x, livello + 1) for x in v]
        return a + ", ".join(dentro) + ("," if t is tuple and len(v) == 1 else "") + b

    def scrivi(self, v, colonna, dopo, livello):
        corta = self.riga(v, livello)
        if len(corta) <= self.largo - colonna - dopo:
            return corta
        t = type(v)
        rientro = " " * max(self.passo - 1, 0)
        if t is dict:
            return "{" + rientro + self._dizionario(v, colonna + self.passo, dopo + 1, livello + 1) + "}"
        if t is list:
            return "[" + self._elenco(v, colonna, dopo + 1, livello + 1) + "]"
        if t is tuple:
            fine = ",)" if len(v) == 1 else ")"
            return "(" + self._elenco(v, colonna, dopo + len(fine), livello + 1) + fine
        if t in (set, frozenset) and v:
            apre, chiude = ("{", "}") if t is set else ("frozenset({", "})")
            return apre + self._elenco(sorted(v, key=_chiave), colonna + len(apre) - 1, dopo + len(chiude), livello + 1) + chiude
        if t is str and v:
            return self._testo(v, colonna, dopo, livello == 0)
        if t is bytes and len(v) > 4:
            return self._byte(v, colonna, dopo, livello == 0)
        return corta

    def _dizionario(self, d, colonna, dopo, livello):
        voci, fuori = self.voci(d), []
        for i, (k, v) in enumerate(voci):
            chiave = self.riga(k, livello) + ": "
            fuori.append(chiave + self.scrivi(v, colonna + len(chiave), dopo if i == len(voci) - 1 else 1, livello))
        return (",\n" + " " * colonna).join(fuori)

    def _elenco(self, valori, colonna, dopo, livello):
        colonna += self.passo
        acapo = ",\n" + " " * colonna
        intera = self.largo - colonna + 1
        fuori, resta, separa = [" " * (self.passo - 1)] if self.passo > 1 else [], intera, ""
        for i, v in enumerate(valori):
            ultimo = i == len(valori) - 1
            if ultimo:
                intera -= dopo
                resta -= dopo
            if self.stretto:
                corta = self.riga(v, livello)
                if resta < len(corta) + 2:
                    resta = intera
                    separa = separa and acapo
                if resta >= len(corta) + 2:
                    resta -= len(corta) + 2
                    fuori += [separa, corta]
                    separa = ", "
                    continue
            fuori += [separa, self.scrivi(v, colonna, dopo if ultimo else 1, livello)]
            separa = acapo
        return "".join(fuori)

    def _testo(self, testo, colonna, dopo, fuori_da_tutto):
        if fuori_da_tutto:
            colonna, dopo = colonna + 1, dopo + 1
        largo, pezzi = self.largo - colonna, []
        righe = testo.splitlines(True)
        for i, riga in enumerate(righe):
            fine = dopo if i == len(righe) - 1 else 0
            if len(repr(riga)) <= largo - fine:
                pezzi.append(repr(riga))
                continue
            gruppi, corrente = _gruppi(riga), ""
            for j, g in enumerate(gruppi):
                tetto = largo - (fine if j == len(gruppi) - 1 else 0)
                if corrente and len(repr(corrente + g)) > tetto:
                    pezzi.append(repr(corrente))
                    corrente = ""
                corrente += g
            pezzi.append(repr(corrente))
        if len(pezzi) == 1:
            return repr(righe[-1])
        unito = ("\n" + " " * colonna).join(pezzi)
        return "(" + unito + ")" if fuori_da_tutto else unito

    def _byte(self, dati, colonna, dopo, fuori_da_tutto):
        if fuori_da_tutto:
            colonna, dopo = colonna + 1, dopo + 1
        largo, pezzi, corrente = self.largo - colonna, [], b""
        for i in range(0, len(dati), 4):
            # pprint toglie il posto in fondo solo per un ultimo pezzo piu' corto di 4
            tetto = largo - (dopo if i == len(dati) // 4 * 4 else 0)
            if corrente and len(repr(corrente + dati[i:i + 4])) > tetto:
                pezzi.append(repr(corrente))
                corrente = b""
            corrente += dati[i:i + 4]
        unito = ("\n" + " " * colonna).join([*pezzi, repr(corrente)])
        return "(" + unito + ")" if fuori_da_tutto else unito


def disponi(oggetto, indent=1, width=80, depth=None, *, compact=False, sort_dicts=True, underscore_numbers=False):
    if indent < 0 or (depth is not None and depth <= 0) or not width:
        raise ValueError("opzioni non valide")
    return _Disposizione(indent, width, depth, compact, sort_dicts, underscore_numbers).scrivi(oggetto, 0, 0, 0)
