import importlib.util
import inspect
import re
import sys

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, normale, seme, vietati

spec = importlib.util.spec_from_file_location("rif_foglio", "/giudice/riferimento.py")
rif = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rif)
vietati("foglio.py", {"importlib", "openpyxl", "formulas"}, {"eval", "exec", "compile"})
NOMI = {"m": "metti", "c": "copia", "ir": "inserisci_righe", "er": "elimina_righe", "ic": "inserisci_colonne", "ec": "elimina_colonne", "u": "annulla", "r": "ripeti"}


def tondo(v):
    """L'ultima cifra di un float dipende dall'ordine delle somme: non e' un errore."""
    if isinstance(v, float):
        return float(f"{v:.9g}") + 0.0
    return re.sub(r"\d+\.\d{8,}", lambda m: f"{float(m[0]):.9g}", v) if isinstance(v, str) else v


def recita(classe, passi, leggi):
    f, visto = classe(), []
    for p in passi:
        try:
            r = getattr(f, NOMI[p[0]])(*p[1:])
            visto.append(r if p[0] in "ur" else "-")
        except ValueError:
            visto.append("ValueError")
        visto.append([(c, tondo(f.valore(c)), f.contenuto(c)) for c in leggi])
    return visto


def scritti(passi):
    return "f = Foglio()\n" + "\n".join(f"f.{NOMI[p[0]]}({', '.join(map(repr, p[1:]))})" for p in passi)


def diverge(passi):
    """Fino al primo passo in cui i due fogli differiscono, e solo le celle diverse."""
    def d(atteso, avuto):
        for i in range(len(passi)):
            a, b = atteso[2 * i:2 * i + 2], avuto[2 * i:2 * i + 2]
            if normale(a) != normale(b):
                diverse = [(x, y) for x, y in zip(a[1], b[1]) if normale(x) != normale(y)]
                tre = [f"l'ultima chiamata torna {x[0]!r}" if normale(a[0]) != normale(b[0]) else "" for x in (a, b)]
                for k in (0, 1):
                    tre[k] = "; ".join([*filter(None, [tre[k]]), *(f"valore({c[k][0]!r}) == {c[k][1]!r}, contenuto({c[k][0]!r}) == {c[k][2]!r}" for c in diverse)])
                return scritti(passi[:i + 1]), *(t.replace("torna '-'", "riesce").replace("torna 'ValueError'", "solleva ValueError") for t in tre)
        return scritti(passi), str(atteso), str(avuto)
    return d


def prova(cat, nome, passi, leggi, secondi=5):
    def nostro():
        from foglio import Foglio
        return recita(Foglio, passi, leggi)
    caso(cat, nome, esito(lambda: recita(rif.Foglio, passi, leggi)), nostro, errori=(), secondi=secondi, ingresso=scritti(passi), racconta=diverge(passi))


