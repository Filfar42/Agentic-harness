import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("acapo.py", {"textwrap", "re", "_sre", "argparse", "importlib", "inspect", "pydoc"})


def prova(cat, nome, *args, secondi=5, **op):
    def nostro():
        import acapo
        return getattr(acapo, nome)(*args, **op)
    dato = repr(args) if len(repr(args)) < 260 else "grande"
    caso(cat, f"{nome}{dato} {op}", esito(lambda: getattr(rif, nome)(*args, **op), (ValueError,)), nostro, secondi=secondi)


FRASE = "Il treno delle 8.15 non parte. Prendi quello dopo! Va bene?  Si', \"certo.\" Ci vediamo alla stazione-centrale di Reggio-Emilia -- forse--domani."
A = [("", {}), ("   ", {}), ("  a  ", {}), ("  a  b", {"width": 3}), (FRASE, {"width": 20}), (FRASE, {"width": 9}), (FRASE, {"width": 1}), (FRASE, {"width": 25, "fix_sentence_endings": True}),
     (FRASE, {"width": 12, "break_on_hyphens": False}), (FRASE, {"width": 6, "break_long_words": False}), (FRASE, {"width": 6, "break_long_words": False, "break_on_hyphens": False}),
     (FRASE, {"width": 15, "drop_whitespace": False}), (FRASE, {"width": 20, "initial_indent": "* ", "subsequent_indent": "    "}), ("a\tb\n\tc", {"width": 10}), ("a\tb\n\tc", {"width": 10, "tabsize": 4}),
     ("a\tb\n\tc", {"width": 10, "expand_tabs": False}), ("a\tb\nc d", {"width": 10, "expand_tabs": False, "replace_whitespace": False}), ("a b\nc d", {"width": 5, "replace_whitespace": False}),
     ("abcdefghij", {"width": 4}), ("ab abcdefghij", {"width": 4}), ("a", {"width": 0}), ("a", {"width": -1}), ("", {"width": 0}), ("abc", {"width": 3, "initial_indent": "   "}), ("abc def", {"width": 2, "subsequent_indent": "  "})]
A += [("La CEE. Poi il n. 5! \"No?\" Si'. A. B", {"width": w, "fix_sentence_endings": True}) for w in (12, 60)]
TRATTINI = ["aa-bb", "a-b", "a-bb-cc", "aa-b", "aa-b-c", "--opzione", "-x", "aa--bb", "aa---bb", "a -- b", "aa-1", "10-20", "e-mail", "aa-bb-", "'aa'--'bb'", "aa--", "--aa--bb", "a-a-a-a", "aa_-_bb", "l'aa-bb", "aa.--bb",
            "aaa-bbb-ccc-ddd", "a-.-bb", "x-a-bb", "aa-b.c", "-aa-bb", "a--b-cc", "ab-c-de", "a-1-bb", "a-!-bb"]
A += [(t, {"width": w}) for t in TRATTINI for w in (1, 3, 5)]
MAX = [{"max_lines": 1}, {"max_lines": 2}, {"max_lines": 2, "placeholder": "..."}, {"max_lines": 3, "placeholder": " (segue)"}, {"max_lines": 2, "drop_whitespace": False}, {"max_lines": 1, "initial_indent": ">> "},
       {"max_lines": 2, "subsequent_indent": "   "}, {"max_lines": 2, "break_long_words": False}, {"max_lines": 0}, {"max_lines": 1, "placeholder": ""}]
for t, op in A:
    prova("avvolgi", "avvolgi", t, **op)
for op in MAX:
    for w in (5, 8, 12, 30, 200):
        prova("max_lines", "avvolgi", FRASE, width=w, **op)
        prova("max_lines", "avvolgi", "aaaaaaaaaaaaaaaa bb  ", width=w, **op)
for t in ("", "  uno   due\n tre ", "unoduetrequattro cinque", "uno-due-tre quattro cinque", FRASE):
    for w in (4, 5, 8, 12, 20, 200):
        for op in ({}, {"placeholder": "..."}, {"placeholder": ""}):
            prova("accorcia", "accorcia", t, w, **op)
for t in ("", "  a\n  b", "  a\n b", " a\n\tb", "\ta\n\t b", "  a\n\n  b", "  a\n   \n  b", "   ", "  a\n ", "a\n  b", "  a\\\n  b\r\n  c", "\n\n", "  a\n  \tb\n", "\x0b a\n\x0b b"):
    prova("margini", "togli_margine", t)
    prova("margini", "rientra", t, "> ")
r = seme(20261227)
PEZZI = ["a", "bb", "ccc", "Dd", "parola", "lunghissima", "-", "--", ".", "!", '"', "'", ",", "7", "_", "(", " ", " ", " ", " ", "  ", "\n", "\t", "\x0b", "?", "&"]
for i in range(1500):
    t = "".join(r.choices(PEZZI, k=r.randint(0, 25)))
    if i % 10 == 9:
        t = "\n".join(r.choice(["", " ", "  ", "\t", "  \t", "    "]) + r.choice(["", "a", "b c", " ", "\t"]) for _ in range(r.randint(1, 4)))
        prova("casuali_margini", "togli_margine", t)
        continue
    op = {}
    for nome, valori, p in (("initial_indent", ["  ", "* ", "\t"], .2), ("subsequent_indent", ["  ", "    "], .2), ("expand_tabs", [False], .2), ("tabsize", [0, 1, 4], .2), ("replace_whitespace", [False], .25),
                            ("fix_sentence_endings", [True], .3), ("break_long_words", [False], .25), ("break_on_hyphens", [False], .25), ("drop_whitespace", [False], .3), ("placeholder", ["...", "", " >", "  +  "], .25)):
        if r.random() < p:
            op[nome] = r.choice(valori)
    if i % 5 == 4:
        prova("casuali_accorcia", "accorcia", t, r.randint(4, 30), **op)
        continue
    if r.random() < .4:
        op["max_lines"] = r.randint(1, 4)
    # con un rientro piu' largo della riga textwrap puo' non finire mai
    minimo = max(1, *(len(op.get(k, "")) for k in ("initial_indent", "subsequent_indent")))
    prova("casuali_avvolgi", "avvolgi", t, width=r.randint(minimo, 24), **op)
prova("prestazioni", "avvolgi", "parola piu' lunga-corta. " * 40_000, secondi=20)
prova("prestazioni", "avvolgi", "a-" * 100_000, break_long_words=False, secondi=20)
fine()
