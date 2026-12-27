"""TETTO: con i casi sbagliati davanti, glimmer ripara i propri lavori falliti?

    python scripts/prova_tetto.py --repo CHECKOUT --api http://HOST:8090 --image IMMAGINE \\
        --falliti CARTELLA --out CARTELLA [--lavori 1_lavori ...] [--giri 3]

Per ogni lavoro: il giudice, con casi casuali nuovi, trova che cosa non torna;
glimmer riceve la richiesta originale, i propri file e fino a 5 di quei casi
(ingresso, atteso, avuto) senza spiegazioni; poi si rigiudica con un seme mai
usato. Fino a 3 giri da 20 minuti. Un giro salvato non si rifa', uno caduto per
la rete si mette da parte e si ripete.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("MAX_SECONDI", "1200")
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
from ab_affidabilita import libero  # noqa: E402
from esperimento_difficile import MAX_SECONDI, turno  # noqa: E402

COMPITI = ["lavori", "difetti", "foglio", "regex", "sql", "interprete"]
MOSTRATI = 5
SEME = 20261227

CODA = """

---

Questo lavoro e' gia' stato fatto una volta: i file nella cartella sono il risultato. Una verifica indipendente ha trovato casi in cui non fa quello che la richiesta qui sopra chiede. Eccone {n}:

{casi}

Correggi il lavoro perche' rispetti tutta la richiesta, non soltanto questi casi."""


def scegli(rossi: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fino a 5, uno per categoria a turno, i piu' corti prima: si leggono meglio."""
    gruppi: dict[str, list[dict[str, Any]]] = {}
    for e in sorted(rossi, key=lambda e: len(e.get("ingresso", "")) + len(e.get("atteso", "")) + len(e.get("avuto", ""))):
        gruppi.setdefault(e["categoria"], []).append(e)
    scelti: list[dict[str, Any]] = []
    while len(scelti) < min(MOSTRATI, len(rossi)):
        scelti += [g.pop(0) for g in gruppi.values() if g]
    return scelti[:MOSTRATI]


def messaggio(compito: str, rossi: list[dict[str, Any]]) -> str:
    casi = [f"Caso {i}\nIngresso:\n{e.get('ingresso') or e['nome']}\nAtteso: {e.get('atteso', '')}\nOttenuto: {e.get('avuto') or e['dettaglio']}"
            for i, e in enumerate(scegli(rossi), 1)]
    richiesta = (QUI / "compiti_difficili" / compito / "richiesta.md").read_text(encoding="utf-8").rstrip()
    return richiesta + CODA.format(n=len(casi), casi="\n\n".join(casi))


def giudica(compito: str, d: Path, immagine: str, giro: int) -> list[dict[str, Any]]:
    f = d / "giudizio.json"
    if not f.exists():
        g = controlla.giudica(compito, d / "consegna", immagine, seme=SEME + giro)
        if any(e["categoria"] == "giudice" for e in g):
            # Contenitore o tempo: si riprova una volta prima di crederci.
            g = controlla.giudica(compito, d / "consegna", immagine, seme=SEME + giro)
        f.write_text(json.dumps(g, ensure_ascii=False, indent=0), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))


def aspetta(api: str) -> None:
    while not libero(api):
        time.sleep(30)


def un_giro(a: argparse.Namespace, compito: str, prima: Path, d: Path, rossi: list[dict[str, Any]]) -> None:
    while not (d / "turno.json").exists():
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        (d / "messaggio.md").write_text(messaggio(compito, rossi), encoding="utf-8")
        aspetta(a.api)
        with tempfile.TemporaryDirectory(prefix="tetto-cwd-") as cwd:
            r = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--figlio", compito, "--prima", str(prima.resolve()), "--repo", str(a.repo.resolve()),
                 "--api", a.api, "--image", a.image, "--out", str(d.resolve())],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=MAX_SECONDI + 1800)
        f = d / "turno.json"
        if not f.exists() or json.loads(f.read_text(encoding="utf-8"))["motivo"] == "error":
            print(f"{d.parent.name} {d.name} NON VALIDO, da rifare {r.stderr[-600:]}", flush=True)
            scarti = a.out / "invalidi"
            scarti.mkdir(exist_ok=True)
            shutil.move(str(d), scarti / f"{d.parent.name}_{d.name}_{time.time_ns()}")
            time.sleep(60)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--falliti", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lavori", nargs="+", default=[f"{r}_{c}" for r in (1, 2, 3) for c in COMPITI])
    ap.add_argument("--giri", type=int, default=3)
    ap.add_argument("--solo-giudizio", action="store_true", help="solo il giudizio di partenza e il primo messaggio")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--prima", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.figlio:
        turno(a.repo, a.figlio, a.api, a.image, a.out, a.prima, (a.out / "messaggio.md").read_text(encoding="utf-8"))
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    for lavoro in a.lavori:
        compito = lavoro.split("_", 1)[1]
        prima = a.out / lavoro / "giro0"
        if not (prima / "consegna").exists():
            shutil.copytree(a.falliti / lavoro / "consegna", prima / "consegna")
        g = giudica(compito, prima, a.image, 0)
        punti = [f"{sum(e['ok'] for e in g)}/{len(g)}"]
        for giro in range(1, a.giri + 1):
            rossi = [e for e in g if not e["ok"]]
            if not rossi:
                break
            if a.solo_giudizio:
                (prima / "messaggio.md").write_text(messaggio(compito, rossi), encoding="utf-8")
                break
            d = a.out / lavoro / f"giro{giro}"
            un_giro(a, compito, prima / "consegna", d, rossi)
            g = giudica(compito, d, a.image, giro)
            t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
            punti.append(f"{sum(e['ok'] for e in g)}/{len(g)} ({t['secondi']:.0f}s {t['motivo']} {t['stato']})")
            print(f"  {lavoro} giro {giro}: {punti[-1]}", flush=True)
            prima = d
        print(f"{lavoro:14} {'PIENO' if all(e['ok'] for e in g) else 'NON PIENO'} | " + " -> ".join(punti), flush=True)
    print("SOLO GIUDIZIO" if a.solo_giudizio else "FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