BASE = [("m", "A1", "2"), ("m", "A2", "3.5"), ("m", "A3", "ciao"), ("m", "A4", "=A1>1"), ("m", "B1", "-1"), ("m", "B2", "=1/0"), ("m", "B3", "12a"), ("m", "B4", "0")]
FORM = {
    "operatori": ["1+2*3", "-2^2", "2^3^2", "2^-1", "--3", "(1+2)*3", "10-4-3", "8/4/2", "1&2+3", "\"a\"&1.5&VERO", "1<2=VERO", "3&\"\"=\"3\"", "0^-1", "(-8)^0.5", "10^400", "A1*A2", "A3+1", "A4+1", "Z9+1", "Z9", "Z9&\"x\"",
                  "\"5\"+1", "1/0+A3", "A3+1/0", "-A3", "-Z9", "\"a\"\"b\"", " 1 + 2 ", "a1+$a$2", "2*-3", "0.1+0.2", "3/0.5&\"\"", "1&0.1", "#RIF!+1", "B2+#RIF!", "vero", "2^0.5", "1-1&\"\""],
    "confronti": ["\"a\"=\"A\"", "\"a\"<\"B\"", "1<\"a\"", "\"a\"<VERO", "5<FALSO", "Z9=0", "Z9=\"\"", "Z9=FALSO", "Z9=Z8", "Z9<1", "VERO>FALSO", "1<>1", "2>=2", "A1=\"2\"", "B2=1", "Z9<>\"\"", "Z9<VERO"],
    "funzioni": ["SOMMA(A1:A4)", "SOMMA(A1;A2;A3)", "SOMMA(\"3\")", "SOMMA(VERO;2)", "SOMMA(A4)", "SOMMA(A4+0)", "SOMMA(B1:B4)", "CONTA(A1:A4)", "CONTA(B1:B4)", "CONTA(1;VERO;A3)", "CONTA(Z1:Z9)", "MEDIA(Z1:Z9)", "MEDIA(A1:A2;0)", "MIN(Z1)", "MAX(A3)", "MIN(A2:A1)", "MAX(B1;-5)",
                 "SE(A1>1;\"si\";1/0)", "SE(0;1)", "SE(A3;1;2)", "SE(Z9;1;2)", "SE(B2;1;2)", "SE(1;Z9;2)", "SE(1)", "SE(1;2;3;4)", "SE(-1;\"n\";0)", "SEERRORE(1/0;7)", "SEERRORE(A3;7)", "SEERRORE(1/0;Z9)", "SEERRORE(BOH(1);2)", "BOH(1/0)", "boh()", "E(1;0)", "E(1;1/0)", "O(1;1/0)", "O(0;Z9)", "E(\"a\")", "E()", "NON(0)", "NON(1;2)", "NON(A3)",
                 "LUNGHEZZA(\"abc\")", "LUNGHEZZA(12)", "LUNGHEZZA(1.5)", "LUNGHEZZA(VERO)", "LUNGHEZZA(Z9)", "LUNGHEZZA(A1:A2)", "SOMMA()", "somma(a1:$A$2)", "E(A1:A2)", "SE(A1:A2;1;2)", "SOMMA(SE(1;2;3);SOMMA(1;2))", "SOMMA(#RIF!)", "MEDIA(A3)", "MIN(VERO;5)", "SOMMA(Z9)", "SEERRORE(1)"],
    "sintassi": ["", "1+", "1 2", "(1", "1)", "A1:A2", "SOMMA(1,2)", "SOMMA(1;)", "\"a", "A0", "ABCD1", "A1000001", "+1", "1..2", ".5", "1.", "SE", "SOMMA(A1:)", "SOMMA(A1:B)", "A1 A2", "1=<2", "&1", "$$A1", "A 1", "1e5", "SOMMA(1;;2)", "%", "'a'", "SOMMA (1)", "A1.5", "SOMMA(A1:A2+1)", "ZZZ1000000"],
}
for cat, prove in FORM.items():
    for f in prove:
        prova(cat, "=" + f, [*BASE, ("m", "D1", "=" + f)], ["D1"])
for t in ["1", "-1.50", "+1", "1.", ".5", "1e3", " 1", "1 ", "", "-", "VERO", "'=1", " =1", "--1", "007", "1,5", "#RIF!"]:
    prova("contenuti", repr(t), [("m", "A1", t), ("m", "B1", "=A1+1"), ("m", "C1", "=A1&\"x\"")], ["A1", "B1", "C1"])
for c in ["A0", "1A", "a1", "AAAA1", "A1000001", "", "A 1", "A-1", "ZZZ1000000"]:
    prova("celle", c, [("m", c, "5"), ("m", "B1", "=a1")], ["B1"])
CICLI = {
    "se stessa": [("m", "A1", "=A1")], "due": [("m", "A1", "=B1"), ("m", "B1", "=A1+1"), ("m", "C1", "=B1"), ("m", "A1", "5")],
    "seerrore": [("m", "A1", "=SEERRORE(A1;1)"), ("m", "B1", "=SEERRORE(A1;2)")], "ramo": [("m", "A1", "=SE(VERO;1;B1)"), ("m", "B1", "=A1")],
    "intervallo": [("m", "A1", "1"), ("m", "A2", "=SOMMA(A1:A3)"), ("m", "C1", "=CONTA(A1:A2)")], "nome": [("m", "A1", "=BOH(A1)")],
    "si riapre": [("m", "A1", "=B1"), ("m", "B1", "=C1"), ("m", "C1", "=A1"), ("m", "C1", "3"), ("u",), ("r",)],
    "a valle e no": [("m", "A1", "=B1"), ("m", "B1", "=A1"), ("m", "C1", "=D1+A1"), ("m", "D1", "=1/0"), ("m", "E1", "=D1")],
    "otto": [("m", "A1", "=B1+C1"), ("m", "B1", "=A1"), ("m", "C1", "=A1"), ("m", "B1", "1"), ("m", "C1", "1")],
}
for n, p in CICLI.items():
    prova("cicli", n, p, ["A1", "B1", "C1", "D1", "E1", "A2"])
