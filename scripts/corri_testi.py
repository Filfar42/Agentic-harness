"""La prova di docs/esperimenti/PROMPT_E_PIANO.md in fila, senza nessuno davanti.

    python scripts/corri_testi.py --api http://HOST:8090 --image IMMAGINE --out CARTELLA

Prima le scelte; se il criterio passa, i 48 turni. Se non passa si ferma: i testi
vanno rivisti a mano, come dice il protocollo. Rilanciato, riprende da dove era.
``stato.json`` dice a che punto e', ``corsa.log`` tutto il resto.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import harness_leggero as leggero  # noqa: E402
import prova_scelte  # noqa: E402
import testi_corti  # noqa: E402

TENTATIVI = 3


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    scelte, turni = out / "scelte", out / "turni"

    def stato(voce: str) -> None:
        fatti = len(list(turni.glob("*/turno.json")))
        (out / "stato.json").write_text(json.dumps({"ora": time.strftime("%d/%m %H:%M:%S"), "voce": voce, "turni": fatti}),
                                        encoding="utf-8")
        print(time.strftime("%d/%m %H:%M:%S"), voce, fatti, flush=True)

    def corri(voce: str, script: str, *argomenti: str) -> None:
        stato(voce)
        with (out / "corsa.log").open("a", encoding="utf-8") as log:
            subprocess.run([sys.executable, str(QUI / script), *argomenti, "--base", "oggi", "--api", a.api],
                           cwd=out, stdout=log, stderr=subprocess.STDOUT)

    attese = len(prova_scelte.MODI) * len(prova_scelte.VOCI) * 2
    for _ in range(TENTATIVI):
        if len(list(scelte.glob("*.json"))) < attese:
            corri("scelte", "prova_scelte.py", "--out", str(scelte))
    if len(list(scelte.glob("*.json"))) < attese:
        stato("FERMA: scelte incomplete")
        return 1
    if not prova_scelte.riepilogo(scelte):
        stato("FERMA: le scelte non passano, rivedere i testi")
        return 1
    attesi = len(leggero.COMPITI_INTERI) * len(testi_corti.MODI)
    for _ in range(TENTATIVI):
        if len(list(turni.glob("*/turno.json"))) < attesi:
            corri("turni", "prova_campagna.py", "testi", "--image", a.image, "--out", str(turni))
    stato("FINE" if len(list(turni.glob("*/turno.json"))) == attesi else "FERMA: turni incompleti")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
