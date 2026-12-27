import configparser

MODI = {None: lambda: None, "base": configparser.BasicInterpolation, "estesa": configparser.ExtendedInterpolation}


def leggi(testo, interpolazione="base", **opzioni):
    lettore = configparser.ConfigParser(interpolation=MODI[interpolazione](), **opzioni)
    try:
        lettore.read_string(testo)
        return {s: {k: lettore.get(s, k) for k in lettore.options(s)} for s in lettore.sections()}
    except configparser.Error as e:
        raise ValueError(str(e)) from None