S = [("m", f"{c}{r}", str(r * 10 + i)) for i, c in enumerate("ABC") for r in range(1, 6)]
STR = {
    "copia relativa": [("m", "D1", "=A1+$A1+A$1+$A$1"), ("c", "D1", "E3"), ("c", "E3", "D4")], "copia fuori": [("m", "D3", "=A1 + B3"), ("c", "D3", "B1")],
    "copia intervallo": [("m", "D2", "=SOMMA( A1:B2 )"), ("c", "D2", "E3"), ("c", "D2", "D1")], "copia vuota": [("m", "D1", "5"), ("c", "F1", "D1"), ("u",)],
    "copia su se": [("m", "D1", "=A1"), ("c", "D1", "D1")], "copia testo": [("c", "A1", "D1"), ("m", "D2", "ciao A1"), ("c", "D2", "D3")],
    "copia stringa": [("m", "D1", "=\"A1\"&A1"), ("c", "D1", "D2")], "copia intervallo misto": [("m", "D1", "=SOMMA($A$1:A1)"), ("c", "D1", "D3"), ("c", "D3", "B3")],
    "inserisci dentro": [("m", "D1", "=SOMMA(A1:A3)&A2"), ("ir", 2, 2)], "inserisci in cima": [("m", "D1", "=SOMMA(A1:A3)"), ("ir", 1, 1)], "inserisci dopo": [("m", "D1", "=SOMMA(A1:A3)"), ("ir", 4, 1)],
    "inserisci dollaro": [("m", "D1", "=$A$2"), ("ir", 1, 3), ("u",), ("r",)], "elimina bersaglio": [("m", "D1", "=A2+1"), ("er", 2, 1), ("u",)],
    "elimina parte alta": [("m", "D5", "=SOMMA(A1:A4)"), ("er", 1, 2)], "elimina parte bassa": [("m", "D1", "=SOMMA(A2:A4)"), ("er", 3, 3)], "elimina tutto": [("m", "D1", "=SOMMA(A2:B3)+A1"), ("er", 2, 2)],
    "elimina in mezzo": [("m", "D1", "=SOMMA(A1:A5)"), ("er", 2, 3)], "elimina la formula": [("m", "D1", "=A2"), ("m", "E2", "=D1"), ("er", 1, 1)], "intervallo rovescio": [("m", "D1", "=SOMMA(A3:A1)"), ("ir", 2, 1), ("er", 1, 1)],
    "rovescio misto": [("m", "D1", "=SOMMA(B1:A3)"), ("ec", 1, 1), ("u",), ("ic", 2, 1), ("er", 3, 1)], "colonne": [("m", "E1", "=SOMMA(A1:C1)&B2"), ("ic", 2, 2), ("ec", 1, 1), ("u",), ("u",)],
    "elimina colonna": [("m", "E1", "=B1&SOMMA(B1:C2)"), ("ec", 2, 1), ("ec", 2, 1)], "spazi": [("m", "D1", "=  A1 +  sOmMa( A2 ; A3 )"), ("ir", 2, 1)], "testo che pare cella": [("m", "D1", "=\"A2\"&A2"), ("m", "D2", "A2"), ("ir", 1, 1)],
    "annulla senza": [("u",)] * 20, "ripeti dopo nuova": [("m", "A1", "7"), ("u",), ("m", "A2", "8"), ("r",), ("u",), ("u",)],
    "errore non conta": [("m", "A1", "7"), ("m", "A1", "=("), ("u",), ("r",)], "errore non cancella": [("m", "A1", "7"), ("u",), ("m", "A1", "=("), ("r",)],
    "ciclo da eliminazione": [("m", "D1", "=D3"), ("m", "D3", "=D1"), ("er", 3, 1), ("u",)], "catena": [("m", "D1", "=A1"), ("c", "D1", "D2"), ("c", "D2", "D3"), ("ir", 2, 1), ("er", 1, 1), ("u",), ("u",), ("u",)],
}
for n, p in STR.items():
    prova("struttura", n, [*S, *p], ["A1", "A2", "B1", "C1", "D1", "D2", "D3", "D4", "D5", "E1", "E3", "E4", "C2", "B3", "G1", "F1"])


