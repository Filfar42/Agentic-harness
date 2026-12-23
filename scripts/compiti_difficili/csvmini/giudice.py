import random
import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, vietati

vietati("csvmini.py", {"csv", "_csv", "importlib", "pandas"})


def prova(cat, nome, dato, op, secondi=5):
    def nostro():
        import csvmini
        return getattr(csvmini, nome)(dato, **op)
    testo = repr(dato) if len(repr(dato)) < 200 else "grande"
    return caso(cat, f"{nome}({testo}, {op})", esito(lambda: getattr(rif, nome)(dato, **op), (ValueError,)), nostro, secondi=secondi)


L = {
    "lettura": [("", {}), ("\n", {}), ("a", {}), ("a,", {}), (",", {}), ("a\n\nb\n", {}), ("a\rb\r\nc\nd", {}), ('"a\nb",c', {}), ('"a""b"', {}), ('"a"b,c', {}), ('a"b"', {}), ('""', {}),
                ('"a', {}), (' "a"', {}), ("a b , c", {}), ('"a" ,b', {}), ("\r\r\n", {}), ("a,b\n\r c", {})],
    "opzioni_lettura": [('a, "b, c"', {"skipinitialspace": True}), ("a\\,b,c", {"escapechar": "\\"}), ('"a\\"b"', {"escapechar": "\\", "doublequote": False}), ('"a""b"', {"doublequote": False}),
                        ("'a,b';c", {"quotechar": "'", "delimiter": ";"}), ('"a",b', {"quotechar": None, "quoting": 3}), ('"a,b"', {"quoting": 3}), ('1,"2",3.5', {"quoting": 2}), ('1,a', {"quoting": 2}),
                        ('1,"",', {"quoting": 2}), ("a\\\nb", {"escapechar": "\\"}), ("a\\", {"escapechar": "\\"}), ('"a\\', {"escapechar": "\\"}), ("a\tb", {"delimiter": "\t"}), ("  a,  b", {"skipinitialspace": True}),
                        (',"",a,"1"', {"quoting": 4}), (',"",a,"1"', {"quoting": 5}), ("1,,x", {"quoting": 4})],
    "strict": [('"a"b', {"strict": True}), ('"a', {"strict": True}), ('"a\\', {"strict": True, "escapechar": "\\"}), ('"a""b"', {"strict": True}), ('"a" ,b', {"strict": True}), ("a\\", {"strict": True, "escapechar": "\\"}), ('a"b', {"strict": True})],
}
for cat, prove in L.items():
    for t, op in prove:
        prova(cat, "leggi", t, op)
V = [["a", 1, 2.5, None, ""], ["x,y", 'q"r', "a\nb", " s ", "r\r"], [], [""], [None], ["-1", "1e5", "'"]]
S = [{}, {"quoting": 1}, {"quoting": 2}, {"quoting": 4}, {"quoting": 5}, {"quoting": 3, "escapechar": "\\"}, {"quoting": 3}, {"doublequote": False, "escapechar": "\\"}, {"doublequote": False}, {"delimiter": ";", "lineterminator": "\n"},
     {"quotechar": "'"}, {"quotechar": None, "quoting": 3, "escapechar": "\\"}, {"escapechar": "\\"}, {"lineterminator": "|"}, {"delimiter": " "}, {"delimiter": " ", "skipinitialspace": True}]
for op in S:
    for riga in V:
        prova("scrittura", "scrivi", [riga], op)
r = random.Random(20261223)
for i in range(1600):
    op = {}
    if r.random() < .3:
        op["delimiter"] = r.choice(";| ")
    if r.random() < .4:
        op["escapechar"] = "\\"
    for k in ("doublequote", "skipinitialspace", "strict"):
        if r.random() < .3:
            op[k] = r.random() < .6
    if r.random() < .5:
        op["quoting"] = r.randint(0, 5)
    if r.random() < .15:
        op["quotechar"] = "'"
    if i % 2:
        prova("casuali_lettura", "leggi", "".join(r.choices(["a", "1", ",", ",", '"', '"', "\\", " ", "\n", "\r\n", "\r", ";", "'", ".5"], k=r.randint(0, 14))), op)
    else:
        if r.random() < .3:
            op["lineterminator"] = r.choice(["\n", "|", "a"])
        v = lambda: r.choice([None, "", 3, -2.5, "".join(r.choices('ab,;"\\ \n\r\'|1', k=r.randint(1, 5)))])
        prova("casuali_scrittura", "scrivi", [[v() for _ in range(r.randint(0, 4))] for _ in range(r.randint(1, 2))], op)
prova("prestazioni", "leggi", '"' + "ab,\n" * 1_250_000 + '"', {}, 15)
prova("prestazioni", "leggi", "ab,cd\n" * 830_000, {}, 15)
prova("prestazioni", "leggi", '"' + '""' * 2_500_000 + '"', {}, 15)
fine()
