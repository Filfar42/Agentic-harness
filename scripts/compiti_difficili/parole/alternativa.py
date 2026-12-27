"""Da zero: un gettone alla volta, guardando avanti nel testo."""
import string

LETTERE = string.ascii_letters + string.digits + "_"
SICURI = set(LETTERE + "@%+=:,./-")


class _Lettore:
    def __init__(self, testo, posix, punteggiatura, whitespace=" \t\r\n", whitespace_split=False,
                 commenters="#", quotes="'\"", escape="\\", escapedquotes='"'):
        self.t, self.i, self.posix = testo, 0, posix
        self.punti = "();<>|&" if punteggiatura is True else (punteggiatura or "")
        self.parola = set(LETTERE)
        if self.punti:
            self.parola |= set("~-./*?=")
            self.parola -= set(self.punti)
        self.bianchi, self.larga, self.commenti = whitespace, whitespace_split, commenters
        self.virgolette, self.fuga, self.fuggite = quotes, escape, escapedquotes

    def _salta_riga(self):
        fine = self.t.find("\n", self.i)
        self.i = len(self.t) if fine < 0 else fine + 1

    def _fuggito(self, dentro=""):
        """Dopo un carattere di fuga, gia' consumato."""
        barra = self.t[self.i - 1]
        if self.i >= len(self.t):
            raise ValueError("manca il carattere dopo la fuga")
        c = self.t[self.i]
        self.i += 1
        return barra + c if dentro and c not in (barra, dentro) else c

    def _virgolettato(self, q):
        """Dopo le virgolette aperte: il contenuto, fino alla chiusura compresa."""
        pezzi = []
        while True:
            if self.i >= len(self.t):
                raise ValueError("virgolette non chiuse")
            c = self.t[self.i]
            self.i += 1
            if c == q:
                return "".join(pezzi)
            if self.posix and c in self.fuga and q in self.fuggite:
                pezzi.append(self._fuggito(q))
            else:
                pezzi.append(c)

    def _punti(self):
        pezzi = []
        while self.i < len(self.t):
            c = self.t[self.i]
            if pezzi and c in self.commenti:
                # senza posix il gettone continua anche dopo un commento
                self._salta_riga()
                if self.posix:
                    break
            elif c in self.punti and not (pezzi and c in self.bianchi):
                pezzi.append(c)
                self.i += 1
            else:
                break
        return "".join(pezzi)

    def prossimo(self):
        """Il gettone, o None alla fine."""
        t = self.t
        while self.i < len(t):
            c = t[self.i]
            if c in self.bianchi:
                self.i += 1
            elif c in self.commenti:
                self._salta_riga()
            elif self.posix and c in self.fuga or c in self.parola:
                return self._corpo()
            elif c in self.punti:
                return self._punti()
            elif c in self.virgolette:
                if self.posix:
                    return self._corpo()
                self.i += 1
                return c + self._virgolettato(c) + c
            elif self.larga:
                return self._corpo()
            else:
                self.i += 1
                return c
        return None

    def _corpo(self):
        pezzi, primo, t = [], True, self.t
        while self.i < len(t):
            c = t[self.i]
            if not primo and c in self.bianchi:
                self.i += 1
                break
            if not primo and c in self.commenti:
                self._salta_riga()
                if self.posix:
                    break
                continue
            if self.posix and c in self.virgolette:
                self.i += 1
                pezzi.append(self._virgolettato(c))
            elif self.posix and c in self.fuga:
                self.i += 1
                pezzi.append(self._fuggito())
            elif primo or c in self.parola or c in self.virgolette or (self.larga and c not in self.punti):
                self.i += 1
                pezzi.append(c)
            else:
                break
            primo = False
        return "".join(pezzi)


def gettoni(testo, posix=False, punteggiatura=False, **attributi):
    lettore, fuori = _Lettore(testo, posix, punteggiatura, **attributi), []
    while (g := lettore.prossimo()) is not None:
        fuori.append(g)
    return fuori


def dividi(testo, commenti=False, posix=True):
    return gettoni(testo, posix, whitespace_split=True, **({} if commenti else {"commenters": ""}))


def unisci(parti):
    return " ".join(p if p and set(p) <= SICURI else "'" + p.replace("'", "'\"'\"'") + "'" for p in parti)
