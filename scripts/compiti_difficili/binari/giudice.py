import math
import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("binari.py", {"struct", "_struct", "array", "ctypes", "_ctypes", "pickle", "_pickle", "marshal", "importlib", "mmap", "socket", "wave"}, {"memoryview"})


def prova(cat, nome, *args, secondi=5):
    def nostro():
        import binari
        return getattr(binari, nome)(*args)
    dato = repr(args) if len(repr(args)) < 260 else "grande"
    caso(cat, f"{nome}{dato}", esito(lambda: getattr(rif, nome)(*args), (ValueError,)), nostro, secondi=secondi)


for f in ["", "@", "<", "bi", "ib", "bhilq", "<bhilq", "=bhilq", "!bhilq", "lL", "<lL", "nNP", "<n", ">P", "=N", "b0i", "<b0i", "b0q", "3s", "s3s", "10p", "x", "3x", "bxi", "0x", " b i ", "2 b", "b 2h", "3", "b3", "bz", "b<i", "<@i", "i@",
          "?d", "ce", "bed", "=cd", "2h3b", "-1b", "0s", "b\ti", "b\ni", "B", "O", "t", "u", "g", "007b", "xq", "hx0l", "cf", "bP"]:
    prova("dimensione", "dimensione", f)
P = [("b", -128), ("b", 127), ("b", 128), ("b", -129), ("B", 0), ("B", 255), ("B", -1), ("B", 256), (">h", -32768), ("<H", 65535), ("H", 65536), ("i", 2**31 - 1), ("i", 2**31), ("<l", 2**31), ("l", 2**31), ("L", 2**64 - 1), ("L", 2**64),
     (">L", 2**32 - 1), ("q", -2**63), ("q", 2**63), ("Q", 2**64 - 1), ("n", -5), ("N", 5), ("N", -5), ("P", 1234), ("b", True), ("b", 1.0), ("b", "1"), ("b", None), ("i", b"1"), ("?", 0), ("?", 5), ("?", None), ("?", ""), ("?", b"a"), ("?", 0.0),
     ("c", b"a"), ("c", b""), ("c", b"ab"), ("c", "a"), ("c", 97), ("3s", b"ab"), ("3s", b"abcd"), ("s", b"xyz"), ("0s", b"ab"), ("3s", "abc"), ("5p", b"ab"), ("5p", b"abcdef"), ("1p", b"ab"), ("300p", b"a" * 299), ("257p", b"b" * 256), ("5p", "ab"),
     ("b",), ("b", 1, 2), ("2b", 1), ("2s", b"a", b"b"), ("x",), ("x", 1), ("0b",), ("0b", 1), ("bi", 1, 2), ("b0i", 1), ("=bi", 1, 2), (">bi", 1, 2), ("!hhl", 1, 2, 3), ("bxh", 1, 2), ("cid", b"a", 1, 2.5), ("3xb", 1), ("2h x c", 1, 2, b"z"), ("hq", 1, 2)]
for args in P:
    prova("impacchetta", "impacchetta", *args)
DEC = [0.0, -0.0, 1.0, -1.5, 0.1, math.pi, math.inf, -math.inf, math.nan, 1e40, -1e40, 3.4028234663852886e38, 3.4028235677973362e38, 3.4028235677973366e38, 65504.0, 65519.99, 65520.0, 1e-45, 7e-46, 7.1e-46, 1.1754943508222875e-38, 1.1754942e-38,
       5.96e-8, 2.98e-8, 2.99e-8, 6.1e-5, 6.09e-5, 1.00048828125, 1.00146484375, 2049.0, 2051.0, 16777217.0, 16777219.0, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, 3, -7, True, 10**400, 2**53 + 1, "1", None, b"1"]
for v in DEC:
    for f in ("<e", ">f", "d"):
        prova("decimali", "impacchetta", f, v)
for f, d in [("<e", b"\x01\x00"), ("<e", b"\xff\x03"), ("<e", b"\x00\x7c"), ("<e", b"\x00\xfc"), ("<e", b"\x01\x7c"), (">f", b"\x00\x00\x00\x01"), (">f", b"\x7f\x7f\xff\xff"), (">f", b"\x80\x00\x00\x00"), (">d", b"\x00" * 7 + b"\x01"), (">d", b"\x7f\xf0" + b"\x00" * 6),
             ("b", b"\xff"), ("B", b"\xff"), ("?", b"\x02"), ("?", b"\x00"), ("5p", b"\x02abcd"), ("5p", b"\x09abcd"), ("1p", b"\x09"), ("3s", b"a\0b"), ("0s", b""), ("i", b"123"), ("i", b"12345"), ("bi", b"\1abc\2\0\0\0"), ("3xb", b"abc\1"),
             ("b0i", b"\1\0\0\0"), ("b0i", b"\1"), ("", b""), ("", b"a"), ("2c", b"ab"), ("bh", b"\1\0\2\0"), (">bh", b"\1\0\2"), ("nN", b"\xff" * 16)]:
    prova("spacchetta", "spacchetta", f, d)
r = seme(20261227)
LIM = {"b": 7, "B": 8, "h": 15, "H": 16, "i": 31, "I": 32, "l": 31, "L": 32, "q": 63, "Q": 64, "n": 63, "N": 64, "P": 64}


def decimale(c):
    t = r.random()
    if t < .15:
        return r.choice([0.0, -0.0, math.inf, math.nan, 1, -3])
    e = {"e": 26, "f": 152, "d": 1070}[c]
    return r.choice([-1, 1]) * r.uniform(1, 2) * 2.0 ** r.randint(-e, {"e": 15, "f": 127, "d": 1000}[c])


for i in range(1200):
    f, valori = r.choice(["", "@", "=", "<", ">", "!"]), []
    codici = "xcbB?hHiIlLqQefdsp" + ("nNP" if f in ("", "@") else "")
    for _ in range(r.randint(1, 6)):
        c, n = r.choice(codici), r.choice([None, None, 0, 1, 2, 3, 5])
        if c == "p":
            n = n or 4
        f += r.choice(["", "", " "]) + ("" if n is None else str(n)) + c
        for _ in range(0 if c == "x" else 1 if c in "sp" or n is None else n):
            if c in LIM:
                b = LIM[c]
                valori.append(r.randint(0 if c.isupper() else -2**b, 2**b - 1) if r.random() < .97 or c == "P" else 2**b)
            else:
                valori.append(decimale(c) if c in "efd" else r.random() < .5 if c == "?" else bytes(r.choices(range(256), k=1 if c == "c" else r.randint(0, 6))))
    prova("casuali_impacchetta", "impacchetta", f, *valori)
    if i % 2:
        lungo = rif.dimensione(f)
        # nei NaN il contenuto non si vede da Python: qui servono solo byte qualunque
        prova("casuali_spacchetta", "spacchetta", f, bytes(r.choices(range(256), k=lungo + (r.random() < .05))))
interi, reali = [r.randint(-2**31, 2**31 - 1) for _ in range(200_000)], [r.uniform(-1e9, 1e9) for _ in range(200_000)]
prova("prestazioni", "impacchetta", "<200000i", *interi, secondi=20)
prova("prestazioni", "impacchetta", ">200000d", *reali, secondi=20)
prova("prestazioni", "spacchetta", "<200000i", rif.impacchetta("<200000i", *interi), secondi=20)
prova("prestazioni", "spacchetta", ">200000f", rif.impacchetta(">200000f", *reali), secondi=20)
fine()
