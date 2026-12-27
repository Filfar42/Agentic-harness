import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("configura.py", {"configparser", "importlib", "logging", "distutils", "setuptools"})


def prova(cat, t, modo="base", secondi=5, **op):
    try:
        atteso = esito(lambda: rif.leggi(t, modo, **op), (ValueError,))
    except (AttributeError, TypeError):
        return    # i due casi che la richiesta esclude

    def nostro():
        import configura
        return configura.leggi(t, modo, **op)
    caso(cat, f"leggi({repr(t) if len(t) < 300 else 'grande'}, {modo!r}, {op})", atteso, nostro, secondi=secondi)


T = ["", "\n", "[a]", "[a]\n", "[]\nx=1", "[a]\nx=1\n[a]\ny=2", "[a]\nx=1\nx=2", "[a]\nX=1\nx=2", "[a]\nX=1", "[A]\nx=1\n[a]\nx=2", "x=1\n[a]", "[a]\nx", "[a]\nx=", "[a]\n=1", "[a]\nx = a = b", "[a]\nx: a = b", "[a]\nx = a : b",
     "[a]\nx=1\n  2\n  3", "[a]\nx=1\n\n  2\n\n\n", "[a]\nx=\n  1\n  2", "[a]\nx=1\n  y=2\nz=3", "  [a]\n  x=1\n  y=2\n    3", "[a]\nx=1\n [b]\ny=2", "[a]\n  x=1\n y=2\n  z=3", "[a]\nx=1\n# c\n  2", "[a]\nx=1\n  # c\n  2", "[a]\nx=1\n  ; c\n\n  2", "[a]\nx=1 # c", "[a]\nx=1 ; c",
     "# c\n[a] ; c\n; d\nx=1", "[a]b\nx=1", "[a]]\nx=1", "[a [b]\nx=1", "[ a ]\nx=1", "[a\nx=1", "[DEFAULT]\nx=1\n[a]\ny=2\n[b]\nx=3", "[DEFAULT]\nx=1", "[DEFAULT]\nx=1\n[DEFAULT]\ny=2\n[a]", "[DEFAULT]\nx=1\n[DEFAULT]\nx=2\n[a]", "[a]\nx y = 1 2", "[a]\nx\t=\t1\t",
     "[a]\nx=1\n\ty=2", "[a]\nx=1\n   \n  2", "[a]\nx = \"1\"", "[a]\nx=1\n[b]\n  2", "[a]\n[b]\n[c]", "[a]\nx=1\n=2\n 3", "[a]\n x\nx=1", "[a]\nx==1", "[a]\n[b]=1"]
OP = [{}, {"allow_no_value": True}, {"strict": False}, {"inline_comment_prefixes": ("#", ";")}, {"empty_lines_in_values": False}, {"default_section": "a"}, {"delimiters": ("=",)}, {"comment_prefixes": ("//",)}, {"delimiters": (" ", "=>"), "allow_no_value": True}]
for op in OP:
    for t in T:
        prova("righe", t, None, **op)
for t in ["[a]\nx=1 #c\n  2 #d\n#e\n  3", "[a]\nx=a#b #c", "[a]\nx= #c", "[a]\n#x=1\nx#=1", "[a] #c\nx=1", "[a]\nx=a ;b #c", "[a]\nx=1\n   #c\n  2", "[a]\nx=;1", "[a]\nx=1 ;;"]:
    for op in ({"inline_comment_prefixes": ("#",)}, {"inline_comment_prefixes": ("#", ";")}, {"inline_comment_prefixes": (";;", ";")}, {"inline_comment_prefixes": "#", "empty_lines_in_values": False}):
        prova("commenti", t, None, **op)
B = ["%(x)s", "%%", "%", "%x", "%(x)", "%(x)d", "%(X)s", "%(manca)s", "%(y)s", "%()s", "a%(x)sb%(x)sc", "%(z)s", "%%(x)s", "100%%", "%(c)s", "%(x)s%", "%(a:x)s", "%(e)s", "$x ${x}"]
for v in B:
    prova("base", f"[DEFAULT]\nc=%(x)s!\n[a]\nx=1\ny={v}\nz=%(y)s\ne=50%%\n[b]\nx=2", "base")
E = ["${x}", "$$", "$", "$x", "${x", "${X}", "${manca}", "${y}", "${}", "a${x}b${x}c", "${b:x}", "${b:w}", "${b:manca}", "${manca:x}", "${b:x:y}", "${DEFAULT:c}", "${c}", "${b:c}", "$${x}", "${B:x}", "${b:X}", "${:x}", "${b:}", "${e}", "%(x)s"]
for v in E:
    prova("estesa", f"[DEFAULT]\nc=${{x}}!\n[a]\nx=1\ny={v}\nz=${{y}}\ne=5$$\n[b]\nx=2\nw=${{x}}${{x}}", "estesa")
for n in (8, 9, 10, 11, 12):
    prova("profondita", "[a]\n" + "".join(f"k{i}=%(k{i + 1})s\n" for i in range(n)) + f"k{n}=1", "base")
    prova("profondita", "[a]\n" + "".join(f"k{i}=${{k{i + 1}}}\n" for i in range(n)) + f"k{n}=1", "estesa")
r = seme(20261227)
for i in range(1500):
    modo = r.choice([None, "base", "estesa"])
    pezzi = {None: ["%", "$"], "base": ["%(x)s", "%(y)s", "%(Z)s", "%%"], "estesa": ["${x}", "${b:y}", "${DEFAULT:z}", "${Z}", "$$"]}[modo]
    v = lambda: "".join(r.choices(["1", "uno", " ", "=", ":", "#", " # ", " ;", *pezzi, *pezzi], k=r.randint(0, 3)))
    righe = []
    for _ in range(r.randint(1, 10)):
        t = r.random()
        if t < .25 or not righe:
            righe.append(r.choice(["", "", "", " "]) + r.choice(["[a]", "[b]", "[DEFAULT]", "[c d]"]))
        elif t < .65:
            righe.append(r.choice(["", "", "", "  "]) + r.choice("xyzXw") + r.choice(["=", " = ", ": ", " : "]) + v())
        elif t < .8:
            righe.append(r.choice(["  ", " ", "    ", "\t"]) + r.choice(["2", "tre", "k=1", "[b]", v()]))
        elif t < .9:
            righe.append(r.choice(["", "", "  "]))
        elif t < .97:
            righe.append(r.choice(["# c", "  ; c", "#", ";x=1"]))
        else:
            righe.append(r.choice(["w", "=1", "[", "[]"]))
    op = {}
    for nome, valori, p in (("allow_no_value", [True], .3), ("strict", [False], .6), ("inline_comment_prefixes", ["#", ("#", ";")], .3), ("empty_lines_in_values", [False], .3), ("default_section", ["b"], .1), ("delimiters", ["=", ":="], .15), ("comment_prefixes", ["#"], .15)):
        if r.random() < p:
            op[nome] = r.choice(valori)
    prova("casuali", "\n".join(righe) + r.choice(["", "\n"]), modo, **op)
prova("prestazioni", "".join(f"[s{i}]\n" + "".join(f"k{j} = v{j}\n" for j in range(99)) for i in range(1000)), secondi=20)
prova("prestazioni", "[s]\nk =\n" + "  riga\n" * 100_000, secondi=20)
fine()
