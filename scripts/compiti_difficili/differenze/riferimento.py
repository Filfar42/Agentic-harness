import difflib


def _confronto(a, b, salta_comuni):
    return difflib.SequenceMatcher(None, a, b, autojunk=salta_comuni)


def passi(a, b, salta_comuni=True):
    return [tuple(p) for p in _confronto(a, b, salta_comuni).get_opcodes()]


def somiglianza(a, b, salta_comuni=True):
    return _confronto(a, b, salta_comuni).ratio()


def unificato(a, b, **opzioni):
    return list(difflib.unified_diff(a, b, **opzioni))


def contestuale(a, b, **opzioni):
    return list(difflib.context_diff(a, b, **opzioni))


def simili(parola, possibili, n=3, cutoff=0.6):
    return difflib.get_close_matches(parola, possibili, n, cutoff)
