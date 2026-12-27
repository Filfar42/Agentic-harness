import math
import re

RIGHE, COLONNE = 1_000_000, 26 + 26**2 + 26**3
ERRORI = ("#DIV/0!", "#VALORE!", "#NOME?", "#RIF!", "#CICLO!")
_CELLA = re.compile(r"([A-Za-z]{1,3})([1-9][0-9]{0,6})")
_TOK = re.compile(r'\s*(?:(?P<err>#RIF!)|(?P<num>\d+(?:\.\d+)?)|(?P<txt>"(?:[^"]|"")*")|(?P<nome>\$?[A-Za-z]+\$?[0-9]+|[A-Za-z]+)|(?P<op><>|<=|>=|[-+*/^&=<>();:]))')


class Err(Exception):
    pass


def colonna(s):
    n = 0
    for c in s.upper():
        n = n * 26 + ord(c) - 64
    return n


def lettere(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def posizione(cella):
    m = _CELLA.fullmatch(cella) if isinstance(cella, str) else None
    if not m or int(m[2]) > RIGHE:
        raise ValueError(cella)
    return int(m[2]), colonna(m[1])


class Rif:
    def __init__(self, t, inizio, fine):
        m = re.fullmatch(r"(\$?)([A-Za-z]{1,3})(\$?)([1-9][0-9]{0,6})", t)
        if not m or int(m[4]) > RIGHE:
            raise ValueError(t)
        self.dc, self.c, self.dr, self.r = m[1], colonna(m[2]), m[3], int(m[4])
        self.inizio, self.fine = inizio, fine

    @property
    def pos(self):
        return self.r, self.c


def scrivi(dc, c, dr, r):
    return f"{dc}{lettere(c)}{dr}{r}"


def analizza(testo):
    """Albero, celle, intervalli (con le posizioni nel testo)."""
    tok, i = [], 1
    while testo[i:].strip():
        m = _TOK.match(testo, i)
        if not m:
            raise ValueError(testo)
        tok.append((m.lastgroup, m[m.lastgroup], m.start(m.lastgroup), m.end()))
        i = m.end()
    tok.append(("fine", "", i, i))
    p, celle, intervalli = 0, [], []

    def op(*quali):
        nonlocal p
        if tok[p][0] == "op" and tok[p][1] in quali:
            p += 1
            return tok[p - 1][1]
        return None

    def serve(x):
        if not op(x):
            raise ValueError(testo)

    livelli = [("=", "<>", "<", "<=", ">", ">="), ("&",), ("+", "-"), ("*", "/"), ("^",)]

    def binario(k):
        if k == len(livelli):
            return unario()
        a = binario(k + 1)
        while o := op(*livelli[k]):
            a = ("bin", o, a, binario(k + 1))
        return a

    def unario():
        return ("neg", unario()) if op("-") else primo()

    def argomento():
        nonlocal p
        if tok[p][0] == "nome" and tok[p + 1][1] == ":" and tok[p + 1][0] == "op":
            a, b = tok[p], tok[p + 2]
            if b[0] != "nome":
                raise ValueError(testo)
            x, y = Rif(a[1], a[2], a[3]), Rif(b[1], b[2], b[3])
            p += 3
            intervalli.append((x, y))
            return ("int", x, y)
        return binario(0)

    def primo():
        nonlocal p
        tipo, t, s, e = tok[p]
        p += 1
        if tipo == "num":
            return ("val", float(t))
        if tipo == "txt":
            return ("val", t[1:-1].replace('""', '"'))
        if tipo == "err":
            return ("err", t)
        if tipo == "op" and t == "(":
            a = binario(0)
            serve(")")
            return a
        if tipo != "nome":
            raise ValueError(testo)
        if op("("):
            arg = []
            if not op(")"):
                arg.append(argomento())
                while op(";"):
                    arg.append(argomento())
                serve(")")
            return ("fun", t.upper(), arg)
        if t.upper() in ("VERO", "FALSO"):
            return ("val", t.upper() == "VERO")
        r = Rif(t, s, e)
        celle.append(r)
        return ("cella", r)

    albero = binario(0)
    if tok[p][0] != "fine":
        raise ValueError(testo)
    return albero, celle, intervalli


def errore(v):
    return isinstance(v, tuple)


def in_testo(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "VERO" if v else "FALSO"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else repr(v)
    return v


def numero(v):
    if isinstance(v, str):
        raise Err("#VALORE!")
    return float(v or 0)


def logico(v):
    if isinstance(v, str):
        raise Err("#VALORE!")
    return bool(v)


class Foglio:
    def __init__(self):
        self.dati, self.form, self.memo = {}, {}, {}
        self.passato, self.futuro = [], []
        self.chi, self.larghi = {}, {}

    # --- struttura
    def _togli(self, pos):
        f = self.form.pop(pos, None)
        if f:
            for r in f[1]:
                self.chi.get(r.pos, set()).discard(pos)
            self.larghi.pop(pos, None)
        self.dati.pop(pos, None)

    def _scrivi(self, pos, testo, f=None):
        self._togli(pos)
        if not testo:
            return
        self.dati[pos] = testo
        if testo[0] == "=":
            f = f or analizza(testo)
            self.form[pos] = f
            for r in f[1]:
                self.chi.setdefault(r.pos, set()).add(pos)
            if f[2]:
                self.larghi[pos] = [(min(a.r, b.r), max(a.r, b.r), min(a.c, b.c), max(a.c, b.c)) for a, b in f[2]]

    def _invalida(self, pos):
        coda, visti = [pos], {pos}
        while coda:
            x = coda.pop()
            self.memo.pop(x, None)
            su = set(self.chi.get(x, ()))
            su |= {k for k, q in self.larghi.items() if any(a <= x[0] <= b and c <= x[1] <= d for a, b, c, d in q)}
            for y in su - visti:
                visti.add(y)
                if y in self.memo:  # se non e' calcolata, non lo e' nemmeno chi ne dipende
                    coda.append(y)

    def _fatto(self, prima):
        self.passato.append(prima)
        self.futuro.clear()

    def metti(self, cella, testo):
        pos = posizione(cella)
        if not isinstance(testo, str):
            raise ValueError(testo)
        f = analizza(testo) if testo[:1] == "=" else None
        self._cambia(pos, testo, f)

    def _cambia(self, pos, testo, f=None):
        if self.dati.get(pos, "") == testo:
            return
        self._fatto(("una", pos, self.dati.get(pos, ""), testo))
        self._scrivi(pos, testo, f)
        self._invalida(pos)

    def contenuto(self, cella):
        return self.dati.get(posizione(cella), "")

    def _tutto(self, dati):
        self.dati, self.form, self.memo, self.chi, self.larghi = {}, {}, {}, {}, {}
        for pos, t in dati.items():
            self._scrivi(pos, t)

    def _va(self, da, a, i):
        if not da:
            return False
        v = da.pop()
        a.append(v)
        if v[0] == "una":
            self._scrivi(v[1], v[2 + i])
            self._invalida(v[1])
        else:
            self._tutto(v[1 + i])
        return True

    def annulla(self):
        return self._va(self.passato, self.futuro, 0)

    def ripeti(self):
        return self._va(self.futuro, self.passato, 1)

    @staticmethod
    def _riscrivi(testo, cambi):
        for a, b, t in sorted(cambi, reverse=True):
            testo = testo[:a] + t + testo[b:]
        return testo

    def copia(self, da, a):
        p, q = posizione(da), posizione(a)
        testo = self.dati.get(p, "")
        if p in self.form:
            dr, dc, cambi = q[0] - p[0], q[1] - p[1], []

            def nuovo(x):
                r, c = x.r + (0 if x.dr else dr), x.c + (0 if x.dc else dc)
                if not (1 <= r <= RIGHE and 1 <= c <= COLONNE):
                    return None
                return scrivi(x.dc, c, x.dr, r) if (r, c) != x.pos else ""
            for x in self.form[p][1]:
                n = nuovo(x)
                if n != "":
                    cambi.append((x.inizio, x.fine, n or "#RIF!"))
            for x, y in self.form[p][2]:
                n, m = nuovo(x), nuovo(y)
                if n is None or m is None:
                    cambi.append((x.inizio, y.fine, "#RIF!"))
                else:
                    cambi += [(z.inizio, z.fine, w) for z, w in ((x, n), (y, m)) if w]
            testo = self._riscrivi(testo, cambi)
        self._cambia(q, testo)

    def _struttura(self, asse, prima, quante, elimina):
        limite = (RIGHE, COLONNE)[asse]
        if not (isinstance(prima, int) and isinstance(quante, int) and 1 <= prima <= limite and quante >= 1):
            raise ValueError(prima)

        def sposta(n):
            if n < prima:
                return n
            if not elimina:
                return n + quante
            return None if n < prima + quante else n - quante

        def con(x, n):
            r, c = (n, x.c) if asse == 0 else (x.r, n)
            return scrivi(x.dc, c, x.dr, r)
        nuovi = {}
        for pos, testo in self.dati.items():
            n = sposta(pos[asse])
            if n is None:
                continue
            if n > limite:
                raise ValueError("fuori dal foglio")
            if pos in self.form:
                cambi = []
                for x in self.form[pos][1]:
                    m = sposta(x.pos[asse])
                    if m is None or m > limite:
                        cambi.append((x.inizio, x.fine, "#RIF!"))
                    elif m != x.pos[asse]:
                        cambi.append((x.inizio, x.fine, con(x, m)))
                for x, y in self.form[pos][2]:
                    lo, hi = sorted((x, y), key=lambda z: z.pos[asse])
                    a, b = sposta(lo.pos[asse]), sposta(hi.pos[asse])
                    if elimina:
                        a = prima if a is None else a
                        b = prima - 1 if b is None else b
                    if a > b or b > limite:
                        cambi.append((x.inizio, y.fine, "#RIF!"))
                        continue
                    if a != lo.pos[asse]:
                        cambi.append((lo.inizio, lo.fine, con(lo, a)))
                    if b != hi.pos[asse]:
                        cambi.append((hi.inizio, hi.fine, con(hi, b)))
                testo = self._riscrivi(testo, cambi)
            nuovi[(n, pos[1]) if asse == 0 else (pos[0], n)] = testo
        if nuovi == self.dati:
            return
        self._fatto(("tutto", self.dati, nuovi))
        self._tutto(nuovi)

    def inserisci_righe(self, prima, quante):
        self._struttura(0, prima, quante, False)

    def elimina_righe(self, prima, quante):
        self._struttura(0, prima, quante, True)

    def inserisci_colonne(self, prima, quante):
        self._struttura(1, prima, quante, False)

    def elimina_colonne(self, prima, quante):
        self._struttura(1, prima, quante, True)

    # --- calcolo
    def _dipende(self, pos):
        f = self.form[pos]
        for r in f[1]:
            yield r.pos
        for a, b, c, d in self.larghi.get(pos, ()):
            if (b - a + 1) * (d - c + 1) > len(self.dati):
                yield from [p for p in self.dati if a <= p[0] <= b and c <= p[1] <= d]
            else:
                yield from ((r, k) for r in range(a, b + 1) for k in range(c, d + 1))

    def _semplice(self, pos):
        t = self.dati.get(pos)
        if t is None:
            return None
        return float(t) if re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", t) else t

    def valore(self, cella):
        pos = posizione(cella)
        if pos not in self.form:
            return self._semplice(pos)
        self._calcola(pos)
        v = self.memo[pos]
        return v[0] if errore(v) else v

    def _calcola(self, radice):
        if radice in self.memo:
            return
        # Componenti fortemente connesse (Tarjan, senza ricorsione).
        indice, basso, pila, sulla = {}, {}, [], set()
        lavoro = [(radice, None)]
        while lavoro:
            pos, it = lavoro.pop()
            if it is None:
                if pos in indice or pos in self.memo:
                    continue
                indice[pos] = basso[pos] = len(indice)
                pila.append(pos)
                sulla.add(pos)
                it = iter([q for q in self._dipende(pos) if q in self.form])
            scende = False
            for q in it:
                if q in self.memo:
                    continue
                if q not in indice:
                    lavoro += [(pos, it), (q, None)]
                    scende = True
                    break
                if q in sulla:
                    basso[pos] = min(basso[pos], indice[q])
            if scende:
                continue
            for q in self._dipende(pos):
                if q in sulla:
                    basso[pos] = min(basso[pos], basso[q])
            if basso[pos] == indice[pos]:
                gruppo = []
                while True:
                    q = pila.pop()
                    sulla.discard(q)
                    gruppo.append(q)
                    if q == pos:
                        break
                if len(gruppo) > 1 or pos in set(self._dipende(pos)):
                    for q in gruppo:
                        self.memo[q] = ("#CICLO!",)
                elif any(self.memo.get(q) == ("#CICLO!",) for q in self._dipende(pos)):
                    self.memo[pos] = ("#CICLO!",)
                else:
                    try:
                        v = self._ev(self.form[pos][0])
                        self.memo[pos] = 0.0 if v is None else v
                    except Err as e:
                        self.memo[pos] = (e.args[0],)

    def _leggi(self, pos):
        v = self.memo[pos] if pos in self.form else self._semplice(pos)
        if errore(v):
            raise Err(v[0])
        return v

    def _ev(self, n):
        k = n[0]
        if k == "val":
            return n[1]
        if k == "err":
            raise Err(n[1])
        if k == "cella":
            return self._leggi(n[1].pos)
        if k == "int":
            raise Err("#VALORE!")
        if k == "neg":
            return -numero(self._ev(n[1]))
        if k == "fun":
            return self._fun(n[1], n[2])
        a, b = self._ev(n[2]), self._ev(n[3])
        return self._bin(n[1], a, b)

    @staticmethod
    def _bin(o, a, b):
        if o == "&":
            return in_testo(a) + in_testo(b)
        if o in "+-*/^":
            a, b = numero(a), numero(b)
            try:
                v = a + b if o == "+" else a - b if o == "-" else a * b if o == "*" else a / b if o == "/" else a**b
            except ZeroDivisionError:
                raise Err("#DIV/0!") from None
            except OverflowError:
                raise Err("#VALORE!") from None
            if isinstance(v, complex) or not math.isfinite(v):
                raise Err("#VALORE!")
            return v
        if a is None and b is None:
            a = b = 0.0
        a = type(b)() if a is None else a
        b = type(a)() if b is None else b

        def chiave(v):
            return (2, v) if isinstance(v, bool) else (1, v.lower()) if isinstance(v, str) else (0, v)
        x, y = chiave(a), chiave(b)
        return {"=": x == y, "<>": x != y, "<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y}[o]

    def _fun(self, nome, arg):
        q = len(arg)
        if nome in ("SOMMA", "MEDIA", "CONTA", "MIN", "MAX"):
            if not q:
                raise Err("#VALORE!")
            num = []
            for a in arg:
                if a[0] == "int":
                    r1, r2 = sorted((a[1].r, a[2].r))
                    c1, c2 = sorted((a[1].c, a[2].c))
                    if (r2 - r1 + 1) * (c2 - c1 + 1) > len(self.dati):
                        dove = sorted(p for p in self.dati if r1 <= p[0] <= r2 and c1 <= p[1] <= c2)
                    else:
                        dove = [(r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
                    num += [v for v in map(self._leggi, dove) if isinstance(v, float)]
                elif a[0] == "cella":
                    v = self._ev(a)
                    num += [v] if isinstance(v, float) else []
                else:
                    num.append(numero(self._ev(a)))
            if nome == "CONTA":
                return float(len(num))
            if nome in ("MIN", "MAX"):
                return (min if nome == "MIN" else max)(num, default=0.0)
            tot = 0.0
            for v in num:
                tot += v
            if not math.isfinite(tot):
                raise Err("#VALORE!")
            if nome == "SOMMA":
                return tot
            if not num:
                raise Err("#DIV/0!")
            return tot / len(num)
        quanti = {"SE": (2, 3), "SEERRORE": (2, 2), "E": (1, 10**9), "O": (1, 10**9), "NON": (1, 1), "LUNGHEZZA": (1, 1)}
        if nome not in quanti:
            raise Err("#NOME?")
        if not quanti[nome][0] <= q <= quanti[nome][1]:
            raise Err("#VALORE!")
        if nome == "SE":
            if logico(self._ev(arg[0])):
                v = self._ev(arg[1])
            else:
                v = self._ev(arg[2]) if q == 3 else False
            return 0.0 if v is None else v
        if nome == "SEERRORE":
            try:
                v = self._ev(arg[0])
            except Err:
                v = self._ev(arg[1])
            return 0.0 if v is None else v
        if nome == "LUNGHEZZA":
            return float(len(in_testo(self._ev(arg[0]))))
        v = [logico(self._ev(a)) for a in arg]
        return not v[0] if nome == "NON" else all(v) if nome == "E" else any(v)
