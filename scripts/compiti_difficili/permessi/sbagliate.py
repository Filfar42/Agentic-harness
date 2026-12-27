SBAGLIATE = [
    ("vince il percorso piu' corto", "riferimento", "for n in range(len(pezzi), minimo - 1, -1):", "for n in range(minimo, len(pezzi) + 1):"),
    ("stelle confrontate da destra", "riferimento", "itertools.product(*((p, \"*\") for p in pezzi[:n])):", "(s[::-1] for s in itertools.product(*((p, \"*\") for p in pezzi[:n][::-1]))):"),
    ("tutti i gruppi alla stessa distanza", "riferimento", "**self._gruppi(utente)}", "**dict.fromkeys(self._gruppi(utente), 1)}"),
    ("azione prima della distanza", "riferimento", "[(distanza[chi], a == \"*\", permesso, chi, a)", "[(a == \"*\", distanza[chi], permesso, chi, a)"),
    ("divieto prima dell'azione", "riferimento", "[(distanza[chi], a == \"*\", permesso, chi, a) for (chi, a), permesso in self.regole.get(schema, {}).items()\n                          if chi in distanza and a in (azione, \"*\")]\n                if valide:\n                    _, _, permesso, chi, a = min(valide)", "[(distanza[chi], permesso, a == \"*\", chi, a) for (chi, a), permesso in self.regole.get(schema, {}).items()\n                          if chi in distanza and a in (azione, \"*\")]\n                if valide:\n                    _, permesso, _, chi, a = min(valide)"),
    ("il blocco ferma anche le regole scritte li'", "riferimento", "for n in range(len(pezzi) + 1) if pezzi[:n] in self.blocchi), default=0)", "for n in range(len(pezzi) + 1) if pezzi[:n] in self.blocchi), default=-1) + 1"),
    ("conta il blocco piu' alto", "riferimento", "minimo = max((n for n", "minimo = min((n for n"),
    ("la delega scavalca un divieto", "riferimento", "        if r:\n            return r\n        for da", "        if r and r[3]:\n            return r\n        for da"),
    ("la delega passa di mano", "riferimento", "            r = self._regola(da, azione, pezzi)\n            if r and r[3]:", "            if self.puo(da, azione, percorso, adesso):"),
    ("la delega scade un istante prima", "riferimento", "adesso <= fino", "adesso < fino"),
    ("i cicli lunghi passano", "riferimento", "if membro == gruppo or membro in self._gruppi(gruppo):", "if membro == gruppo:"),
    ("chi_puo dimentica chi e' stato tolto", "riferimento", "        self.dentro[membro].remove(gruppo)\n", "        self.dentro[membro].remove(gruppo)\n        self.visti.discard(membro)\n"),
]
