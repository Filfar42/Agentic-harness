SBAGLIATE = [
    ("parola vuota fra virgolette persa", "alternativa", "        fuori.append(g)", "        g and fuori.append(g)"),
    ("nelle virgolette la fuga vale per tutto", "alternativa", "return barra + c if dentro and c not in (barra, dentro) else c", "return c"),
    ("nelle virgolette la fuga resta sempre", "alternativa", "c not in (barra, dentro) else c", "True else c"),
    ("il commento non spezza la parola", "alternativa", "if not primo and c in self.commenti:", "if False:"),
    ("il commento finisce la parola anche senza posix", "alternativa", "                if self.posix:\n                    break\n                continue", "                break"),
    ("con la punteggiatura le parole non si allargano", "alternativa", 'self.parola |= set("~-./*?=")', "pass"),
    ("punteggiatura un carattere alla volta", "alternativa", "elif c in self.punti and not (pezzi and c in self.bianchi):", "elif c in self.punti and not pezzi:"),
    ("senza posix le virgolette attaccate spariscono", "alternativa", "return c + self._virgolettato(c) + c", "return self._virgolettato(c)"),
    ("apici in unisci", "alternativa", 'p.replace("\'", "\'\\"\'\\"\'")', "p"),
]
