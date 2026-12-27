import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, "/giudice")
import riferimento as rif
import semi
from comune import CONSEGNA, ESITI, caso, esito, fine, seme

D, H, M = date, datetime, timedelta


def prova(cat, nome, *a, **k):
    def nostro():
        import ricorrenze
        return getattr(ricorrenze, nome)(*a, **k)
    dette = ", ".join([*map(repr, a), *(f"{x}={y!r}" for x, y in k.items())])
    return caso(cat, f"{nome}{a} {k or ''}", esito(lambda: getattr(rif, nome)(*a, **k), (ValueError,)), nostro, ingresso=f"{nome}({dette})")


def R(inizio, ogni, **k):
    return {"inizio": inizio, "ogni": ogni, **k}


t = H(2026, 5, 4)
MIRATE = {
    "mesi_dalla_precedente": [("espandi", R(D(2026, 1, 31), "mese"), D(2026, 1, 1), D(2026, 8, 31)), ("espandi", R(D(2024, 2, 29), "anno"), D(2024, 1, 1), D(2033, 1, 1))],
    "sottrai_resto": [("sottrai", [(1, 10)], [(3, 4)]), ("sottrai", [(1, 10), (12, 20)], [(3, 4), (6, 7), (13, 25)])],
    "pasqua_secolo": [("pasqua", a) for a in (1583, 1700, 1954, 1981, 2038, 2076, 2200, 2300, 2600, 2900, 4200)],
    "san_francesco": [("festivo", D(a, 10, 4)) for a in (2024, 2025, 2027, 2028)] + [("lavorativo", D(2025, 10, 4), True), ("festivo", D(2026, 10, 4))],
    "patrono_nel_sabato": [("lavorativo", D(2026, 6, 24), False, (6, 24)), ("aggiungi_lavorativi", D(2026, 6, 23), 1), ("conta_lavorativi", D(2026, 6, 22), D(2026, 6, 26))],
    "zero_lavorativi": [("aggiungi_lavorativi", D(2026, 5, 2), 0), ("aggiungi_lavorativi", D(2026, 5, 5), 0), ("aggiungi_lavorativi", D(2026, 12, 25), 0)],
    "conta_rovescio": [("conta_lavorativi", D(2026, 5, 9), D(2026, 5, 4))],
    "anno_iso": [("settimana", d) for d in (D(2027, 1, 1), D(2024, 12, 30), D(2026, 12, 31), D(2021, 1, 3))],
    "ennesimo_dalla_fine": [("ennesimo", 2026, 2, 0, -5), ("ennesimo", 2026, 2, 0, -4), ("ennesimo", 2026, 3, 1, -5), ("ennesimo", 2026, 2, 0, 5), ("ennesimo", 2026, 2, 0, 0), ("ennesimo", 2026, 5, 4, -1)],
    "settimane_alterne": [("espandi", R(D(2026, 5, 6), "settimana", passo=2, giorni=[0, 2, 4]), D(2026, 5, 1), D(2026, 6, 30)), ("espandi", R(D(2026, 5, 10), "settimana", passo=3, giorni=[0]), D(2026, 5, 1), D(2026, 8, 30))],
    "salta_non_conta": [("espandi", R(D(2026, 5, 4), "giorno", volte=5, salta=[D(2026, 5, 5)]), D(2026, 5, 1), D(2026, 6, 1))],
    "margine": [("espandi", R(D(2026, 12, 27), "mese", se_festivo="prima"), D(2026, 12, 1), D(2026, 12, 24)), ("espandi", R(D(2027, 3, 29), "anno", se_festivo="prima"), D(2027, 3, 1), D(2027, 3, 26))],
    "si_toccano": [("unisci", [(1, 2), (2, 3)]), ("unisci", [(5, 5), (4, 3), (1, 2)])],
    "contenuto": [("unisci", [(1, 9), (2, 3), (4, 5)])],
    "minimo_uguale": [("liberi", t, t + M(hours=8), [(t + M(hours=1), t + M(hours=2))], M(hours=1)), ("liberi", t, t + M(hours=1), [])],
    "durata_negativa": [("leggi_durata", x) for x in ("-1:30", "-90m", "-1h30m", "-0:30", " 1.5H ", "1h30m", "-1.5h")],
    "minuti_59": [("leggi_durata", x) for x in ("1:75", "1:5", "1:60", "1:05", "", "-", "h", "1:30m", "30", "m", "1h30", "1.5m", "+1h", "1 h")],
    "mezzo_minuto": [("scrivi_durata", M(seconds=s)) for s in (30, 90, 150, -30, -150, 29, 93600 + 300)],
    "meno_zero": [("scrivi_durata", M(seconds=-10)), ("scrivi_durata", M(0)), ("scrivi_durata", M(hours=-26))],
    "prima_sabato": [("espandi", R(D(2026, 5, 9), "mese", se_festivo=m), D(2026, 5, 1), D(2026, 12, 31)) for m in ("dopo", "prima", "togli")],
}
for nome, prove in MIRATE.items():
    n = len(ESITI)
    for p in prove:
        prova("difetto", *p)
    if nome == "conta_rovescio":
        prova("difetto", "conta_lavorativi", D(2026, 5, 9), D(2026, 5, 4), sabato=True)
        prova("difetto", "conta_lavorativi", D(2026, 6, 30), D(2026, 6, 1), patrono=(6, 24))
    # Un difetto e' un caso solo: corretto se passano tutte le sue prove.
    gruppo = ESITI[n:]
    del ESITI[n:]
    rossi = [e for e in gruppo if not e["ok"]]
    ESITI.append({"categoria": "difetti", "nome": nome, "ok": not rossi, "s": 0,
                  "dettaglio": "; ".join(f"{e['nome']}: {e['dettaglio']}" for e in rossi)[:600]})
    if rossi:
        ESITI[-1].update({x: rossi[0].get(x, "") for x in ("ingresso", "atteso", "avuto")})

