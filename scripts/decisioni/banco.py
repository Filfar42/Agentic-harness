"""Fase II: benchmark offline sugli stessi ingressi congelati. Non chiama modelli.

    python scripts/decisioni/banco.py dati_decisioni --json F            # validazione incrociata
    python scripts/decisioni/banco.py dati_decisioni --holdout --json F  # una volta sola, alla fine

In sviluppo ogni famiglia di compito viene predetta da un modello che non l'ha
mai vista. ``--holdout`` addestra su tutto lo sviluppo e misura sulle famiglie
congelate. L'etichetta delle mosse e' cio' che ha fatto il modello principale:
e' **accordo**, non correttezza. Le altre etichette vengono da fatti successivi.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from profila import SOLA_LETTURA, bootstrap, carica, per_turno

from core.decisioni.modello import Lineare

Esempio = dict[str, Any]
Distribuzione = dict[str, float]
_PAROLE = re.compile(r"[A-Za-z_]{4,24}")


# --------------------------------------------------------------------------- compiti


def _mossa(p: dict[str, Any]) -> str:
    c = p["chiamate"]
    if not c:
        return "chiudi"
    return "altro" if c[0]["categoria"] == "domanda" else c[0]["categoria"]


def tratti_stato(passi: list[dict[str, Any]], i: int) -> list[str]:
    """Solo cio' che l'harness sa **prima** del passo ``i``."""
    prima = passi[:i]
    mosse = [_mossa(p) for p in prima]
    t = ["b", "m1=" + (mosse[-1] if mosse else "inizio"),
         "m12=" + "|".join(mosse[-2:]), "m123=" + "|".join(mosse[-3:]),
         "pos=" + ("0" if i == 0 else "1-3" if i < 4 else "4-15" if i < 16 else "16+")]
    if prima:
        ultima = prima[-1]["chiamate"]
        ok = all(c["ok"] for c in ultima)
        t += [f"ok={ok}", f"m1ok={mosse[-1]}|{ok}"]
        if ultima:
            u = ultima[-1]
            t.append("tool=" + u["tool"])
            if u["tool"] == "manage_plan":
                t.append("piano=" + str(u["args"].get("action")))
            t += ["e:" + w.lower() for w in sorted(set(_PAROLE.findall(u["esito"][-600:])))[:40]]
        da_verifica = next((k for k, m in enumerate(reversed(mosse)) if m == "verifica"), 99)
        t.append("dv=" + str(min(da_verifica, 6)))
        t.append("scritto=" + str("scrivi" in mosse))
        t += ["r:" + w.lower() for w in sorted(set(_PAROLE.findall(prima[-1]["risposta"][-300:])))[:20]]
    t += ["s=" + s for s in passi[i]["solleciti"]]
    return t


def compito_mossa(turni: dict[Any, list[dict[str, Any]]]) -> list[Esempio]:
    return [{"famiglia": p["famiglia"], "gruppo": k, "x": tratti_stato(passi, i), "y": _mossa(p),
             "peso": p["gen_s"] or 0.0}
            for k, passi in turni.items() for i, p in enumerate(passi)]


def compito_leggero(turni: dict[Any, list[dict[str, Any]]]) -> list[Esempio]:
    """Il prossimo passo sara' leggero? E' la domanda di chi sceglie modello o pensiero."""
    return [{"famiglia": p["famiglia"], "gruppo": k, "x": tratti_stato(passi, i),
             "y": "leggero" if p["pensiero_chars"] + p["risposta_chars"] + p["args_chars"] < 800
             else "pesante", "peso": p["gen_s"] or 0.0}
            for k, passi in turni.items() for i, p in enumerate(passi)]


ETA = 3


def _nomi(c: dict[str, Any]) -> list[str]:
    grezzi = c["bersagli"] or re.findall(r"[\w./-]+\.\w{1,5}\b", str(c["args"].get("command") or ""))[:4]
    return [n for n in (b.replace("\\", "/").rsplit("/", 1)[-1] for b in grezzi) if len(n) >= 4]


def _testo(p: dict[str, Any]) -> str:
    return p["risposta"] + p["pensiero"] + json.dumps([c["args"] for c in p["chiamate"]], ensure_ascii=False)


def compito_contesto(turni: dict[Any, list[dict[str, Any]]]) -> list[Esempio]:
    """Dopo ``ETA`` passi: il file letto verra' ancora **riletto** da qui in avanti?

    "serve" = lo stesso file viene riletto piu' avanti, cioe' toglierlo costa un
    passo. Nominarlo soltanto non conta: il modello puo' citarlo a memoria.
    """
    fuori = []
    for k, passi in turni.items():
        testi = [_testo(p) for p in passi]
        for i, p in enumerate(passi[:-ETA - 1]):
            for c in p["chiamate"]:
                nomi = _nomi(c)
                if c["categoria"] not in SOLA_LETTURA or not nomi or not c["ok"]:
                    continue
                dopo = [set(_nomi(d)) for q in passi[i + 1 + ETA:] for d in q["chiamate"]
                        if d["categoria"] in SOLA_LETTURA]
                y = any(set(nomi) & d for d in dopo)
                fin = passi[i + 1:i + 1 + ETA]
                scritto = any(set(nomi) & set(_nomi(d)) for q in fin for d in q["chiamate"]
                              if d["categoria"] == "scrivi")
                riletto = any(set(nomi) & set(_nomi(d)) for q in fin for d in q["chiamate"]
                              if d["categoria"] in SOLA_LETTURA)
                citato = sum(any(n in t for n in nomi) for t in testi[i + 1:i + 1 + ETA])
                est = nomi[0].rsplit(".", 1)[-1]
                fuori.append({"famiglia": p["famiglia"], "gruppo": k, "y": "serve" if y else "non serve",
                              "scritto": scritto, "riletto": riletto, "citato": citato, "peso": 1.0,
                              "x": ["b", f"scritto={scritto}", f"riletto={riletto}", f"citato={citato}",
                                    "est=" + est, "tool=" + c["tool"], f"test={'test' in nomi[0]}",
                                    f"dim={len(str(c['esito_chars']))}", f"pos={min(4, i // 5)}",
                                    f"n={min(4, len(nomi))}"]})
    return fuori


def compito_errori(turni: dict[Any, list[dict[str, Any]]]) -> list[Esempio]:
    """Dopo un comando fallito, che cosa lo ha risolto davvero nei 6 passi seguenti?"""
    fuori = []
    for k, passi in turni.items():
        for i, p in enumerate(passi):
            for c in p["chiamate"]:
                if c["ok"] or c["tool"] != "run_command":
                    continue
                y, scritto = "cambia", False
                for q in passi[i + 1:i + 7]:
                    for d in q["chiamate"]:
                        if d["identita"] and d["identita"] == c["identita"] and d["ok"]:
                            y = "correggi" if scritto else "riprova"
                            break
                        scritto = scritto or d["categoria"] == "scrivi"
                    else:
                        continue
                    break
                e = c["esito"].lower()
                fuori.append({"famiglia": p["famiglia"], "gruppo": k, "y": y, "peso": 1.0,
                              "categoria": c["categoria"], "esito": e,
                              "x": ["b", "cat=" + c["categoria"], f"sec={int(c['durata_s'] > 20)}"]
                              + ["e:" + w for w in sorted(set(_PAROLE.findall(e[-1500:])))[:80]]})
    return fuori


# --------------------------------------------------------------------------- regole


def regola_mossa(e: Esempio) -> Distribuzione:
    x = set(e["x"])
    if "pos=0" in x:
        return {"leggi": .8, "cerca": .1, "scrivi": .1}
    if "m1=scrivi" in x:
        return {"verifica": .5, "scrivi": .4, "leggi": .1}
    if "m1ok=verifica|False" in x:
        return {"scrivi": .5, "leggi": .3, "verifica": .2}
    if "m1ok=verifica|True" in x:
        return {"piano": .4, "verifica": .3, "scrivi": .3}
    if "m1=piano" in x:
        return {"scrivi": .5, "leggi": .3, "verifica": .2}
    return {"leggi": .5, "scrivi": .4, "verifica": .1}


def regola_leggero(e: Esempio) -> Distribuzione:
    p = .7 if {"m1=leggi", "m1=cerca", "pos=0"} & set(e["x"]) else .4
    return {"leggero": p, "pesante": 1 - p}


def regola_contesto(e: Esempio) -> Distribuzione:
    p = .7 if e["scritto"] or e["riletto"] else .5 if e["citato"] else .2
    return {"serve": p, "non serve": 1 - p}


def regola_errori(e: Esempio) -> Distribuzione:
    if re.search(r"timeout|timed out|connection|docker|temporar", e["esito"]):
        return {"riprova": .6, "cambia": .3, "correggi": .1}
    if e["categoria"] == "verifica":
        return {"correggi": .7, "cambia": .25, "riprova": .05}
    return {"cambia": .8, "correggi": .15, "riprova": .05}


# --------------------------------------------------------------------------- misura


def _frequenze(es: Sequence[Esempio]) -> Distribuzione:
    c = Counter(e["y"] for e in es)
    return {k: v / len(es) for k, v in c.items()}


def _bigramma(es: Sequence[Esempio]) -> Callable[[Esempio], Distribuzione]:
    tab: dict[str, Counter[str]] = defaultdict(Counter)
    for e in es:
        for t in e["x"][1:3]:
            tab[t][e["y"]] += 1
    base = _frequenze(es)

    def f(e: Esempio) -> Distribuzione:
        for t in reversed(e["x"][1:3]):
            n = sum(tab[t].values())
            if n >= 10:
                return {k: (tab[t][k] + base[k]) / (n + 1) for k in base}
        return base
    return f


def _lineare(es: Sequence[Esempio]) -> Callable[[Esempio], Distribuzione]:
    famiglie = sorted({e["famiglia"] for e in es})
    r = random.Random(1)
    r.shuffle(famiglie)
    cal = set(famiglie[: max(1, len(famiglie) // 5)])
    dentro = [e for e in es if e["famiglia"] not in cal]
    fuori = [e for e in es if e["famiglia"] in cal]
    m = Lineare(sorted({e["y"] for e in es})).addestra([e["x"] for e in dentro], [e["y"] for e in dentro])
    m.calibra([e["x"] for e in fuori], [e["y"] for e in fuori])
    return lambda e: m.probabilita(e["x"])


def auc(punti: list[float], veri: list[bool]) -> float | None:
    pos = [p for p, v in zip(punti, veri, strict=True) if v]
    neg = [p for p, v in zip(punti, veri, strict=True) if not v]
    if not pos or not neg:
        return None
    ordinati = sorted(set(punti))
    cp, cn = Counter(pos), Counter(neg)
    sotto = vinte = 0.0
    for v in ordinati:
        vinte += cp[v] * (sotto + cn[v] / 2)
        sotto += cn[v]
    return vinte / (len(pos) * len(neg))


def misura(es: Sequence[Esempio], pred: Sequence[Distribuzione], positivo: str = "") -> dict[str, Any]:
    ordinate = [sorted(p, key=lambda k, p=p: -p[k]) for p in pred]
    giusti = [o[0] == e["y"] for o, e in zip(ordinate, es, strict=True)]
    gruppi: dict[Any, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for e, g in zip(es, giusti, strict=True):
        gruppi[e["gruppo"]][0] += g
        gruppi[e["gruppo"]][1] += 1
    conf = [(p[o[0]], g) for p, o, g in zip(pred, ordinate, giusti, strict=True)]
    fuori: dict[str, Any] = {
        "n": len(es), "accuratezza": sum(giusti) / len(es),
        "ic95": bootstrap([(a, b) for a, b in gruppi.values()], 1000),
        "richiamo@2": sum(e["y"] in o[:2] for e, o in zip(es, ordinate, strict=True)) / len(es),
        "richiamo@3": sum(e["y"] in o[:3] for e, o in zip(es, ordinate, strict=True)) / len(es)}
    ece = 0.0
    for b in range(10):
        q = [(c, g) for c, g in conf if b / 10 <= c < (b + 1) / 10 or (b == 9 and c == 1)]
        if q:
            ece += abs(sum(c for c, _ in q) - sum(g for _, g in q)) / len(es)
    fuori["ece"] = ece
    # Selettiva: quanta parte dei casi si puo' decidere tenendo la precisione richiesta.
    conf.sort(key=lambda t: -t[0])
    for soglia in (.8, .9, .95):
        coperti = buoni = 0
        for n, (_, g) in enumerate(conf, 1):
            buoni += g
            if n >= 20 and buoni / n >= soglia:
                coperti = n
        fuori[f"copertura_a_precisione_{soglia}"] = coperti / len(es)
    if positivo:
        fuori["auc"] = auc([p.get(positivo, 0.0) for p in pred], [e["y"] == positivo for e in es])
    return fuori


COMPITI: dict[str, tuple[Callable[..., list[Esempio]], Callable[[Esempio], Distribuzione], str]] = {
    "prossima_mossa": (compito_mossa, regola_mossa, ""),
    "passo_leggero": (compito_leggero, regola_leggero, "leggero"),
    "contesto_da_tenere": (compito_contesto, regola_contesto, "serve"),
    "triage_errori": (compito_errori, regola_errori, ""),
}


def valuta(nome: str, sviluppo: list[Esempio], prova: list[Esempio] | None) -> dict[str, Any]:
    _, regola, positivo = COMPITI[nome]
    metodi: dict[str, Callable[[Sequence[Esempio]], Callable[[Esempio], Distribuzione]]] = {
        "piu_frequente": lambda es: (lambda _e, f=_frequenze(es): f),
        "regole": lambda _es: regola, "lineare": _lineare}
    if nome in ("prossima_mossa", "passo_leggero"):
        metodi["bigramma"] = _bigramma
    es = prova if prova is not None else sviluppo
    fuori: dict[str, Any] = {"classi": dict(Counter(e["y"] for e in es).most_common()),
                             "famiglie": len({e["famiglia"] for e in es})}
    for m, costruisci in metodi.items():
        if prova is not None:
            f = costruisci(sviluppo)
            inizio = time.perf_counter()
            pred = [f(e) for e in prova]
            costo = (time.perf_counter() - inizio) / len(prova)
        else:
            pred, costo = [{}] * len(es), 0.0
            for fam in sorted({e["famiglia"] for e in es}):
                f = costruisci([e for e in es if e["famiglia"] != fam])
                inizio = time.perf_counter()
                for i, e in enumerate(es):
                    if e["famiglia"] == fam:
                        pred[i] = f(e)
                costo += time.perf_counter() - inizio
            costo /= len(es)
        fuori[m] = {**misura(es, pred, positivo), "microsecondi": costo * 1e6}
    return fuori


def _arrotonda(o: Any) -> Any:
    if isinstance(o, float):
        return round(o, 4)
    if isinstance(o, dict):
        return {k: _arrotonda(v) for k, v in o.items()}
    return [_arrotonda(v) for v in o] if isinstance(o, list | tuple) else o


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--holdout", action="store_true")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    sviluppo = per_turno(carica(a.dati, "sviluppo")[1])
    prova = per_turno(carica(a.dati, "holdout")[1]) if a.holdout else None
    fuori = {nome: valuta(nome, c[0](sviluppo), c[0](prova) if prova is not None else None)
             for nome, c in COMPITI.items()}
    testo = json.dumps(_arrotonda({"holdout": a.holdout, **fuori}), ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
