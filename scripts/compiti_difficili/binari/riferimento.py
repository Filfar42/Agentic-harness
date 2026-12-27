import struct


def _prova(f, *args):
    try:
        return f(*args)
    except (struct.error, OverflowError) as e:
        raise ValueError(str(e)) from None


def impacchetta(formato, *valori):
    return _prova(struct.pack, formato, *valori)


def spacchetta(formato, dati):
    return _prova(struct.unpack, formato, dati)


def dimensione(formato):
    return _prova(struct.calcsize, formato)
