import ast
import random
import sys

sys.path.insert(0, "/giudice")
from comune import CONSEGNA, ESITI, caso, esito, fine, vietati

vietati("formati.py", {"decimal", "string", "locale"}, {"format", "round"})
trovati = []
for p in CONSEGNA.glob("*.py"):
    if p.name.startswith("test"):
        continue
    for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
        if isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Attribute) and n.attr in ("format", "__format__", "format_map")):
            trovati.append(type(n).__name__)
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str):
            trovati.append("% su stringa")
ESITI.append({"categoria": "vincoli", "nome": "niente f-string, .format o %", "ok": not trovati, "dettaglio": str(set(trovati)), "s": 0})


def prova(cat, v, s):
    def nostro():
        from formati import formatta
        return formatta(v, s)
    caso(cat, f"format({v!r}, {s!r})", esito(lambda: format(v, s), (ValueError,)), nostro)


T = {
    "interi": [(42, ""), (-42, "+d"), (42, " d"), (255, "#x"), (255, "#X"), (-255, "#010b"), (8, "o"), (0, "#o"), (65, "c"), (65, "^5c"),
               (True, ""), (True, "d"), (False, "5"), (True, "<8"), (12345678, "_b"), (12345678, "_x"), (12345678, ",d"), (10**30, ","), (-5, "=6"), (5, "0=6d")],
    "zeri": [(1234, "010,"), (1234, "09,"), (1234, "08,d"), (-1234, "011,"), (1234.5, "012,.1f"), (255, "#012_x"), (12, "*<08"), (12, "<08"), (float("inf"), "010"),
             (float("nan"), "08.2f"), ("ab", "05"), (1234, "0=+12,")],
    "decimali": [(0.1, ".30f"), (2.5, ".0f"), (3.5, ".0f"), (2.675, ".2f"), (1e300, "f"), (5e-324, ".3e"), (5e-324, ".330f"), (0.0001, "g"), (0.00001, "g"), (123456789.0, "g"),
                 (1e16, ""), (1e15, ""), (1.0, ""), (1.0, ".3"), (100.0, ".3"), (1000.0, ".3"), (1.0, "#.3g"), (1.0, "#.0f"), (3.0, "#.0e"), (0.5, "%"), (0.12345, ".1%"),
                 (-0.0, "f"), (-0.0, "zf"), (-0.0001, "z.1f"), (-0.0001, ".1f"), (float("-inf"), "F"), (float("nan"), "+E"), (float("inf"), "%"), (9.995, ".2f"), (9.5, ".0e"),
                 (999999.5, "g"), (999999.4, "g"), (0.0, "g"), (0.0, "e"), (0.0, "#g"), (1e100, ",.0f"), (1e22, ","), (12345.678, ",g"), (3, ".2f"), (3, "e"), (3, "%"), (10**25, "f"), (7, "g"), (True, ".1f")],
    "stringhe": [("ciao", ""), ("ciao", ".2"), ("ciao", ">8.3s"), ("ciao", "^7"), ("ciao", "^8"), ("", "3"), ("ciao", "<<6"), ("ciao", ">>6"), ("ciao", "}<6"), ("ciao", " <6"), ("ciao", "010s")],
    "non_valide": [("a", "d"), ("a", "+"), ("a", "=5"), ("a", ","), ("a", "#"), ("a", "z"), (1, ".2d"), (1, ".2"), (1, ",x"), (1, ",b"), (1, "zd"), (1, "s"), (1.5, "d"), (1.5, "s"), (1.5, "x"),
                   (1, "+c"), (1, "#c"), (1, ",c"), (1, "_c"), (1, ".2c"), (1, ",_"), (1, ",,"), (1, "5.f"), (1, "ab"), (1, "5 "), (1.5, "."), (1, "y"), ("a", "_s"), (1.5, "_c"), (1, "<<<5")],
}
for cat, prove in T.items():
    for v, s in prove:
        prova(cat, v, s)
r = random.Random(20261223)
for _ in range(1500):
    t = r.choice("iiiffffffbs")
    v = {"i": lambda: r.choice([0, 1, -1, r.randint(-10**4, 10**4), r.randint(-10**12, 10**12)]),
         "f": lambda: r.choice([0.0, -0.0, float("inf"), float("nan"), r.uniform(-1, 1), r.uniform(-1e5, 1e5), r.uniform(-9, 9) * 10.0 ** r.randint(-30, 30), r.randint(-5000, 5000) / 8]),
         "b": lambda: r.random() < .5, "s": lambda: "".join(r.choices("ab {}<0", k=r.randint(0, 6)))}[t]()
    s = r.choice(["", "", "<", ">", "=", "^", "*<", "0>", " ^", "x=", "<<", ",>"]) if r.random() < .6 else ""
    s += r.choice("+- ") if r.random() < .3 and t != "s" else ""
    s += "z" if r.random() < .1 and t == "f" else ""
    s += "#" if r.random() < .2 and t != "s" else ""
    s += "0" if r.random() < .3 else ""
    s += str(r.randint(1, 25)) if r.random() < .6 else ""
    s += r.choice(",_") if r.random() < .3 and t != "s" else ""
    s += "." + str(r.choice([0, 1, 2, 3, 6, 10, 20])) if r.random() < (.6 if t in "fs" else .1) else ""
    s += r.choice({"i": ["", "d", "x", "X", "b", "o", "e", "f", "g", "%"], "f": ["", "e", "E", "f", "F", "g", "G", "%"], "b": ["", "d", "x", "f"], "s": ["", "s"]}[t])
    prova("casuali", v, s)
fine()
