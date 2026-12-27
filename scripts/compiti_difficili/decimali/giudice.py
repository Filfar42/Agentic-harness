import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("decimali.py", {"decimal", "_decimal", "_pydecimal", "fractions", "statistics", "numbers", "importlib", "sqlite3"})
MODI = ["ROUND_HALF_EVEN", "ROUND_HALF_UP", "ROUND_HALF_DOWN", "ROUND_UP", "ROUND_DOWN", "ROUND_CEILING", "ROUND_FLOOR", "ROUND_05UP"]
DUE = ["somma", "sottrai", "moltiplica", "dividi", "quoziente", "resto", "quantizza", "confronta"]
UNO = ["radice", "normalizza", "arrotonda"]


def prova(cat, *args, secondi=5, **op):
    def nostro():
        import decimali
        return decimali.calcola(*args, **op)
    dato = repr(args) if len(repr(args)) < 260 else f"{args[0]} grande"
    caso(cat, f"calcola{dato} {op}", esito(lambda: rif.calcola(*args, **op), (ValueError,)), nostro, secondi=secondi)


TESTI = ["0", "-0", "+1", "1.", ".5", "-.5", "00012.3400", "1e5", "1E+5", "1e-7", "0.000001", "0.0000001", "0e3", "0e-7", "-0.00", "12e0", "1_000.5", " 7 ", "\t7\n", "Infinity", "-inf", "INFINITY", "NaN", "-nan", "NaN123", "nan007", "sNaN", "infinit", "inf5",
         "", " ", ".", "e5", "1e", "1e+", "--1", "1 2", "0x1", "1,5", "+", "1.2.3", "123456789012345678901234567890.5", "1e2000", "1e-2000", "_1_", "1_e_5"]
for t in TESTI:
    prova("lettura", "arrotonda", t)
    prova("lettura", "normalizza", t)
    prova("lettura", "somma", t, "0.0")
SPECIALI = ["Infinity", "-Infinity", "NaN", "-NaN5", "sNaN", "0", "-0", "0.00", "-0E+3", "1", "-2.50"]
for op in DUE:
    for a in SPECIALI:
        for b in SPECIALI:
            prova("speciali", op, a, b)
for modo in MODI:
    for v in ("2.5", "-2.5", "3.5", "2.51", "2.49", "-2.49", "0.5", "-0.5", "0.4", "5.1", "4.1", "-5.1", "10.1", "9.99", "0.05", "0", "-0", "3.00"):
        prova("arrotondamenti", "quantizza", v, "1", arrotondamento=modo)
        prova("arrotondamenti", "arrotonda", v, precisione=1, arrotondamento=modo)
    for a, b in (("1", "-1"), ("-0", "0"), ("-0", "-0"), ("1.00", "-1")):
        prova("arrotondamenti", "somma", a, b, arrotondamento=modo)
        prova("arrotondamenti", "sottrai", a, b, arrotondamento=modo)
for a, b in [("1", "8"), ("100", "4"), ("1.00", "2"), ("100", "0.5"), ("1", "3"), ("2", "3"), ("1e10", "1e-10"), ("0", "3.00"), ("0.00", "3"), ("1e28", "1"), ("1e28", "7"), ("99999", "1.0"), ("-7", "2"), ("7", "-2"), ("-7.5", "2.00"), ("1e-5", "3"), ("6", "0.3"),
             ("1.20", "0.1"), ("123.456", "1e-20"), ("1", "1e5"), ("1e2000", "1"), ("1", "1e-2000"), ("5", "1.000")]:
    for op in DUE:
        prova("coppie", op, a, b)
        prova("coppie", op, a, b, precisione=4)
for v in ("0", "-0", "0.0", "0e5", "4", "4.00", "0.04", "0.4", "2", "1e3", "1e4", "1e-3", "-1", "152.2756", "10", "99.999", "Infinity", "-Infinity", "NaN", "100", "1.000", "123456789"):
    for p in (28, 3, 1):
        prova("radice", "radice", v, precisione=p)
        prova("radice", "radice", v, precisione=p, arrotondamento="ROUND_UP")
for v in ("100", "-100.00", "0.00", "-0.0", "1.2300", "99.99", "1e5", "12000e-3", "Infinity"):
    prova("normalizza", "normalizza", v)
    prova("normalizza", "normalizza", v, precisione=2)
r = seme(20261227)


def numero():
    if r.random() < .06:
        return r.choice(["0", "-0", "0.00", "0e4", "Infinity", "-Infinity", "NaN"])
    c = str(r.choice([r.randint(0, 9), r.randint(0, 999), r.randint(0, 10**8), r.randint(1, 99) * 10 ** r.randint(0, 5), 10 ** r.randint(1, 6) - 1, r.randint(0, 200) * 5]))
    p = r.randint(0, len(c))
    c = c[:p] + ("." if r.random() < .8 else "") + c[p:]
    return r.choice(["", "", "-"]) + c + (f"e{r.randint(-12, 12)}" if r.random() < .25 else "")


for i in range(1800):
    op = r.choice(DUE + UNO) if i % 4 else r.choice(["dividi", "resto", "quantizza", "radice"])
    args = [numero() for _ in range(1 if op in UNO else 2)]
    if op == "quantizza" and r.random() < .7:
        args[1] = f"1e{r.randint(-6, 3)}"
    prova("casuali", op, *args, precisione=r.choice([1, 2, 3, 5, 9, 28]), arrotondamento=r.choice(MODI))
a, b = ("".join(r.choices("0123456789", k=2000)).lstrip("0") for _ in range(2))
for op in DUE[:6]:
    prova("prestazioni", op, a, b[:1500], precisione=2000, secondi=5)
prova("prestazioni", "radice", a, precisione=2000, secondi=5)
fine()
