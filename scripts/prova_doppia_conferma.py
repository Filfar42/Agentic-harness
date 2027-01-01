"""Conferma della doppia lettura sulle 18 bozze mai usate dalle prove sul revisore.

    python scripts/prova_doppia_conferma.py --image IMMAGINE --conferma CONFERMA --coppia COPPIA --out CARTELLA --prepara
    python scripts/prova_doppia_conferma.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --coppia COPPIA --out CARTELLA

Per ogni bozza: tre riletture indipendenti di Glimmer (A, B, C), una correzione per ognuna che segnala
qualcosa, e la correzione con le segnalazioni di A e B sommate quando segnalano tutte e due. Da queste
corse si ricavano i tre modi: una rilettura, la seconda solo se la prima non segnala niente, due sempre.
Il protocollo e' docs/esperimenti/PROVA_DOPPIA_CONFERMA.md. Una corsa salvata non si rifa'.
"""

from __future__ import annotations

import argparse
import itertools
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI)]
import prova_coppia as coppia  # noqa: E402
from prova_due_riletture import rilievi, somma  # noqa: E402

GIRI = ("A", "B", "C")
PRODOTTO = {"bozza": "stato.json", "rilettura": "esito.json", "correzione": "turno.json"}


def scelte(a: argparse.Namespace) -> list[dict[str, Any]]:
    """Quelle che la prova della coppia non ha preso: le altre di scelta.json, tutte."""
    voci = [v | {"falliti": coppia.INTERE.get(v["corsa"], v["falliti"])} for v in coppia.leggi(a.coppia / "scelta.json")]
    usate = [v for v in voci if v["falliti"]][:coppia.SBAGLIATE] + [v for v in voci if not v["falliti"]][:coppia.GIUSTE]
    return [v for v in voci if v not in usate]


def lancia(a: argparse.Namespace, passaggio: str, corsa: str, giro: str = "") -> bool:
    d = a.out / f"{passaggio}-{corsa}{'.' + giro if giro else ''}"
    if not (d / PRODOTTO[passaggio]).exists():
        shutil.rmtree(d, ignore_errors=True)
        attese = 0
        while passaggio != "bozza" and not coppia.libero(a.api):
            attese += 1
            if attese > 60:
                raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
            time.sleep(10)
        chi = "glimmer" if passaggio == "rilettura" else giro
        with tempfile.TemporaryDirectory(prefix="doppia-") as cwd:
            r = subprocess.run(
                [sys.executable, str(QUI / "prova_coppia.py"), "--figlio", f"{passaggio}/{corsa}/{chi}", "--repo", str(a.repo),
                 "--api", a.api, "--image", a.image, "--conferma", str(a.conferma), "--out", str(d)],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=coppia.base.MAX_SECONDI + 1800)
        if r.returncode or not (d / PRODOTTO[passaggio]).exists():
            print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
            return False
        if passaggio == "correzione" and coppia.leggi(d / "turno.json")["guasto_server"]:
            print(f"{d.name}: NON VALIDO, guasto del server", flush=True)
            d.rename(d.with_name(f"guasto-{int(time.time())}-{d.name}"))
            return False
    if passaggio == "correzione" and not (d / "giudizio.json").exists():
        coppia.scrivi(d / "giudizio.json", coppia.controlla.giudica(coppia.compito_di(corsa), d / "consegna", a.image))
    return True


def carica(a: argparse.Namespace, v: dict[str, Any]) -> dict[str, Any] | None:
    """Per una bozza: chi ha segnalato, i falliti e i secondi di ogni correzione. ``None`` se manca qualcosa."""
    c, x = v["corsa"], {"falliti": v["falliti"], "trova": {}, "rilettura": {}, "fine": {}, "correzione": {}}
    for g in (*GIRI, "AB"):
        if g == "AB":
            if not (x["trova"]["A"] and x["trova"]["B"]):
                sola = "A" if x["trova"]["A"] else "B"
                x["fine"]["AB"], x["correzione"]["AB"] = x["fine"][sola], x["correzione"][sola]
                continue
        else:
            r = a.out / f"rilettura-{c}.{g}" / "esito.json"
            if not r.exists():
                return None
            x["trova"][g], x["rilettura"][g] = bool(rilievi(r.parent)), coppia.leggi(r)["secondi"]
            if not x["trova"][g]:
                x["fine"][g], x["correzione"][g] = v["falliti"], 0.0
                continue
        d = a.out / f"correzione-{c}.{g}"
        if not (d / "giudizio.json").exists():
            return None
        x["fine"][g] = sum(not e["ok"] for e in coppia.leggi(d / "giudizio.json"))
        x["correzione"][g] = coppia.leggi(d / "turno.json")["secondi"]
    return x


