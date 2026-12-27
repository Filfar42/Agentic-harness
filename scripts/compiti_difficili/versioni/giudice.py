import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, nome, *args, secondi=5):
    def nostro():
        import versioni
        return getattr(versioni, nome)(*args)
    caso(cat, f"{nome}{args}", esito(lambda: getattr(rif, nome)(*args), (ValueError,)), nostro, secondi=secondi)


ORDINATE = ["0.0.0", "0.0.1", "0.9.10", "0.10.0", "1.0.0-0", "1.0.0-2", "1.0.0-10", "1.0.0--", "1.0.0-1a", "1.0.0-A", "1.0.0-alfa", "1.0.0-alfa.1", "1.0.0-alfa.1.0", "1.0.0-alfa.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.0+a", "1.0.0+001", "1.0.1-x-y.z", "2.0.0", "10.0.0"]
for a in ORDINATE:
    for b in ORDINATE:
        prova("confronta", "confronta", a, b)
for v in ["1", "1.0", "1.0.0.0", "01.0.0", "1.00.0", "1.0.0-", "1.0.0+", "1.0.0-01", "1.0.0-a..b", "1.0.0-a.", "1.0.0-a_b", "1.0.0+a+b", "1.0.0+a.", "v1.0.0", " 1.0.0", "1.0.0 ", "1.0.0\n", "-1.0.0", "1.-1.0", "", "a.b.c", "1.0.x", "1.0.0-00a", "1.0.0-0a.0", "1.0.0+01.-", "1.0.0-a+b-c", "\u0661.0.0", "1.0.0-\u0661"]:
    prova("versioni_scritte", "confronta", v, "1.0.0")
    prova("versioni_scritte", "soddisfa", v, "*")
VERS = ["0.0.0", "0.0.3", "0.0.4", "0.1.0", "0.2.3", "0.2.9", "0.3.0", "1.0.0", "1.2.0", "1.2.3", "1.2.4", "1.3.0", "1.9.0", "2.0.0", "2.1.0", "3.0.0", "1.2.3-beta", "1.2.3-beta.2", "1.2.3-rc", "1.3.0-rc", "1.2.0-a", "2.0.0-a", "0.0.0-a", "1.2.3+b", "0.1.0-a", "2.0.0-0"]
VINC = ["*", "", "x", "X.x.*", "1", "1.x", "1.2", "1.2.*", "=1.2", "1.2.3", "=1.2.3", "=1.2.3-beta", ">1", ">1.2", ">1.2.3", ">1.2.3-beta", ">=1", ">=1.2", ">=1.2.3-beta", "<1", "<1.2", "<1.2.3", "<1.2.3-rc", "<=1", "<=1.2", "<=1.2.3", "<=1.2.3-beta", ">*", "<*", ">=*", "<=*", "=*", "^*", "~*",
        "~1", "~1.2", "~1.2.3", "~1.2.3-beta", "~0.0.3", "~0", "^1", "^1.2", "^1.2.3", "^1.2.3-beta", "^0.2.3", "^0.0.3", "^0.0", "^0", "^0.0.0", "^0.1", "^0.0.0-a", "^0.x", "1.2.3 - 2", "1.2 - 1.2.3", "1 - 1", "1.2.3-beta - 1.9.0", "0.1.0 - 1.2.3-beta", "* - 1", "1 - *", ">=1 <2", ">=1.2.3-beta <2.0.0-b", "^1.2.3 2.0.0-a", ">=1 <2.0.0-a",
        "1.x || 3", "^0.2.3||^2", "0.0.3 ||", "|| 3", "1.2.3-beta || 2", "  >=1   <1.3 ", "2 - 1", ">2 <1", "* 1.2.3-rc", "1.2.3-rc *", ">=1.0.0 || 1.2.3-beta", "1.2.3-rc || ^1.2 || 2", "<3 || >=2.0.0-b", ">1.2.x", "<=1.x.x"]
for c in VINC:
    for v in VERS:
        prova("vincoli_validi", "soddisfa", v, c)
for c in ["01", "1.02", "1.2.3.4", "1.", ".1", "1..2", "x.1", "1.x.3", "1.*-a", "1.2-a", "1-a", "1.2.3-", "1.2.3-01", "1.2.3+b", "=>1", "==1", "> 1", "^ 1", "1 -2", "1- 2", "1 -", "- 1", "1 - 2 3", "0 1 - 2", "1 - 2 - 3", ">=1 - 2", "1 - <2", "1 | 2", "a", ">", "^", "v1", "1,2", "* || a", "1.2.3 || 01", "!1", "~>1", "-", "1 || 2 -", "xx", "**"]:
    prova("vincoli_sbagliati", "soddisfa", "1.2.3", c)
    prova("vincoli_sbagliati", "risolvi", {"a": {"1.2.3": {}, "1.0.0": {"b": c}}}, {"a": "1.2.3"})
