import textwrap


def avvolgi(testo, **opzioni):
    return textwrap.wrap(testo, **opzioni)


def accorcia(testo, larghezza, **opzioni):
    return textwrap.shorten(testo, larghezza, **opzioni)


def togli_margine(testo):
    return textwrap.dedent(testo)


def rientra(testo, prefisso):
    return textwrap.indent(testo, prefisso)
