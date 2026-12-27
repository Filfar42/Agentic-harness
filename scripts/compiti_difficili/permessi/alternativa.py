"""Le regole stanno in un albero di nodi; si raccolgono tutte quelle che valgono e si prende la migliore."""
from functools import lru_cache


class _Nodo:
    __slots__ = ("figli", "regole")

    def __init__(self):
        self.figli, self.regole = {}, {}


@lru_cache(maxsize=100_000)
def _leggi(percorso):
    if not percorso.startswith("/") or (percorso != "/" and "" in percorso[1:].split("/")):
        raise ValueError(f"percorso non valido: {percorso!r}")
    return [p for p in percorso.split("/") if p]


def _fermo(percorso):
    if "*" in _leggi(percorso):
        raise ValueError("qui il percorso non puo' avere *")
    return _leggi(percorso)


def _tipo(nome):
    return {"": "", "*": "tutti"}.get(nome, "gruppo" if nome[:1] == "@" else "utente")


def _serve(condizione, testo):
    if not condizione:
        raise ValueError(testo)


class Permessi:
    def __init__(self):
        self._membri = {}      # gruppo -> membri diretti
        self._radice = _Nodo()
        self._bloccati = set()
        self._prestiti = {}    # (da, a, azione, percorso) -> fino
        self._noti = set()

    def _contiene(self, gruppo, nome):
        da_vedere, visti = [gruppo], set()
        while da_vedere:
            g = da_vedere.pop()
            if g == nome:
                return True
            if g not in visti:
                visti.add(g)
                da_vedere.extend(self._membri.get(g, ()))
        return False

    def _lontananze(self, utente):
        fuori, livello = {utente: 0}, 0
        while True:
            nuovi = [g for g, membri in self._membri.items() if g not in fuori and any(fuori.get(m) == livello for m in membri)]
            if not nuovi:
                return fuori
            livello += 1
            fuori.update((g, livello) for g in nuovi)

    def aggiungi(self, membro, gruppo):
        _serve(_tipo(gruppo) == "gruppo" and _tipo(membro) in ("gruppo", "utente"), "nomi non validi")
        _serve(not (_tipo(membro) == "gruppo" and self._contiene(membro, gruppo)), "il gruppo finirebbe dentro se stesso")
        self._membri.setdefault(gruppo, set()).add(membro)
        if _tipo(membro) == "utente":
            self._noti.add(membro)

    def togli(self, membro, gruppo):
        _serve(membro in self._membri.get(gruppo, ()), "non c'e'")
        self._membri[gruppo].discard(membro)

    def _nodo(self, pezzi, crea):
        nodo = self._radice
        for p in pezzi:
            if p not in nodo.figli:
                if not crea:
                    return _Nodo()
                nodo.figli[p] = _Nodo()
            nodo = nodo.figli[p]
        return nodo

    def regola(self, chi, azione, percorso, permesso):
        _serve(_tipo(chi) and azione, "nome o azione vuoti")
        self._nodo(_leggi(percorso), True).regole[chi, azione] = permesso
        if _tipo(chi) == "utente":
            self._noti.add(chi)

    def cancella(self, chi, azione, percorso):
        regole = self._nodo(_leggi(percorso), False).regole
        _serve((chi, azione) in regole, "non c'e'")
        regole.pop((chi, azione))

    def blocca(self, percorso):
        _fermo(percorso)
        self._bloccati.add(percorso)

    def sblocca(self, percorso):
        _fermo(percorso)
        _serve(percorso in self._bloccati, "non c'e'")
        self._bloccati.remove(percorso)

    def delega(self, da, a, azione, percorso, fino):
        _serve(_tipo(da) == _tipo(a) == "utente" and da != a and azione, "delega non valida")
        _fermo(percorso)
        self._prestiti[da, a, azione, percorso] = fino
        self._noti |= {da, a}

    def _decide(self, utente, azione, percorso):
        pezzi, lontananze = _fermo(percorso), self._lontananze(utente)
        sopra = ["/"] + ["/" + "/".join(pezzi[:n]) for n in range(1, len(pezzi) + 1)]
        minimo = max([n for n, s in enumerate(sopra) if s in self._bloccati], default=0)
        migliore = None
        livello = [((), self._radice)]
        for n in range(len(pezzi) + 1):
            for schema, nodo in livello if n >= minimo else ():
                for (chi, a), permesso in nodo.regole.items():
                    if a not in (azione, "*") or (chi != "*" and chi not in lontananze):
                        continue
                    voto = (-n, [p == "*" for p in schema], chi == "*", lontananze.get(chi, 0), a == "*", bool(permesso), chi)
                    if migliore is None or voto < migliore[0]:
                        migliore = voto, (chi, a, "/" + "/".join(schema), permesso)
            if n < len(pezzi):
                livello = [((*schema, p), nodo.figli[p]) for schema, nodo in livello for p in (pezzi[n], "*") if p in nodo.figli]
        return migliore and migliore[1]

    def perche(self, utente, azione, percorso, adesso=0):
        _serve(_tipo(utente) == "utente" and azione not in ("", "*"), "richiesta non valida")
        decisa = self._decide(utente, azione, percorso)
        if decisa:
            return decisa
        for (da, a, che, dove), fino in sorted(self._prestiti.items()):
            if a == utente and che in ("*", azione) and fino >= adesso and (percorso + "/").startswith(dove.rstrip("/") + "/"):
                sua = self._decide(da, azione, percorso)
                if sua and sua[3]:
                    return "delega", da
        return None

    def puo(self, utente, azione, percorso, adesso=0):
        motivo = self.perche(utente, azione, percorso, adesso)
        return bool(motivo) and (len(motivo) == 2 or bool(motivo[3]))

    def chi_puo(self, azione, percorso, adesso=0):
        _serve(azione not in ("", "*"), "azione non valida")
        _fermo(percorso)
        return [u for u in sorted(self._noti) if self.puo(u, azione, percorso, adesso)]