R = [({}, {}), ({"a": {"1.0.0": {}}}, {}), ({}, {"a": "*"}), ({"a": {}}, {"a": "*"}), ({"a": {"1.0.0": {}, "1.10.0": {}, "1.9.0": {}}}, {"a": "1"}), ({"a": {"1.0.0": {}, "2.0.0-a": {}}}, {"a": "*"}), ({"a": {"1.0.0": {}, "2.0.0": {"z": "*"}}}, {"a": "*"}),
     ({"a": {"2.0.0": {"b": "1"}, "1.0.0": {"b": "2"}}, "b": {"1.0.0": {}, "2.0.0": {}}}, {"a": "*", "b": "2"}), ({"a": {"1.0.0": {"b": "*"}}, "b": {"1.0.0": {"a": "*"}, "2.0.0": {"a": "2"}}}, {"a": "*"}), ({"a": {"1.0.0": {"b": "*"}}, "b": {"1.0.0": {"a": "*"}}, "c": {"1.0.0": {}}}, {"c": "*"}),
     ({"b": {"2.0.0": {"a": "*"}, "1.0.0": {}}, "a": {"1.0.0": {}}}, {"b": "*"}), ({"b": {"2.0.0": {"c": "*"}, "1.0.0": {}}, "c": {"1.0.0": {}}}, {"b": "*"}), ({"a": {"1.0.0": {"a": "1"}, "2.0.0": {"a": "1"}}}, {"a": "*"}),
     ({"a": {"1.0.0": {"c": "1"}}, "b": {"1.0.0": {"c": "2"}}, "c": {"1.0.0": {}, "2.0.0": {}}}, {"a": "*", "b": "*"}), ({"m": {"1.0.0": {"a": "*"}, "2.0.0": {"z": "*"}}, "a": {"1.0.0": {}}, "z": {"1.0.0": {}}}, {"m": "*"}), ({"m": {"2.0.0": {"a": "*"}, "1.0.0": {"z": "*"}}, "a": {"1.0.0": {}}, "z": {"1.0.0": {}}}, {"m": "*"}),
     ({"a": {"01.0.0": {}}}, {}), ({"a": {"1.0.0+x": {}, "0.1.0": {}}}, {"a": "*"}), ({"a": {"1.0.0": {}}}, {"a": "bah"}), ({"m": {"1.0.0": {"a": "*"}}, "a": {"1.0.0": {}, "2.0.0": {"b": "*"}}, "b": {"1.0.0": {}}}, {"m": "*"})]
for args in R:
    prova("scelta", "risolvi", *args)
r = seme(20261227)
n = lambda: r.choice("0011123")
ante = lambda p: r.choice(["-a", "-b", "-a.1", "-1", "-a.b"]) if r.random() < p else ""


def condizione():
    t = r.random()
    parti = [n(), n(), n()] if t < .5 else [n(), n()] if t < .7 else [n(), r.choice("x*")] if t < .75 else [n()] if t < .95 else ["*"]
    return r.choice(["", "=", ">", ">=", "<", "<=", "^", "^", "~", "~"]) + ".".join(parti) + (ante(.4) if len(parti) == 3 else "")


def vincolo():
    alt = []
    for _ in range(r.choice([1, 1, 1, 2])):
        if r.random() < .15:
            alt.append(f"{n()}.{n()}.{n()}{ante(.3)} - {n()}.{n()}" + (f".{n()}{ante(.3)}" if r.random() < .5 else ""))
        else:
            alt.append(" ".join(condizione() for _ in range(r.choice([1, 1, 2]))))
    return r.choice(["||", " || "]).join(alt)


for i in range(1500):
    prova("casuali_soddisfa", "soddisfa", f"{n()}.{n()}.{n()}{ante(.4)}", vincolo())
for i in range(500):
    nomi = "abcdef"[:r.randint(2, 6)]
    pacchetti = {}
    for p in nomi:
        vs = r.sample(["0.1.0", "1.0.0", "1.1.0", "1.10.0", "2.0.0", "2.1.0-a", "3.0.0"], r.randint(1, 4))
        pacchetti[p] = {v: {d: r.choice(["*", "1", "2", "<2", ">=1", "^1.1", "<=1.1", "0 || 2", ">1.1"]) for d in r.sample(nomi + "z" * (r.random() < .05), r.choice([0, 0, 1, 1, 2]))} for v in vs}
    prova("casuali_scelta", "risolvi", pacchetti, {p: r.choice(["*", "*", "1", "<3", ">0"]) for p in r.sample(nomi, r.choice([1, 1, 2]))})
nomi = [f"p{i:02}" for i in range(14)]
for avanti in (1, -1):
    catena = {}
    for i, p in enumerate(nomi):
        dopo = nomi[i + avanti] if 0 <= i + avanti < 14 else None
        catena[p] = {f"{k}.0.0": {dopo: f"{k}.0.0"} if dopo else {} for k in range(1, 9) if dopo or k == 2}
    prova("prestazioni", "risolvi", catena, {nomi[0] if avanti == 1 else nomi[-1]: "*"}, secondi=20)
    prova("prestazioni", "risolvi", catena, {nomi[0] if avanti == 1 else nomi[-1]: ">2"}, secondi=20)
fine()
