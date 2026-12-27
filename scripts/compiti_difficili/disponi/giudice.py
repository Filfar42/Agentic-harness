import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("disponi.py", {"pprint", "reprlib", "importlib", "unittest", "logging"})


def prova(cat, v, secondi=5, **op):
    def nostro():
        import disponi
        return disponi.disponi(v, **op)
    testo = repr(v)
    caso(cat, f"{testo if len(testo) < 260 else 'grande'} {op}", esito(lambda: rif.disponi(v, **op), (ValueError,)), nostro, secondi=secondi)


FRASE = "Il treno delle otto e quindici non parte.\nPrendi quello dopo,  se c'e' posto.\n\nCiao"
DATI = [[], {}, (), set(), frozenset(), "", b"", None, True, 1234567, -1.5, [1], (1,), {1}, frozenset({1}), [[]], ({},), "ciao", FRASE, FRASE[:40], b"abcdefghijklmnopqrstuvwxyz0123", b"abcd" * 3, b"abc", b"it's\x00\xff",
        list(range(30)), tuple(range(30)), set(range(30)), frozenset(range(30)), {"a": list(range(20)), "b": {"c": 1, "d": [1, 2, 3]}}, {"testo": FRASE, "altro": [FRASE, 1]}, [("uno", 1), ("due", 22), ("tre", 333)],
        {"z": 1, "a": 2, 3: 4, None: 5, 2.5: 6}, {3, "a", None, 2.5, "b", 1}, [[[[1, [2, [3]]]]]], {"a": {"b": {"c": {"d": 1}}}}, [(FRASE,)], (FRASE,), {(1, 2): "x" * 30, (1, 1): "y" * 30}, [1000000, -20000, {"k": 123456, 1000: 2}],
        {True: 1000, "n": True}, ["parola" * 5, "x"], {"chiave lunghissima davvero": (1, 2, 3, 4), "b": ()}, [frozenset({"a", }), {frozenset({1, 2, 3})}], "a b " * 12, " inizio", "riga\r\nriga\tdue", "'a' \"b\" 'c' \"d\" e f g"]
OP = [{}, {"width": 20}, {"width": 20, "compact": True}, {"width": 12, "indent": 4}, {"width": 30, "indent": 3, "compact": True}, {"depth": 1}, {"depth": 2, "width": 15}, {"width": 10, "indent": 0}, {"width": 25, "sort_dicts": False}, {"width": 18, "underscore_numbers": True}, {"width": 1}]
for op in OP:
    for v in DATI:
        prova("esempi", v, **op)
for op in ({"width": 0}, {"indent": -1}, {"depth": 0}, {"depth": -2}, {"width": -5}):
    prova("non_valide", [1, 2], **op)
r = seme(20261227)


def valore(p):
    t = r.random()
    if p <= 0 or t < .35:
        return r.choice([lambda: r.randint(-10, 10), lambda: r.randint(-10**7, 10**7), lambda: r.randint(-50, 50) / 4, lambda: None, lambda: r.random() < .5, testo, testo, testo,
                         lambda: bytes(r.choices(range(30, 130), k=r.randint(0, 20)))])()
    n = r.choice([0, 1, 1, 2, 3, 4, 8])
    if t < .55:
        return [valore(p - 1) for _ in range(n)]
    if t < .7:
        return tuple(valore(p - 1) for _ in range(n))
    if t < .9:
        return {chiave(): valore(p - 1) for _ in range(n)}
    return (set if t < .96 else frozenset)(chiave() for _ in range(n))


def testo():
    return "".join(r.choices(["a", "bb", "parola", " ", " ", "  ", "\n", "'", '"', "\\", "\t"], k=r.randint(0, 14)))


def chiave():
    t = r.random()
    return r.choice([None, True, 0, 2.5]) if t < .1 else r.randint(-3, 5000) if t < .4 else (r.randint(0, 9), r.randint(0, 9)) if t < .5 else testo()[:12]


for _ in range(1500):
    op = {}
    for nome, valori, p in (("indent", [0, 2, 4, 7], .3), ("width", [1, 8, 15, 20, 25, 30, 40, 60], .9), ("depth", [1, 2, 3], .15), ("compact", [True], .4), ("sort_dicts", [False], .3), ("underscore_numbers", [True], .3)):
        if r.random() < p:
            op[nome] = r.choice(valori)
    prova("casuali", valore(r.randint(1, 4)), **op)
prova("prestazioni", [{"id": i, "nome": f"voce {i}", "valori": [i, i + 1, i + 2]} for i in range(12_000)], 20, width=40)
prova("prestazioni", list(range(50_000)), 20, compact=True)
fine()
