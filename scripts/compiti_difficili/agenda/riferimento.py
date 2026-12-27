from datetime import datetime, timedelta

GIORNO = timedelta(days=1)


class _Serie:
    def __init__(self, inizio, durata, ogni, passo, giorni, volte, fino):
        self.primo, self.ora = inizio.date(), inizio.time()
        self.durata, self.ogni, self.passo, self.giorni = durata, ogni, passo, giorni
        self.volte, self.fino = volte, fino
        self.origine = self.primo       # da dove si contano passi e volte, anche dopo una divisione
        self.cambi = {}                 # giorno d'origine -> (inizio, durata), o None se cancellata

    def _nella_regola(self, g):
        """Il giorno torna con la ripetizione, senza guardare quando finisce."""
        o = self.origine
        if g < o:
            return False
        if self.ogni is None:
            return g == o
        if self.ogni == "giorno":
            return (g - o).days % self.passo == 0
        if self.ogni == "settimana":
            lunedi = o - o.weekday() * GIORNO
            return g.weekday() in self.giorni and (g - lunedi).days // 7 % self.passo == 0
        return g.day == o.day and ((g.year - o.year) * 12 + g.month - o.month) % self.passo == 0

    def ultimo(self):
        """L'ultimo giorno d'origine possibile, o None."""
        if self.volte is None:
            return self.fino
        g, n = self.origine, self.volte
        while True:
            n -= self._nella_regola(g)
            if not n:
                return g
            g += GIORNO

    def ferma(self):
        """Traduce ``volte`` in un ultimo giorno: da qui in poi conta solo quello."""
        self.fino, self.volte = self.ultimo(), None
        return self

    def c_e(self, g):
        return self.primo <= g and (self.fino is None or g <= self.fino) and self._nella_regola(g) and self.cambi.get(g, 1) is not None

    def volta(self, g):
        inizio, durata = self.cambi.get(g) or (datetime.combine(g, self.ora), self.durata)
        return inizio, inizio + durata

    def fra(self, da, a):
        """Le volte che toccano il periodo."""
        candidati = {g for g, c in self.cambi.items() if c}
        g = max(self.primo, (da - self.durata).date())
        ultimo = min(a.date(), self.fino or a.date())
        while g <= ultimo:
            candidati.add(g)
            g += GIORNO
        for g in candidati:
            if self.c_e(g):
                inizio, fine = self.volta(g)
                if inizio < a and fine > da:
                    yield inizio, fine


class Agenda:
    def __init__(self):
        self.serie = {}

    def aggiungi(self, nome, inizio, minuti, ogni=None, passo=1, giorni=None, volte=None, fino=None):
        if nome in self.serie or minuti < 1 or passo < 1 or ogni not in (None, "giorno", "settimana", "mese"):
            raise ValueError
        if ogni is None and (passo != 1 or volte is not None or fino is not None):
            raise ValueError
        if volte is not None and (volte < 1 or fino is not None):
            raise ValueError
        if fino is not None and fino < inizio.date():
            raise ValueError
        if giorni is not None and (ogni != "settimana" or not set(giorni) <= set(range(7)) or inizio.weekday() not in giorni):
            raise ValueError
        self.serie[nome] = _Serie(inizio, timedelta(minutes=minuti), ogni, passo, set(giorni or [inizio.weekday()]), volte, fino).ferma()
        if ogni is None:
            self.serie[nome].fino = inizio.date()

    def _volta(self, nome, giorno):
        s = self.serie[nome]
        if not s.c_e(giorno):
            raise KeyError(giorno)
        return s

    def sposta(self, nome, giorno, inizio, minuti=None):
        s = self._volta(nome, giorno)
        if minuti is not None and minuti < 1:
            raise ValueError
        prima, dopo = s.volta(giorno)
        s.cambi[giorno] = (inizio, dopo - prima if minuti is None else timedelta(minutes=minuti))

    def cancella(self, nome, giorno=None):
        if giorno is None:
            del self.serie[nome]
        else:
            self._volta(nome, giorno).cambi[giorno] = None

    def da_qui(self, nome, giorno, nuovo, ora):
        s = self._volta(nome, giorno)
        if nuovo in self.serie:
            raise ValueError
        n = _Serie(datetime.combine(giorno, ora), s.durata, s.ogni, s.passo, s.giorni, None, s.fino)
        n.origine = s.origine
        n.cambi = {g: c for g, c in s.cambi.items() if g >= giorno}
        self.serie[nuovo] = n
        if giorno == s.primo:
            del self.serie[nome]
        else:
            s.fino = giorno - GIORNO
            s.cambi = {g: c for g, c in s.cambi.items() if g < giorno}

    def eventi(self, da, a):
        if a <= da:
            raise ValueError
        return sorted((i, f, nome) for nome, s in self.serie.items() for i, f in s.fra(da, a))

    def conflitti(self, da, a):
        tutti, fuori = self.eventi(da, a), []
        for k, (i, f, nome) in enumerate(tutti):
            for i2, f2, altro in tutti[k + 1:]:
                if i2 >= f:
                    break
                x, y = max(i, i2), min(f, f2)
                if x < a and y > da:
                    fuori.append((x, y, *sorted((nome, altro))))
        return sorted(fuori)

    def liberi(self, da, a, minuti, dalle, alle):
        if a <= da or dalle >= alle:
            raise ValueError
        fuori, g = [], da.date()
        while g <= a.date():
            inizio, fine = max(da, datetime.combine(g, dalle)), min(a, datetime.combine(g, alle))
            if g.weekday() < 5 and inizio < fine:
                for i, f, _ in [*self.eventi(inizio, fine), (fine, fine, "")]:
                    if i - inizio >= timedelta(minutes=minuti) and i > inizio:
                        fuori.append((inizio, i))
                    inizio = max(inizio, f)
            g += GIORNO
        return fuori
