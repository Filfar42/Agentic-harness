import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("differenze.py", {"difflib", "importlib", "unittest", "doctest", "subprocess", "filecmp"})


def prova(cat, nome, *args, secondi=5, **op):
    def nostro():
        import differenze
        return getattr(differenze, nome)(*args, **op)
    dato = repr(args) if len(repr(args)) < 260 else "grande"
    caso(cat, f"{nome}{dato} {op}", esito(lambda: getattr(rif, nome)(*args, **op), (ValueError,)), nostro, secondi=secondi)


C = [("", ""), ("a", ""), ("", "a"), ("abc", "abc"), ("abcd", "bcde"), ("ab", "ba"), ("abxcd", "abcd"), ("qabxcd", "abycdf"), ("aaa", "aa"), ("aa", "aaa"), ("abab", "baba"), ("private Thread", "private volatile Thread"), ("abcabba", "cbabac"), ("aXbXc", "aYbYc"),
     (["a", "b", "c"], ["b", "c", "d"]), (["x"], []), ("tide", "diet"), ("diet", "tide")]
for a, b in C:
    prova("passi", "passi", a, b)
    prova("passi", "somiglianza", a, b)
lungo = "ab" * 100
for a, b in [(lungo, lungo), (lungo, lungo[1:]), ("x" + lungo, lungo + "x"), ("abc" * 70 + "z", "abc" * 70 + "y"), ("z" + "b" * 200, "b" * 200), ("b" * 200, "z" + "b" * 200), ("q" + "b" * 198 + "z", "q" + "b" * 198), ("q" + "b" * 198 + "z", "q" + "b" * 199)]:
    for salta in (True, False):
        prova("comuni", "passi", a, b, salta)
        prova("comuni", "somiglianza", a, b, salta)
R = lambda t: [x + "\n" for x in t]
base = R("abcdefghijklmnopqrstuvwxyz")
U = [([], []), (base, base), (base, []), ([], base), (base, base[1:]), (base, base[:-1]), (base, R("abcdXfghijklmnopqrstuvwxyz")), (base, R("abcXefghijklXnopqrstuvwxyz")), (base, R("aXcdefghijXlmnopqrstuvwxyz")), (base, R("abcdXYfghijklmnpqrstuvwxyz")), (R("a"), R("b")), (R("a"), R("ab")),
     (R("ab"), R("a")), (["a"], ["b\n"]), (base, ["zero\n", *base]), (base, base[:10] + base[14:]), (base, base[:10] + ["n1\n", "n2\n"] + base[10:])]
O = [{}, {"n": 0}, {"n": 1}, {"n": 5}, {"n": 100}, {"fromfile": "a.txt", "tofile": "b.txt"}, {"fromfile": "a", "tofile": "b", "fromfiledate": "ieri", "tofiledate": "oggi"}, {"lineterm": ""}, {"tofiledate": "oggi", "lineterm": ""}]
for op in O:
    for a, b in U:
        prova("unificato", "unificato", a, b, **op)
        prova("contestuale", "contestuale", a, b, **op)
P = ["pipo", "pluto", "pippa", "pippo", "pappo", "topo", "PIPPO", "", "p", "pippone", "opipp", "pippo"]
for w in ("pippo", "pi", "", "xyz", "topolino"):
    for n in (1, 3, 20, 0, -1):
        for c in (0.0, .5, .6, .8, 1.0, 1.1, -0.1):
            prova("simili", "simili", w, P, n, c)
r = seme(20261227)
for i in range(1200):
    alfabeto = r.choice(["ab", "abc", "abcdefgh"])
    a = r.choices(alfabeto, k=r.randint(0, 25))
    b = list(a)
    for _ in range(r.randint(0, 6)):
        k = r.randint(0, len(b))
        if r.random() < .4:
            del b[k:k + r.randint(1, 3)]
        else:
            b[k:k + r.randint(0, 2)] = r.choices(alfabeto + "XY", k=r.randint(0, 3))
    t = i % 4
    if t == 0:
        prova("casuali_passi", "passi", "".join(a), "".join(b))
        prova("casuali_passi", "somiglianza", "".join(a), "".join(b))
    elif t == 3:
        parole = ["".join(r.choices(alfabeto, k=r.randint(1, 6))) for _ in range(12)]
        prova("casuali_simili", "simili", "".join(a[:6]), parole, r.randint(1, 8), r.choice([.3, .5, .6]))
    else:
        op = {"n": r.choice([0, 1, 2, 3])} if r.random() < .8 else {}
        prova("casuali_righe", ("", "unificato", "contestuale")[t], R(a), R(b), **op)
for i in range(60):
    a = r.choices("abcdefghijklmnopqrstuvwxyz" if i % 2 else [chr(k) for k in range(40, 40 + 110)], k=r.randint(190, 420), weights=None)
    b = list(a)
    for _ in range(r.randint(1, 12)):
        k = r.randint(0, len(b))
        b[k:k + r.randint(0, 4)] = r.choices("abcXYZ", k=r.randint(0, 4))
    prova("casuali_lunghe", "passi", "".join(a), "".join(b), r.random() < .7)
grande = [f"riga {i} {i * i % 97}\n" if i % 9 else "\n" for i in range(5000)]
nuovo = [x for i, x in enumerate(grande) if i % 211] + ["fine\n"]
prova("prestazioni", "unificato", grande, nuovo, secondi=20)
prova("prestazioni", "passi", grande, nuovo, secondi=20)
fine()
