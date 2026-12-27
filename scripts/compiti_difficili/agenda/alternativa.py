"""Ogni serie sa generare i suoi giorni d'origine da un punto qualunque; le volte cambiate stanno a parte."""
import itertools
from datetime import date, datetime, timedelta


def _dal(regola, primo, da):
    """I giorni d'origine della regola, in ordine, a partire dal primo che non e' prima di ``da``."""
    ogni, passo, giorni = regola
    if ogni is None:
        if primo >= da:
            yield primo
        return
    if ogni == "giorno":
        n = max(0, -((primo - da).days // passo))
        yield from (primo + timedelta(days=passo * k) for k in itertools.count(n))
    elif ogni == "settimana":
        lunedi = primo - timedelta(days=primo.weekday())
        n = max(0, (da - lunedi).days // (7 * passo))
        for k in itertools.count(n):
            for g in sorted(giorni):
                giorno = lunedi + timedelta(days=7 * passo * k + g)
                if giorno >= primo and giorno >= da:
                    yield giorno
    else:
        mesi = primo.year * 12 + primo.month - 1
        n = max(0, (da.year * 12 + da.month - 1 - mesi) // passo)
        for k in itertools.count(n):
            anno, mese = divmod(mesi + k * passo, 12)
            try:
                giorno = date(anno, mese + 1, primo.day)
            except ValueError:
                if anno > 9999:
                    return
                continue
            if giorno >= da:
                yield giorno


class _Impegno:
    def __init__(self, regola, radice, ora, durata, primo, limite):
        self.regola, self.radice, self.ora, self.durata = regola, radice, ora, durata
        self.primo, self.limite = primo, limite      # limite: primo giorno in cui la serie non c'e' piu', o None
        self.spostate, self.cancellate = {}, set()

    def giorni(self, da):
        for g in _dal(self.regola, self.radice, max(da, self.primo)):
            if self.limite is not None and g >= self.limite:
                return
            if g not in self.cancellate:
                yield g

    def ha(self, giorno):
        return giorno >= self.primo and next(self.giorni(giorno), None) == giorno

    def quando(self, g):
        return self.spostate.get(g) or (datetime.combine(g, self.ora), self.durata)


class Agenda:
    def __init__(self):
        self._impegni = {}

    def aggiungi(self, nome, inizio, minuti, ogni=None, passo=1, giorni=None, volte=None, fino=None):
        giorno = inizio.date()
        problemi = [
            nome in self._impegni, minuti < 1, passo < 1, ogni not in {None, "giorno", "settimana", "mese"},
            ogni is None and (passo, volte, fino) != (1, None, None),
            volte is not None and volte < 1, volte is not None and fino is not None,
            fino is not None and fino < giorno,
            giorni is not None and (ogni != "settimana" or giorno.weekday() not in giorni or any(g not in range(7) for g in giorni)),
        ]
        if any(problemi):
            raise ValueError("impegno non valido")
        regola = ogni, passo, frozenset(giorni if giorni is not None else {giorno.weekday()})
        limite = None if fino is None else fino + timedelta(days=1)
        if volte is not None:
            limite = next(itertools.islice(_dal(regola, giorno, giorno), volte - 1, None)) + timedelta(days=1)
        self._impegni[nome] = _Impegno(regola, giorno, inizio.time(), timedelta(minutes=minuti), giorno, limite)

    def _trova(self, nome, giorno):
        impegno = self._impegni[nome]
        if not impegno.ha(giorno):
            raise KeyError(giorno)
        return impegno

    def sposta(self, nome, giorno, inizio, minuti=None):
        impegno = self._trova(nome, giorno)
        if minuti is None:
            durata = impegno.quando(giorno)[1]
        elif minuti < 1:
            raise ValueError("durata non valida")
        else:
            durata = timedelta(minutes=minuti)
        impegno.spostate[giorno] = inizio, durata

    def cancella(self, nome, giorno=None):
        if giorno is None:
            self._impegni.pop(nome)
            return
        impegno = self._trova(nome, giorno)
        impegno.cancellate.add(giorno)
        impegno.spostate.pop(giorno, None)

    def da_qui(self, nome, giorno, nuovo, ora):
        vecchio = self._trova(nome, giorno)
        if nuovo in self._impegni:
            raise ValueError(f"{nuovo!r} c'e' gia'")
        altro = _Impegno(vecchio.regola, vecchio.radice, ora, vecchio.durata, giorno, vecchio.limite)
        altro.spostate = {g: v for g, v in vecchio.spostate.items() if g >= giorno}
        altro.cancellate = {g for g in vecchio.cancellate if g >= giorno}
        vecchio.spostate = {g: v for g, v in vecchio.spostate.items() if g < giorno}
        vecchio.cancellate -= altro.cancellate
        vecchio.limite = giorno
        self._impegni[nuovo] = altro
        if giorno == vecchio.primo:
            del self._impegni[nome]

    def eventi(self, da, a):
        if not da < a:
            raise ValueError("periodo vuoto")
        fuori = []
        for nome, impegno in self._impegni.items():
            volte = [v for v in impegno.spostate.values()]
            for g in impegno.giorni((da - impegno.durata).date()):
                if g > a.date():
                    break
                if g not in impegno.spostate:
                    volte.append(impegno.quando(g))
            fuori += [(i, i + d, nome) for i, d in volte if i < a and i + d > da]
        return sorted(fuori)

    def conflitti(self, da, a):
        fuori = []
        for (i, f, n), (j, h, m) in itertools.combinations(self.eventi(da, a), 2):
            parte = max(i, j), min(f, h)
            if parte[0] < parte[1] and parte[0] < a and parte[1] > da:
                fuori.append((*parte, min(n, m), max(n, m)))
        return sorted(fuori)

    def liberi(self, da, a, minuti, dalle, alle):
        if not dalle < alle or not da < a:
            raise ValueError("periodo o ore non validi")
        occupati = self.eventi(da, a)
        fuori = []
        for k in range((a.date() - da.date()).days + 1):
            g = da.date() + timedelta(days=k)
            if g.weekday() > 4:
                continue
            pezzi = [(max(da, datetime.combine(g, dalle)), min(a, datetime.combine(g, alle)))]
            for i, f, _ in occupati:
                pezzi = [p for x, y in pezzi for p in ((x, min(y, i)), (max(x, f), y)) if p[0] < p[1]] if i < pezzi[-1][1] and f > pezzi[0][0] else pezzi
                if not pezzi:
                    break
            fuori += [p for p in pezzi if p[0] < p[1] and p[1] - p[0] >= timedelta(minutes=minuti)]
        return fuori
