import shlex


def dividi(testo, commenti=False, posix=True):
    return shlex.split(testo, comments=commenti, posix=posix)


def gettoni(testo, posix=False, punteggiatura=False, **attributi):
    lettore = shlex.shlex(testo, posix=posix, punctuation_chars=punteggiatura)
    for nome, valore in attributi.items():
        setattr(lettore, nome, valore)
    return list(lettore)


def unisci(parti):
    return shlex.join(parti)
