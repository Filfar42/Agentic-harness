import sys

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, seme
from riferimento import Permessi as Rif


def gioca(classe, mosse, domande):
    """Le mosse con il loro esito, poi le domande."""
    p, storia = classe(), []

    def fai(nome, args):
        try:
            return getattr(p, nome)(*args)
        except ValueError:
            return "ValueError"
    for nome, *args in mosse:
        storia.append((nome, fai(nome, args)))
    for u, a, dove, t in domande:
        storia.append((u, a, dove, t, fai("perche", (u, a, dove, t)), fai("puo", (u, a, dove, t))))
    for a, dove, t in sorted({d[1:] for d in domande}):
        storia.append((a, dove, t, fai("chi_puo", (a, dove, t))))
    return storia


def prova(cat, nome, mosse, domande, secondi=5):
    domande = [(*d, 0)[:4] for d in domande]

    def nostro():
        from permessi import Permessi
        return gioca(Permessi, mosse, domande)
    caso(cat, f"{nome}: {mosse} {domande}", esito(lambda: gioca(Rif, mosse, domande)), nostro, secondi=secondi)


A, T, R, X, B, S, L = "aggiungi", "togli", "regola", "cancella", "blocca", "sblocca", "delega"
P = {
    "errori": [("nomi", [(A, "", "@g"), (A, "u", "g"), (A, "*", "@g"), (A, "@g", "@g"), (A, "u", "*"), (R, "", "l", "/", True), (R, "u", "", "/", True), (L, "u", "u", "l", "/", 5), (L, "@g", "u", "l", "/", 5), (L, "u", "@g", "l", "/", 5), (L, "*", "u", "l", "/", 5), (L, "u", "v", "", "/", 5)], [("u", "l", "/"), ("v", "l", "/")]),
               ("percorsi", [(R, "u", "l", p, True) for p in ("", "a", "a/b", "/a/", "//", "/a//b", "/*", "/a/*/b")] + [(B, "/*"), (B, "/a/"), (B, ""), (S, "/a"), (S, "/*"), (L, "u", "v", "l", "/*", 5), (L, "u", "v", "l", "a", 5)], [("u", "l", p) for p in ("", "a", "/a/", "//", "/*", "/x", "/a/*", "/")]),
               ("domande", [(R, "*", "*", "/", True)], [("@g", "l", "/"), ("*", "l", "/"), ("", "l", "/"), ("u", "*", "/"), ("u", "", "/"), ("u", "l", "/")]),
               ("cicli", [(A, "@a", "@b"), (A, "@b", "@c"), (A, "@c", "@a"), (A, "@a", "@c"), (A, "u", "@a"), (R, "@c", "l", "/", True)], [("u", "l", "/")]),
               ("togliere", [(T, "u", "@g"), (A, "u", "@g"), (A, "u", "@g"), (T, "u", "@g"), (T, "u", "@g"), (R, "@g", "l", "/", True), (X, "u", "l", "/"), (X, "@g", "l", "/a"), (X, "@g", "*", "/"), (X, "@g", "l", "/"), (X, "@g", "l", "/")], [("u", "l", "/")]),
               ("togliere passando per altri", [(A, "u", "@a"), (A, "@a", "@b"), (T, "u", "@b"), (R, "@b", "l", "/", True), (T, "@a", "@b")], [("u", "l", "/")])],
    "percorsi": [("il piu' lungo", [(R, "u", "l", "/", True), (R, "u", "l", "/a", False), (R, "u", "l", "/a/b", True)], [("u", "l", p) for p in ("/", "/a", "/a/b", "/a/c", "/a/b/c", "/ab", "/b/a")]),
                 ("il lungo batte l'utente", [(R, "u", "l", "/a", True), (R, "*", "l", "/a/b", False)], [("u", "l", "/a"), ("u", "l", "/a/b")]),
                 ("stella un pezzo solo", [(R, "u", "l", "/a/*/c", True)], [("u", "l", p) for p in ("/a", "/a/b", "/a/b/c", "/a/c", "/a/b/b/c", "/a/b/c/d")]),
                 ("scritto batte stella", [(R, "u", "l", "/a/*", False), (R, "u", "l", "/a/b", True), (R, "u", "l", "/*/b", False)], [("u", "l", "/a/b"), ("u", "l", "/a/c"), ("u", "l", "/z/b")]),
                 ("da sinistra", [(R, "u", "l", "/*/b/c", True), (R, "u", "l", "/a/*/*", False)], [("u", "l", "/a/b/c")]),
                 ("lunghezza prima delle stelle", [(R, "u", "l", "/a/b", True), (R, "u", "l", "/*/*/*", False)], [("u", "l", "/a/b/c"), ("u", "l", "/a/b")]),
                 ("sostituzione", [(R, "u", "l", "/a", True), (R, "u", "l", "/a", False)], [("u", "l", "/a")])],
    "chi": [("utente, gruppo, tutti", [(A, "u", "@g"), (R, "*", "l", "/", False), (R, "@g", "l", "/", True), (R, "u", "l", "/", False), (R, "u", "s", "/", True), (R, "@g", "s", "/", False)], [("u", "l", "/"), ("u", "s", "/"), ("v", "l", "/")]),
            ("il gruppo vicino", [(A, "u", "@z"), (A, "@z", "@a"), (R, "@a", "l", "/", False), (R, "@z", "l", "/", True)], [("u", "l", "/")]),
            ("la strada piu' corta", [(A, "u", "@m"), (A, "@m", "@n"), (A, "@n", "@far"), (A, "u", "@far"), (R, "@far", "l", "/", True), (R, "@m", "l", "/", False), (R, "@n", "l", "/", False)], [("u", "l", "/")]),
            ("divieto a parita'", [(A, "u", "@a"), (A, "u", "@b"), (A, "u", "@c"), (R, "@a", "l", "/", True), (R, "@b", "l", "/", False), (R, "@c", "l", "/", False)], [("u", "l", "/")]),
            ("azione scritta", [(R, "u", "*", "/", False), (R, "u", "l", "/", True)], [("u", "l", "/"), ("u", "s", "/")]),
            ("il gruppo vicino batte l'azione", [(A, "u", "@a"), (A, "@a", "@b"), (R, "@a", "*", "/", False), (R, "@b", "l", "/", True)], [("u", "l", "/")]),
            ("azione prima del divieto", [(A, "u", "@a"), (A, "u", "@b"), (R, "@a", "l", "/", True), (R, "@b", "*", "/", False)], [("u", "l", "/")]),
            ("tolto ma nominato", [(A, "u", "@g"), (T, "u", "@g"), (R, "w", "s", "/", False), (X, "w", "s", "/"), (R, "*", "l", "/", True)], [("v", "l", "/")]),
            ("mai visto", [(R, "*", "l", "/", True)], [("chiunque", "l", "/a")])],
    "blocchi": [("ferma dall'alto", [(R, "u", "l", "/", True), (R, "u", "l", "/a", True), (B, "/a/b")], [("u", "l", p) for p in ("/a", "/a/b", "/a/b/c", "/a/bb")]),
                ("vale la regola sul blocco", [(R, "u", "l", "/a", True), (B, "/a")], [("u", "l", "/a"), ("u", "l", "/a/b")]),
                ("anche con stelle", [(R, "u", "l", "/*/*", True), (R, "u", "l", "/*", True), (B, "/a/b")], [("u", "l", "/a/b"), ("u", "l", "/a/c"), ("u", "l", "/a/b/c")]),
                ("il piu' profondo", [(R, "u", "l", "/a/b", True), (B, "/a"), (B, "/a/b/c")], [("u", "l", "/a/b"), ("u", "l", "/a/b/c"), ("u", "l", "/a/b/c/d")]),
                ("sbloccare", [(R, "u", "l", "/", True), (B, "/a"), (B, "/a"), (S, "/a"), (S, "/a")], [("u", "l", "/a")]), ("radice", [(R, "u", "l", "/", True), (B, "/")], [("u", "l", "/a")]),
                ("ferma anche i divieti", [(R, "u", "l", "/", False), (R, "*", "l", "/a", True), (B, "/a")], [("u", "l", "/a")])],
    "deleghe": [("semplice", [(R, "d", "l", "/a", True), (L, "d", "u", "l", "/", 5)], [("u", "l", "/a", 5), ("u", "l", "/a", 6), ("u", "l", "/b", 0), ("u", "s", "/a", 0)]),
                ("percorso", [(R, "d", "*", "/", True), (L, "d", "u", "*", "/a", 5)], [("u", "l", p) for p in ("/", "/a", "/a/b", "/ab")]), ("non scavalca", [(R, "d", "l", "/", True), (L, "d", "u", "l", "/", 5), (R, "*", "l", "/a", False)], [("u", "l", "/a"), ("u", "l", "/")]),
                ("non passa di mano", [(R, "c", "l", "/", True), (L, "c", "d", "l", "/", 5), (L, "d", "u", "l", "/", 5)], [("d", "l", "/"), ("u", "l", "/")]), ("sostituita", [(R, "d", "l", "/", True), (L, "d", "u", "l", "/", 9), (L, "d", "u", "l", "/", 1)], [("u", "l", "/", 5)]),
                ("il primo che vale", [(R, "c", "l", "/", False), (R, "d", "l", "/", True), (R, "e", "l", "/", True), (L, "e", "u", "l", "/", 5), (L, "d", "u", "l", "/", 5), (L, "c", "u", "l", "/", 5)], [("u", "l", "/")]),
                ("revoca a monte", [(R, "d", "l", "/", True), (L, "d", "u", "l", "/", 5), (X, "d", "l", "/")], [("u", "l", "/")]), ("blocco", [(R, "d", "l", "/", True), (L, "d", "u", "l", "/", 5), (B, "/a")], [("u", "l", "/a"), ("u", "l", "/b")]),
                ("utente che si chiama delega", [(R, "delega", "l", "/", False), (R, "delega", "s", "/", True), (L, "delega", "u", "s", "/", 5)], [("delega", "l", "/"), ("delega", "s", "/"), ("u", "s", "/")])],
}
for cat, prove in P.items():
    for args in prove:
        prova(cat, *args)