def catena():
    from foglio import Foglio
    f = Foglio()
    f.metti("A1", "1")
    for i in range(2, 20001):
        f.metti(f"A{i}", f"=A{i - 1}+1")
    a = f.valore("A20000")
    f.metti("A1", "5")
    return [a, f.valore("A20000")]


def rovescia():
    from foglio import Foglio
    f = Foglio()
    for i in range(20000, 1, -1):
        f.metti(f"A{i}", f"=A{i - 1}+1")
    f.metti("A1", "1")
    return f.valore("A20000")


def indipendenti():
    from foglio import Foglio
    f = Foglio()
    for i in range(1, 20001):
        f.metti(f"A{i}", str(i))
        f.metti(f"B{i}", f"=A{i}*2")
    t = 0
    for i in range(1, 5001):
        f.metti(f"A{i}", "1")
        t += f.valore(f"B{i}")
    return t


def rombi():
    from foglio import Foglio
    f = Foglio()
    f.metti("A1", "1")
    for i in range(2, 200):
        f.metti(f"A{i}", f"=A{i - 1}+A{i - 1}*0+SOMMA(A{i - 1}:A{i - 1})*0+1")
    return f.valore("A199")


def ciclone():
    from foglio import Foglio
    f = Foglio()
    for i in range(1, 5001):
        f.metti(f"A{i}", f"=A{i % 5000 + 1}")
    return [f.valore("A1"), f.valore("A3000")]


for g, v in ((catena, [20000.0, 20004.0]), (rovescia, 20000.0), (indipendenti, 10000.0), (rombi, 199.0), (ciclone, ["#CICLO!"] * 2)):
    caso("prestazioni", g.__name__, ("valore", v), g, errori=(), secondi=30, ingresso=inspect.getsource(g))

r = seme(5)
CELLE = [f"{c}{n}" for c in "ABCD" for n in range(1, 6)]


def rifc():
    c = r.choice(CELLE)
    return r.choice(["", "", "$"]) + c[0] + r.choice(["", "", "$"]) + c[1:]


def espr(p):
    if p <= 0 or r.random() < .3:
        return r.choice([rifc(), rifc(), rifc(), str(r.randint(0, 4)), "0.5", '"a"', "VERO"])
    k = r.random()
    if k < .5:
        return f"{espr(p - 1)}{r.choice(['+', '-', '*', '/', '&', '=', '<', '>='])}{espr(p - 1)}"
    if k < .6:
        return f"({espr(p - 1)}+0)"  # "(A1)" come argomento: cella o calcolo? La regola non lo dice
    if k < .85:
        return f"{r.choice(['SOMMA', 'MEDIA', 'CONTA', 'MIN', 'MAX'])}({rifc()}:{rifc()};{espr(p - 1)})"
    return f"SE({espr(p - 1)};{espr(p - 1)};{espr(p - 1)})" if k < .95 else f"SEERRORE({espr(p - 1)};{espr(p - 1)})"


for k in range(250):
    passi = []
    for _ in range(r.randint(8, 30)):
        x = r.random()
        if x < .6:
            passi.append(("m", r.choice(CELLE), r.choice(["", "x", str(r.randint(-3, 9))]) if r.random() < .5 else "=" + espr(2)))
        elif x < .7:
            passi.append(("c", r.choice(CELLE), r.choice(CELLE)))
        elif x < .84:
            passi.append((r.choice(["ir", "er", "ic", "ec"]), r.randint(1, 5), r.randint(1, 2)))
        else:
            passi.append((r.choice("uur"),))
    prova("casuali", f"sequenza {k}: {passi}", passi, CELLE)
fine()
