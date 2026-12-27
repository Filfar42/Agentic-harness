import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("parole.py", {"shlex", "re", "_sre", "importlib", "argparse"})


def prova(cat, nome, *args, secondi=5, **op):
    def nostro():
        import parole
        return getattr(parole, nome)(*args, **op)
    dato = repr(args) if len(repr(args)) < 200 else "grande"
    caso(cat, f"{nome}{dato} {op}", esito(lambda: getattr(rif, nome)(*args, **op), (ValueError,)), nostro, secondi=secondi)


D = ["", "   ", "a b", "a  b\tc\nd", "'a b' c", '"a b"c', "a'b'c\"d\"", "''", "a ''", '"" b', "a\\ b", "a\\", "'a\\'", '"a\\"b"', '"a\\\\b"', '"a\\nb"', "a\\\nb",
     "'a", '"a', '"a\\', "a #b", "a#b c", "#a\nb", "a #b\nc", "a # 'b\nc", "--x=1 -y", "a;b", "a\\'b", "'a'\"'\"'b'", "a\rb", "$x *?", "\\#a", "'#' a", "a\x0bb"]
for t in D:
    for commenti in (False, True):
        for posix in (True, False):
            prova("dividi", "dividi", t, commenti, posix)
G = [("a&&b||c;d", {"punteggiatura": True}), ("a & & b", {"punteggiatura": True}), ("a>>f 2>&1", {"punteggiatura": True}), ("~/x-y.z*?=", {"punteggiatura": True}), ("~/x-y.z*?=", {}),
     ("a-b+c", {}), ("a|b", {"punteggiatura": "|"}), ("a;b", {"punteggiatura": "|"}), ("a.b", {"punteggiatura": "."}), ("a#b\nc", {}), ("a#b\nc", {"posix": True}), ("a#b\n#x\nc", {}), ("(a)(b)", {"punteggiatura": True}),
     ("a'b'c", {}), ("a'b c'd", {}), ("'a'b", {}), ("'a'b", {"posix": True}), ("''", {}), ("'' ''", {"posix": True}), ("(''a)", {"posix": True}), ("a=b", {}), ("a=b", {"whitespace_split": True}),
     ("a;b c", {"whitespace_split": True, "punteggiatura": True}), ("a,b,,c", {"whitespace": ",", "whitespace_split": True}), ("a,b, c", {"whitespace": ",", "posix": True}), ("a%b", {"escape": "%", "posix": True}),
     ("|a b|", {"quotes": "|"}), ("'a\\'b'", {"posix": True, "escapedquotes": "'\""}), ("a//b\nc", {"commenters": "/"}), ("&&#x\na", {"punteggiatura": True}), ("&'a'", {"punteggiatura": True}), ("a\\b", {}), ("a\\ b", {"posix": True}),
     ("+a", {}), ("+a", {"whitespace_split": True}), ("a&\\b", {"punteggiatura": True, "posix": True}), ("a 'b", {}), ("&\n&", {"punteggiatura": True}), ("a#", {"posix": True}), ("''#x\nb", {"posix": True})]
for t, op in G:
    prova("gettoni", "gettoni", t, **op)
for parti in ([], [""], ["a", ""], ["a b"], ["it's"], ["'"], ["a@%+=:,./-_"], ["~"], ["a\n"], ["$x", "*", "#"], ['"'], ["a;b", "c"]):
    prova("unisci", "unisci", parti)
r = seme(20261227)
for i in range(1500):
    t = "".join(r.choices(["a", "b", "1", " ", " ", "'", '"', "\\", "#", "\n", "&", "|", "(", ";", "=", "-", ".", ",", "%", "+"], k=r.randint(0, 14)))
    if i % 3 == 0:
        prova("casuali_dividi", "dividi", t, r.random() < .5, r.random() < .6)
        continue
    op = {"posix": r.random() < .5}
    if r.random() < .6:
        op["punteggiatura"] = r.choice([True, True, "|", ";=", "&-"])
    if r.random() < .4:
        op["whitespace_split"] = r.random() < .8
    if r.random() < .2:
        op["whitespace"] = r.choice([" ", " \n,", ","])
    if r.random() < .15:
        op["commenters"] = r.choice(["", "%"])
    if r.random() < .15:
        op["quotes"] = r.choice(["'", '"'])
    if r.random() < .15:
        op["escape"] = r.choice(["", "+"])
    if r.random() < .15:
        op["escapedquotes"] = r.choice(["", "'", "'\""])
    prova("casuali_gettoni", "gettoni", t, **op)
prova("prestazioni", "dividi", "parola 'due parole' " * 50_000, secondi=20)
prova("prestazioni", "dividi", "'" + "ab " * 60_000 + "'", secondi=20)
prova("prestazioni", "gettoni", "a&&b;" * 200_000, punteggiatura=True, secondi=20)
fine()