r = seme(20261227)
U, G = ["ada", "bea", "carlo"], ["@a", "@b", "@c", "@d"]


def percorso(stelle):
    return "/" + "/".join(r.choice(["x", "x", "y", "*"] if stelle else ["x", "x", "y"]) for _ in range(r.choice([0, 1, 1, 2, 2, 3])))


for i in range(700):
    mosse = []
    for _ in range(r.randint(4, 28)):
        t = r.random()
        if t < .25:
            mosse.append((A, r.choice(U + G), r.choice(G)))
        elif t < .3:
            mosse.append((T, r.choice(U + G), r.choice(G)))
        elif t < .78:
            mosse.append((R, r.choice(U + G + G + ["*"]), r.choice("lls*"), percorso(True), r.random() < .6))
        elif t < .82 and any(m[0] == R for m in mosse):
            mosse.append((X, *r.choice([m for m in mosse if m[0] == R])[1:4]))
        elif t < .88:
            mosse.append((B, percorso(False)))
        elif t < .9:
            mosse.append((S, percorso(False)))
        else:
            mosse.append((L, r.choice(U), r.choice(U), r.choice("ls*"), percorso(False), r.randint(0, 9)))
    prova("casuali", f"sequenza {i}", mosse, [(r.choice([*U, *U, "zoe"]), r.choice("ls"), percorso(False), r.choice([0, 5])) for _ in range(8)])


def carico():
    from permessi import Permessi
    p = Permessi()
    p.aggiungi("u", "@g")
    for i in range(20_000):
        p.regola("@g", "l", f"/a/{i % 200}/{i}", i % 3 > 0)
    return sum(p.puo("u", "l", f"/a/{i % 200}/{i}/z") for i in range(5_000))


caso("prestazioni", "20000 regole, 5000 domande", ("valore", sum(i % 3 > 0 for i in range(5_000))), carico, secondi=20)
fine()
