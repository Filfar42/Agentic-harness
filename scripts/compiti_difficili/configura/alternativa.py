"""Da zero: prima le righe, poi i valori grezzi, infine i richiami."""


class _Lettore:
    def __init__(self, allow_no_value=False, delimiters=("=", ":"), comment_prefixes=("#", ";"), inline_comment_prefixes=None,
                 strict=True, empty_lines_in_values=True, default_section="DEFAULT"):
        self.muti, self.divisori = allow_no_value, tuple(delimiters)
        self.commenti, self.in_riga = tuple(comment_prefixes or ()), tuple(inline_comment_prefixes or ())
        self.severo, self.vuote, self.comune = strict, empty_lines_in_values, default_section

    def _senza_commento(self, riga):
        """``(testo utile, c'era un commento)``."""
        if riga.strip().startswith(self.commenti):
            return "", True
        inizi = [i for p in self.in_riga for i in range(len(riga))
                 if riga.startswith(p, i) and (i == 0 or riga[i - 1].isspace())]
        return (riga[:min(inizi)].strip(), True) if inizi else (riga.strip(), False)

    def _dividi(self, testo):
        """``(chiave, valore)`` al primo divisore, o None se la riga non va bene."""
        posti = [(testo.find(d), k, d) for k, d in enumerate(self.divisori) if d in testo]
        if not posti:
            return (testo, None) if self.muti else None
        i, _, d = min(posti)
        return testo[:i].rstrip(), testo[i + len(d):].strip()

    def grezzi(self, testo):
        comuni, sezioni, viste = {}, {}, set()
        qui = chiave = None
        rientro, sbagliata = 0, False
        righe = testo.split("\n")
        if righe[-1] == "":
            righe.pop()
        for riga in righe:
            utile, commento = self._senza_commento(riga)
            if not utile:
                if not self.vuote:
                    rientro = float("inf")
                elif not commento and qui is not None and chiave and qui[chiave] is not None:
                    qui[chiave].append("")
                continue
            spazi = len(riga) - len(riga.lstrip())
            if qui is not None and chiave and spazi > rientro:
                qui[chiave].append(utile)
                continue
            rientro = spazi
            fine = utile.rfind("]")
            if utile[0] == "[" and fine > 1:
                nome, chiave = utile[1:fine], None
                if nome in sezioni:
                    if self.severo:
                        raise ValueError(f"sezione {nome!r} doppia")
                    qui = sezioni[nome]
                elif nome == self.comune:
                    qui = comuni
                else:
                    qui = sezioni[nome] = {}
                sezione = nome
                continue
            if qui is None:
                raise ValueError("manca la prima sezione")
            coppia = self._dividi(utile)
            if coppia is None or not coppia[0]:
                sbagliata = True
                chiave = "" if coppia else chiave
                continue
            chiave = coppia[0].lower()
            if self.severo and (sezione, chiave) in viste:
                raise ValueError(f"chiave {chiave!r} doppia")
            viste.add((sezione, chiave))
            qui[chiave] = None if coppia[1] is None else [coppia[1]]
        if sbagliata:
            raise ValueError("riga non valida")
        for d in (comuni, *sezioni.values()):
            for k, v in d.items():
                if v is not None:
                    d[k] = "\n".join(v).rstrip()
        return comuni, sezioni


class _Valori:
    def __init__(self, comuni, sezioni, comune, modo):
        self.comuni, self.sezioni, self.comune, self.modo = comuni, sezioni, comune, modo

    def mappa(self, sezione):
        if sezione == self.comune:
            return self.comuni
        if sezione not in self.sezioni:
            raise ValueError(f"manca la sezione {sezione!r}")
        return {**self.comuni, **self.sezioni[sezione]}

    def risolvi(self, testo, mappa, livello=1):
        segno, apre, chiude = ("%", "(", ")s") if self.modo == "base" else ("$", "{", "}")
        if testo is None or self.modo is None:
            return testo
        if livello > 10:
            raise ValueError("troppi richiami uno dentro l'altro")
        fuori, i = [], 0
        while (j := testo.find(segno, i)) >= 0:
            fuori.append(testo[i:j])
            dopo = testo[j + 1:j + 2]
            if dopo == segno:
                fuori.append(segno)
                i = j + 2
                continue
            fine = testo.find(chiude[0], j + 2)
            if dopo != apre or fine <= j + 2 or not testo.startswith(chiude, fine):
                raise ValueError(f"richiamo scritto male: {testo[j:]!r}")
            nome, dove = testo[j + 2:fine], mappa
            if self.modo == "estesa" and ":" in nome:
                parti = nome.split(":")
                if len(parti) > 2:
                    raise ValueError("troppi due punti")
                nome, dove = parti[1], self.mappa(parti[0])
            if nome.lower() not in dove:
                raise ValueError(f"manca la chiave {nome!r}")
            valore = dove[nome.lower()]
            fuori.append(self.risolvi(valore, dove, livello + 1) if segno in valore else valore)
            i = fine + len(chiude)
        return "".join([*fuori, testo[i:]])


def leggi(testo, interpolazione="base", **opzioni):
    lettore = _Lettore(**opzioni)
    comuni, sezioni = lettore.grezzi(testo)
    valori = _Valori(comuni, sezioni, lettore.comune, interpolazione)
    return {s: {k: valori.risolvi(v, m) for k, v in m.items()} for s in sezioni for m in [valori.mappa(s)]}
