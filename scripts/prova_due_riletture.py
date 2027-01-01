"""Due riletture di Glimmer al posto di una: le segnalazioni si sommano e Glimmer corregge una volta sola.

    python scripts/prova_due_riletture.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA \\
        --coppia CARTELLA_DELLA_COPPIA --revisore20 CARTELLA_REVISORE20 --out CARTELLA

Le riletture ci sono gia', fatte dallo stesso revisore sulle stesse 30 bozze in due giorni diversi:
``prima`` (prova della coppia) e ``seconda`` (giro ``oggi.1`` della prova a 20 passi). Qui girano solo
le correzioni che mancano: ``seconda`` da sola e ``due``, le segnalazioni sommate. Se solo una delle due
riletture ha segnalato qualcosa, ``due`` e' per forza uguale a quella e non si rifa'.
Il protocollo e' docs/esperimenti/PROVA_DUE_RILETTURE.md. Una corsa salvata non si rifa'.
"""

from __future__ import annotations

import argparse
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


def scelte(a: argparse.Namespace) -> list[dict[str, Any]]:
    voci = [v | {"falliti": coppia.INTERE.get(v["corsa"], v["falliti"])} for v in coppia.leggi(a.coppia / "scelta.json")]
    return [v for v in voci if v["falliti"]][:coppia.SBAGLIATE] + [v for v in voci if not v["falliti"]][:coppia.GIUSTE]


def riletture(a: argparse.Namespace, corsa: str) -> tuple[Path, Path]:
    return a.coppia / f"rilettura-{corsa}.glimmer", a.revisore20 / f"rilettura-{corsa}.oggi.1"


def rilievi(d: Path) -> str:
    return str(coppia.leggi(d / "esito.json")["rilievi"] or "").strip()


def somma(prima: Path, seconda: Path, d: Path) -> None:
    """In ``d`` le segnalazioni delle due riletture, una dopo l'altra, e le prove di tutte e due."""
    if (d / "esito.json").exists():
        return
    altro = rilievi(seconda)
    shutil.copytree(prima / "ws", d / "ws", dirs_exist_ok=True)
    # I due revisori usano gli stessi nomi: le prove della seconda rilettura ne prendono uno loro.
    for f in sorted((seconda / "ws" / ".analisi").glob("*.py")):
        nuovo = f"test_bis_{f.name[5:]}" if f.name.startswith("test_") else f"bis_{f.name}"
        shutil.copy(f, d / "ws" / ".analisi" / nuovo)
        altro = altro.replace(f".analisi/{f.name}", f".analisi/{nuovo}")
    coppia.scrivi(d / "esito.json", {"rilievi": f"{rilievi(prima)}\n{altro}", "concluso": True})


def prepara(a: argparse.Namespace, corsa: str) -> list[str]:
    """Le cartelle da cui riparte Glimmer. Torna i modi che hanno bisogno di una correzione nuova."""
    prima, seconda = riletture(a, corsa)
    uno, altro = rilievi(prima), rilievi(seconda)
    if not altro:
        return []
    shutil.copytree(a.coppia / f"bozza-{corsa}", a.out / f"bozza-{corsa}", dirs_exist_ok=True)
    d = a.out / f"rilettura-{corsa}.seconda"
    if not (d / "esito.json").exists():
        shutil.copytree(seconda / "ws", d / "ws", dirs_exist_ok=True)
        shutil.copy(seconda / "esito.json", d / "esito.json")
    if not uno:
        return ["seconda"]
    somma(prima, seconda, a.out / f"rilettura-{corsa}.due")
    return ["seconda", "due"]


def finali(a: argparse.Namespace, v: dict[str, Any]) -> dict[str, dict[str, Any] | None]:
    """Com'e' finita la bozza nei tre modi. Chi non ha segnalazioni lascia la bozza com'e'."""
    c = v["corsa"]
    prima, seconda = riletture(a, c)
    bozza = {"falliti": v["falliti"], "casi": v["casi"], "secondi": 0.0, "da": "bozza", "motivo": ""}

    def corretta(d: Path) -> dict[str, Any] | None:
        if not (d / "giudizio.json").exists():
            return None
        g, t = coppia.leggi(d / "giudizio.json"), coppia.leggi(d / "turno.json")
        return {"falliti": sum(not e["ok"] for e in g), "casi": len(g), "secondi": t["secondi"], "da": d.name.rsplit(".", 1)[1],
                "motivo": t["motivo"]}

    uno = corretta(a.coppia / f"correzione-{c}.glimmer") if rilievi(prima) else bozza
    altro = corretta(a.out / f"correzione-{c}.seconda") if rilievi(seconda) else bozza
    due = corretta(a.out / f"correzione-{c}.due") if rilievi(prima) and rilievi(seconda) else uno if rilievi(prima) else altro
    tempi = [coppia.leggi(d / "esito.json")["secondi"] for d in (prima, seconda)]
    return {n: x and {**x, "tutto": x["secondi"] + t}
            for n, x, t in (("prima", uno, tempi[0]), ("seconda", altro, tempi[1]), ("due", due, sum(tempi)))}


