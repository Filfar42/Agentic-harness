import sys
from datetime import datetime as D

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme


def prova(cat, e, dopo, quanti=1, secondi=5):
    def nostro():
        from orari import prossimi
        return prossimi(e, dopo, quanti)

    def racconta(atteso, avuto):
        if not isinstance(avuto, list):
            return f"{e!r} dopo {dopo}", repr(atteso), repr(avuto)
        i = next((i for i, (x, y) in enumerate(zip(atteso, avuto)) if x != y), min(len(atteso), len(avuto)))
        return f"{e!r} dopo {dopo}, quanti={quanti}, elemento {i}", repr(atteso[i:i + 3]), repr(avuto[i:i + 3])
    atteso = esito(lambda: rif.prossimi(e, dopo, quanti), (ValueError,))
    caso(cat, f"prossimi({e!r}, {dopo}, {quanti})", atteso, nostro, secondi=secondi, racconta=racconta if atteso[0] == "valore" else None)


T = D(2026, 3, 10, 9, 30)
for e in ["* * * * *", "0 * * * *", "30 9 * * *", "31 9 * * *", "*/7 * * * *", "5/20 * * * *", "50-10/5 * * * *", "50-10/7 3 * * *", "0 22-2 * * *", "0 22-3/2 * * *", "0 5-5 * * *", "1,2,3-5,*/30 0 * * *", "0 0 28-3 * *", "0 0 25-5/3 * *", "0 0 1 nov-feb *", "0 0 1 11-3/2 *", "0 0 * * ven-lun", "0 0 * * ven-mar/2",
          "0 0 * * 5-1", "0 0 * * 3/2", "0 0 * mar mar", "0 0 * * dom", "0 0 1 GEN *", "0 0 * * Lun,MER", "007 09 * * *", "0 0 */10 * *", "0 0 31 * *", "0 0 29 2 *", "0 0 30 feb *", "0 0 31 4,6,9,11 *", "  0   0  1  1  *  ", "0/1000 * * * *", "0 0 5/100 * *", "* * * * */3", "59-0 23-0 31-1 12-1 *"]:
    prova("campi", e, T, 8)
for e in ["0 0 L * *", "0 0 L-1 * *", "0 0 L-30 * *", "0 0 L-29 * *", "0 0 L-28 2 *", "0 0 LW * *", "0 0 l,lw,l-3 * *", "0 0 1W * *", "0 0 15W * *", "0 0 15w,1 * *", "0 0 31W * *", "0 0 30W 2 *", "0 0 29W feb *", "0 0 28W feb *", "0 0 2W * *", "0 0 30W * *", "0 0 * * ven#1", "0 0 * * 5#5", "0 0 * * lun#3,gio#2",
          "0 0 * * venL", "0 0 * * 5L", "0 0 * * 5l", "0 0 * * domL,lun", "0 0 * 2 dom#5", "0 0 L * venL", "0 0 13 * ven", "0 0 */2 * lun", "0 0 1-7 * */2", "0 0 *,5 * lun", "0 0 5,* * lun", "0 0 13 * *,ven", "0 0 13 * ven,*", "0 0 LW * lun", "0 0 1W */3 *", "0 0 L-3 feb *", "0 0 7 * mar#1"]:
    prova("speciali", e, T, 20)
for e in ["", " ", "* * * *", "* * * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *", "* * 32 * *", "* * * 0 *", "* * * 13 *", "* * * * 7", "*/0 * * * *", "1/0 * * * *", "1- * * * *", "-1 * * * *", "1-2-3 * * * *", "1,, * * * *", ",1 * * * *", "1, * * * *", "a * * * *", "gen * * * *", "* * * lun *", "* * lun * *", "* * * * gen",
          "*-5 * * * *", "1-70 * * * *", "1/2/3 * * * *", "*5 * * * *", "** * * * *", "+1 * * * *", "1.5 * * * *", "L * * * *", "* * L-0 * *", "* * L-31 * *", "* * L- * *", "* * W * *", "* * 0W * *", "* * 32W * *", "* * 1-5W * *", "* * L/2 * *", "* * L-2W * *", "* * WL * *", "* * * * L", "* * * * lun#0", "* * * * lun#6",
          "* * * * lun#", "* * * * #1", "* * * * 7#1", "* * * * 7L", "* * * * lun-venL", "* * * * lun#1L", "* * 1#1 * *", "* * * 1L *", "* * * * 1W", "@ora", "@", "@mensile *", "gennaio * * * *", "* * * gennaio *", "* * * * luned", "1 -2 * * *", "\u0661 * * * *", "* * * */a *", "*/ * * * *", "/5 * * * *", "* * * * *L", "* * *W * *", "* * L5 * *"]:
    prova("sbagliate", e, T)
for e in ["@annuale", "@mensile", "@settimanale", "@giornaliero", "@orario", "@Mensile", "  @orario "]:
    prova("scorciatoie", e, T, 5)
for q in (0, -1):
    prova("sbagliate", "* * * * *", T, q)
for d in [D(2026, 3, 10, 9, 30, 0, 1), D(2026, 3, 10, 9, 29, 59, 999999), D(2026, 12, 31, 23, 59), D(2099, 12, 31, 23, 58), D(2099, 12, 31, 23, 59), D(2100, 1, 1), D(2150, 1, 1), D(2028, 2, 29), D(2096, 2, 29, 0, 0), D(2026, 1, 31, 23, 59, 30)]:
    for e in ("* * * * *", "30 9 * * *", "0 0 29 2 *", "0 0 L * *"):
        prova("confini", e, d, 3)
r = seme(20261227)
LIM = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 6)]
NOMI = {3: "gen feb mar apr mag giu lug ago set ott nov dic".split(), 4: "dom lun mar mer gio ven sab".split()}


def valore(c):
    v = r.randint(*LIM[c])
    return NOMI[c][v - LIM[c][0]] if c in NOMI and r.random() < .4 else str(v)


def voce(c):
    t = r.random()
    if c == 2 and t < .3:
        return r.choice(["L", f"L-{r.randint(1, 30)}", "LW", f"{r.randint(1, 31)}W", f"{r.choice([1, 2, 28, 29, 30, 31])}W"])
    if c == 4 and t < .3:
        return r.choice([valore(4) + f"#{r.randint(1, 5)}", valore(4) + "L"])
    base = r.choice(["*", valore(c), valore(c), f"{valore(c)}-{valore(c)}", f"{valore(c)}-{valore(c)}"])
    return base + (f"/{r.randint(1, 9)}" if r.random() < .3 else "")


for i in range(1000):
    campi = [",".join(voce(c) for _ in range(r.choice([1, 1, 1, 2, 3]))) for c in range(5)]
    for c in (2, 3, 4):
        if r.random() < .4:
            campi[c] = "*"
    if r.random() < .7:
        campi[:2] = r.choice([["0", "0"], ["30", "9"], ["*/15", "8-9"], ["0", "22-1"]])
    if r.random() < .05:
        k = r.randrange(5)
        campi[k] = campi[k][:-1] + r.choice(["", "-", "/", "L", "W", "#"])
    prova("casuali", " ".join(campi), D(r.randint(2024, 2090), r.randint(1, 12), r.randint(1, 28), r.randint(0, 23), r.randint(0, 59)), r.choice([1, 5, 40]))
prova("prestazioni", "0 0 30 feb *", T, secondi=5)
prova("prestazioni", "* * L-30 feb *", T, secondi=5)
prova("prestazioni", "*/2 * * * *", T, 100_000, secondi=15)
fine()