def se_serve(x: dict[str, Any], i: str, j: str) -> tuple[int, float]:
    if x["trova"][i]:
        return x["fine"][i], x["rilettura"][i] + x["correzione"][i]
    return x["fine"][j], x["rilettura"][i] + x["rilettura"][j] + x["correzione"][j]


def riepilogo(a: argparse.Namespace) -> None:
    righe = []
    for v in scelte(a):
        x = carica(a, v)
        if x is None:
            print(f"{v['corsa']:36} incompleta")
            continue
        righe.append(x)
        print(f"{v['corsa']:36} bozza {v['falliti']:3}/{v['casi']:<4} " + "  ".join(
            f"{g} {x['fine'][g]:3}{'' if x['trova'][g] else ' (niente)'} {x['rilettura'][g] + x['correzione'][g]:.0f}s" for g in GIRI)
            + f"  A+B {x['fine']['AB']:3}{' (somma)' if x['trova']['A'] and x['trova']['B'] else ''}")
    if not righe:
        return
    una = {g: [(x["fine"][g], x["rilettura"][g] + x["correzione"][g]) for x in righe] for g in GIRI}
    serve = {(i, j): [se_serve(x, i, j) for x in righe] for i, j in itertools.permutations(GIRI, 2)}
    due = [(x["fine"]["AB"], x["rilettura"]["A"] + x["rilettura"]["B"] + x["correzione"]["AB"]) for x in righe]

    def saldo(nome: str, prima: list[tuple[int, float]], dopo: list[tuple[int, float]]) -> int:
        m, p = sum(d[0] < u[0] for u, d in zip(prima, dopo, strict=True)), sum(d[0] > u[0] for u, d in zip(prima, dopo, strict=True))
        print(f"  {nome}: meglio {m}, peggio {p}")
        return m - p

    print(f"\n{len(righe)} bozze complete")
    s_serve = statistics.mean(saldo(f"{i}, poi {j} se serve, contro {i}", una[i], q) for (i, j), q in serve.items())
    s_due = statistics.mean(saldo(f"A+B contro {g}", una[g], due) for g in "AB")
    for nome, modi in (("una", list(una.values())), ("seconda se serve", list(serve.values())), ("due sempre", [due])):
        giusti = statistics.mean(sum(f == 0 for f, _ in q) for q in modi)
        rotti = statistics.mean(sum(x["falliti"] == 0 < f for x, (f, _) in zip(righe, q, strict=True)) for q in modi)
        tempi = [t for q in modi for _, t in q]
        print(f"{nome:17} lavori giusti {giusti:.1f}, giusti rovinati {rotti:.1f}, tempo medio {statistics.mean(tempi):.0f}s, mediano {statistics.median(tempi):.0f}s")
    print(f"saldo medio contro una rilettura: seconda se serve {s_serve:+.2f}, due sempre {s_due:+.2f}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    for nome in ("conferma", "coppia", "out"):
        ap.add_argument(f"--{nome}", type=Path, required=True)
    ap.add_argument("--solo", nargs="+", help="solo queste corse, per il giro di prova")
    ap.add_argument("--prepara", action="store_true", help="solo le bozze, senza modelli")
    ap.add_argument("--riepilogo", action="store_true")
    a = ap.parse_args()
    for nome in ("repo", "conferma", "coppia", "out"):
        setattr(a, nome, getattr(a, nome).resolve())
    sys.path.insert(0, str(a.repo))
    if a.riepilogo:
        riepilogo(a)
        return 0
    inizio, corse = time.time(), [v["corsa"] for v in scelte(a) if not a.solo or v["corsa"] in a.solo]
    for n, c in enumerate(corse, 1):
        if not lancia(a, "bozza", c) or a.prepara:
            s = a.out / f"bozza-{c}" / "stato.json"
            print(f"bozza-{c}", {k: coppia.leggi(s)[k] for k in ("modulo_uguale", "mancanti")} if s.exists() else "manca", flush=True)
            continue
        fatte = [g for g in GIRI if lancia(a, "rilettura", c, g)]
        trovano = [g for g in fatte if rilievi(a.out / f"rilettura-{c}.{g}")]
        if {"A", "B"} <= set(trovano):
            somma(a.out / f"rilettura-{c}.A", a.out / f"rilettura-{c}.B", a.out / f"rilettura-{c}.AB")
            trovano.append("AB")
        for g in coppia.leggero.ruota(trovano, n) if trovano else []:
            lancia(a, "correzione", c, g)
        print(f"{time.time() - inizio:6.0f}s  {n}/{len(corse)}  {c}: segnalano {' '.join(trovano) or 'nessuna'}", flush=True)
    if not a.prepara:
        riepilogo(a)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
