import itertools


def _pezzi(percorso, stelle=False):
    if percorso == "/":
        return ()
    if not percorso.startswith("/"):
        raise ValueError
    pezzi = tuple(percorso[1:].split("/"))
    if "" in pezzi or ("*" in pezzi and not stelle):
        raise ValueError
    return pezzi


def _utente(nome):
    if not nome or nome == "*" or nome.startswith("@"):
        raise ValueError
    return nome


def _gruppo(nome):
    if not nome.startswith("@"):
        raise ValueError
    return nome


def _azione(nome, stella=True):
    if not nome or (nome == "*" and not stella):
        raise ValueError
    return nome


class Permessi:
    def __init__(self):
        self.dentro = {}     # membro -> gruppi in cui sta
        self.regole = {}     # pezzi -> {(chi, azione): permesso}
        self.blocchi = set()
        self.deleghe = {}    # a -> {(da, azione, pezzi): fino}
        self.visti = set()

    def _gruppi(self, nome):
        """gruppo -> distanza."""
        distanze, bordo, d = {}, {nome}, 0
        while bordo:
            d += 1
            bordo = {g for m in bordo for g in self.dentro.get(m, ())} - set(distanze)
            distanze.update(dict.fromkeys(bordo, d))
        return distanze

    def _vedi(self, *nomi):
        self.visti.update(n for n in nomi if n != "*" and not n.startswith("@"))

    def aggiungi(self, membro, gruppo):
        _gruppo(gruppo)
        if membro.startswith("@"):
            if membro == gruppo or membro in self._gruppi(gruppo):
                raise ValueError
        else:
            _utente(membro)
        self.dentro.setdefault(membro, set()).add(gruppo)
        self._vedi(membro)

    def togli(self, membro, gruppo):
        if gruppo not in self.dentro.get(membro, ()):
            raise ValueError
        self.dentro[membro].remove(gruppo)

    def regola(self, chi, azione, percorso, permesso):
        if not chi:
            raise ValueError
        self.regole.setdefault(_pezzi(percorso, True), {})[chi, _azione(azione)] = permesso
        self._vedi(chi)

    def cancella(self, chi, azione, percorso):
        qui = self.regole.get(_pezzi(percorso, True), {})
        if (chi, azione) not in qui:
            raise ValueError
        del qui[chi, azione]

    def blocca(self, percorso):
        self.blocchi.add(_pezzi(percorso))

    def sblocca(self, percorso):
        p = _pezzi(percorso)
        if p not in self.blocchi:
            raise ValueError
        self.blocchi.remove(p)

    def delega(self, da, a, azione, percorso, fino):
        if _utente(da) == _utente(a):
            raise ValueError
        self.deleghe.setdefault(a, {})[da, _azione(azione), _pezzi(percorso)] = fino
        self._vedi(da, a)

    def _regola(self, utente, azione, pezzi):
        """La regola che decide, o None."""
        minimo = max((n for n in range(len(pezzi) + 1) if pezzi[:n] in self.blocchi), default=0)
        distanza = {utente: 0, "*": float("inf"), **self._gruppi(utente)}
        for n in range(len(pezzi), minimo - 1, -1):
            # dal piu' preciso: prima il pezzo scritto, poi la stella, da sinistra
            for schema in itertools.product(*((p, "*") for p in pezzi[:n])):
                valide = [(distanza[chi], a == "*", permesso, chi, a) for (chi, a), permesso in self.regole.get(schema, {}).items()
                          if chi in distanza and a in (azione, "*")]
                if valide:
                    _, _, permesso, chi, a = min(valide)
                    return chi, a, "/" + "/".join(schema), permesso
        return None

    def perche(self, utente, azione, percorso, adesso=0):
        pezzi = _pezzi(percorso)
        _utente(utente), _azione(azione, False)
        r = self._regola(utente, azione, pezzi)
        if r:
            return r
        for da in sorted({da for (da, a, p), fino in self.deleghe.get(utente, {}).items()
                          if a in (azione, "*") and pezzi[:len(p)] == p and adesso <= fino}):
            r = self._regola(da, azione, pezzi)
            if r and r[3]:
                return "delega", da
        return None

    def puo(self, utente, azione, percorso, adesso=0):
        r = self.perche(utente, azione, percorso, adesso)
        return r is not None and (r[0] == "delega" and len(r) == 2 or r[-1] is True)

    def chi_puo(self, azione, percorso, adesso=0):
        _pezzi(percorso), _azione(azione, False)
        return sorted(u for u in self.visti if self.puo(u, azione, percorso, adesso))