def riepilogo(a: argparse.Namespace) -> None:
    righe = []
    for v in scelte(a):
        x = finali(a, v)
        print(f"{v['corsa']:34} bozza {v['falliti']:3}/{v['casi']:<4} " + "  ".join(
            f"{n} {y['falliti']:3} ({y['da']}, {y['tutto']:.0f}s) {y['motivo']}" if y else f"{n} manca" for n, y in x.items()))
        if all(x.values()):
            righe.append((v, x))
    print()
    saldi = []
    for n in ("prima", "seconda"):
        q = [(x[n]["falliti"], x["due"]["falliti"]) for _, x in righe]
        m, p = sum(d < u for u, d in q), sum(d > u for u, d in q)
        saldi.append(m - p)
        print(f"due contro {n}: {len(q)} bozze, meglio {m}, peggio {p}, pari {len(q) - m - p}")
    for n in ("prima", "seconda", "due"):
        y = [(v["falliti"], x[n]) for v, x in righe]
        print(f"{n}: lavori giusti {sum(r['falliti'] == 0 for _, r in y)}, giusti rovinati {sum(b == 0 < r['falliti'] for b, r in y)}, "
              f"meglio della bozza {sum(r['falliti'] < b for b, r in y)}, peggio {sum(r['falliti'] > b for b, r in y)}, "
              f"rilettura e correzione mediana {statistics.median(r['tutto'] for _, r in y):.0f}s, media {statistics.mean(r['tutto'] for _, r in y):.0f}s")
    print(f"saldo medio {sum(saldi) / 2:+.1f}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    for nome in ("conferma", "coppia", "revisore20", "out"):
        ap.add_argument(f"--{nome}", type=Path, required=True)
    ap.add_argument("--solo", nargs="+", help="solo queste corse, per il giro di prova")
    ap.add_argument("--prepara", action="store_true", help="solo le cartelle di partenza, senza modelli")
    ap.add_argument("--riepilogo", action="store_true")
    a = ap.parse_args()
    for nome in ("repo", "conferma", "coppia", "revisore20", "out"):
        setattr(a, nome, getattr(a, nome).resolve())
    sys.path.insert(0, str(a.repo))
    if a.riepilogo:
        riepilogo(a)
        return 0
    lavori = [(v["corsa"], m) for v in scelte(a) if not a.solo or v["corsa"] in a.solo for m in prepara(a, v["corsa"])]
    print(f"{len(lavori)} correzioni da fare", flush=True)
    if a.prepara:
        return 0
    inizio = time.time()
    for n, (corsa, modo) in enumerate(lavori, 1):
        d = a.out / f"correzione-{corsa}.{modo}"
        if not (d / "turno.json").exists():
            shutil.rmtree(d, ignore_errors=True)
            attese = 0
            while not coppia.libero(a.api):
                attese += 1
                if attese > 60:
                    raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                time.sleep(10)
            with tempfile.TemporaryDirectory(prefix="due-") as cwd:
                r = subprocess.run(
                    [sys.executable, str(QUI / "prova_coppia.py"), "--figlio", f"correzione/{corsa}/{modo}", "--repo", str(a.repo),
                     "--api", a.api, "--image", a.image, "--conferma", str(a.conferma), "--out", str(d)],
                    cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                    env={**os.environ, "PYTHONUTF8": "1"}, timeout=coppia.base.MAX_SECONDI + 1800)
            if r.returncode or not (d / "turno.json").exists():
                print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                continue
            if coppia.leggi(d / "turno.json")["guasto_server"]:
                print(f"{d.name}: NON VALIDO, guasto del server", flush=True)
                d.rename(d.with_name(f"guasto-{int(time.time())}-{d.name}"))
                continue
        if not (d / "giudizio.json").exists():
            coppia.scrivi(d / "giudizio.json", coppia.controlla.giudica(coppia.compito_di(corsa), d / "consegna", a.image))
        print(f"{time.time() - inizio:6.0f}s  {n}/{len(lavori)}  {d.name}", flush=True)
    riepilogo(a)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