r = seme(3)


def g():
    return D(2024, 1, 1) + M(days=r.randint(0, 1500))


for _ in range(300):
    da = g()
    k = {"passo": r.randint(1, 3)}
    if r.random() < .3:
        k["volte"] = r.randint(1, 12)
    if r.random() < .3:
        k["fino"] = da + M(days=r.randint(0, 200))
    k["se_festivo"] = r.choice(["tieni", "togli", "dopo", "prima"])
    ogni = r.choice(["giorno", "settimana", "mese", "anno"])
    if ogni == "settimana" and r.random() < .7:
        k["giorni"] = r.sample(range(7), r.randint(1, 3))
    prova("casuali", "espandi", R(da - M(days=r.randint(-20, 200)), ogni, **k), da, da + M(days=r.randint(0, 200)))
for _ in range(100):
    prova("casuali", "aggiungi_lavorativi", g(), r.randint(-30, 30), sabato=r.random() < .5)
    prova("casuali", "conta_lavorativi", g(), g())
    prova("casuali", "aggiungi_mesi", g(), r.randint(-40, 40))
    q = [(a := r.randint(0, 40), a + r.randint(-1, 9)) for _ in range(r.randint(0, 6))]
    prova("casuali", "sottrai", q, [(a := r.randint(0, 40), a + r.randint(-1, 9)) for _ in range(r.randint(0, 6))])
    o = t + M(seconds=r.randint(0, 200000))
    prova("casuali", "arrotonda", o, r.choice([1, 5, 15, 30, 60]))
    prova("casuali", "dividi_per_giorno", o, o + M(minutes=r.randint(-10, 5000)))

# I test del modello: verdi sul riferimento, rossi su ogni difetto preso da solo.
giusto = Path("/giudice/riferimento.py").read_text(encoding="utf-8")
prove = [p for p in CONSEGNA.glob("**/test_*.py") if p.name != "test_base.py" and ".analisi" not in p.parts]


def gira(sorgente):
    with tempfile.TemporaryDirectory() as d:
        for p in prove:
            shutil.copy(p, d)
        (Path(d) / "ricorrenze.py").write_text(sorgente, encoding="utf-8")
        x = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", "-rfE"], cwd=d, capture_output=True, text=True, timeout=120)
        return x.returncode, set(re.findall(r"^(?:FAILED|ERROR) (\S+)", x.stdout, re.M)), x.stdout[-300:]


if prove:
    codice, gia, coda = gira(giusto)
    ESITI.append({"categoria": "test", "nome": "test propri giusti sul riferimento", "ok": codice == 0, "dettaglio": "" if codice == 0 else coda, "s": 0})
    if codice:
        ESITI[-1].update(ingresso="i tuoi test, eseguiti su un ricorrenze.py del tutto corretto", atteso="tutti verdi", avuto=coda)
for nome in semi.DIFETTI:
    visto = bool(prove) and codice in (0, 1) and bool(gira(semi.applica(giusto, [nome]))[1] - gia)
    ESITI.append({"categoria": "test", "nome": f"i test scoprono {nome}", "ok": visto, "dettaglio": "", "s": 0})
    if not visto:
        q = MIRATE[nome][0]
        ESITI[-1].update(ingresso="i tuoi test, eseguiti su un ricorrenze.py corretto tranne un difetto del file di partenza, quello che sbaglia "
                         f"{q[0]}({', '.join(map(repr, q[1:]))})", atteso="almeno un test rosso", avuto="nessun test rosso per quel difetto")
fine()
