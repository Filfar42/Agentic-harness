"""Glimmer revisore con 20 passi e solleciti scritti per chi rivede, sulle 30 bozze della prova della coppia.

    python scripts/prova_revisore20.py --api http://HOST:8090 --image IMMAGINE --bozze CARTELLA_DELLA_COPPIA --out CARTELLA

Tre riletture per bozza, a turno: ``venti.1``, ``oggi.1``, ``venti.2``. Nessuna correzione: la prova della
coppia ha gia' detto che Glimmer corregge 45 difetti veri su 47 fra quelli segnalati.
Il protocollo e' docs/esperimenti/PROVA_REVISORE20.md. La variante vive solo qui: nelle impostazioni
dell'harness non c'e'. Una corsa salvata non si rifa'; ``--riepilogo`` rilegge i risultati.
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

GIRI = ("venti.1", "oggi.1", "venti.2")
PASSI = 20
ROSSA = (
    "La prova `{command}` e' ancora rossa e la tua risposta non dice perche'.\n"
    "Se dimostra un difetto del codice, riportalo come rilievo. Se e' sbagliata la prova, correggila o "
    "toglila e rieseguila. Il codice del progetto non lo cambi tu: lo fara' l'autore."
)
FERMO = (
    "Negli ultimi {passi} passi non e' uscito niente di nuovo. Ultime chiamate: {ultime}.\n"
    "Scegli un solo caso ancora aperto e provalo, oppure chiudi con i casi che hai gia' visto fallire."
)


def accendi() -> None:
    """La variante: 20 passi, e nessun sollecito che chieda al revisore di sistemare il codice."""
    from core import agent, revisore
    from core.ciclo import reti
    from core.textutils import strip_think

    prima = f"Hai al massimo {revisore.MAX_PASSI_REVISORE} passi."
    if prima not in revisore.PROMPT_REVISORE:
        raise SystemExit("Il prompt del revisore e' cambiato: la variante non si applica.")
    revisore.PROMPT_REVISORE = revisore.PROMPT_REVISORE.replace(prima, f"Hai al massimo {PASSI} passi.")
    revisore.MAX_PASSI_REVISORE = PASSI

    def rete_prova_rossa(c: Any) -> Any:
        if not c.rossa or c.stato.scattata("verifica") or not c.c_e_ancora_un_passo or not c.stato.servizio_disponibile:
            return None
        detto = strip_think(c.risposta or "").strip().upper()
        if detto and revisore.NESSUN_RILIEVO not in detto and revisore.NON_CONCLUSA not in detto:
            return None  # ha scritto i rilievi: la prova rossa e' la loro dimostrazione
        return reti.Intervento(rete="verifica", conteggio="verify", sollecito=ROSSA.format(command=c.rossa[0]),
                               registra="sempre", turno_assistente=True)

    if reti.rete_verifica not in reti.RETI_SENZA_TOOL:
        raise SystemExit("La rete sulla verifica rossa non c'e' piu': la variante non si applica.")
    reti.RETI_SENZA_TOOL = tuple(rete_prova_rossa if r is reti.rete_verifica else r for r in reti.RETI_SENZA_TOOL)
    reti.RIORIENTA_NUDGE = FERMO
    # "Apri la risposta con cosa hai corretto" vale per l'autore: il revisore deve scrivere solo i rilievi.
    agent._riaperta = lambda *_: ""


def riepilogo(a: argparse.Namespace, corse: list[dict[str, Any]]) -> None:
    for giro in GIRI:
        voci = []
        for v in corse:
            f = a.out / f"rilettura-{v['corsa']}.{giro}" / "esito.json"
            if f.exists():
                voci.append((v, coppia.leggi(f)))
        if not voci:
            continue
        sbagliate = [x for v, x in voci if v["falliti"]]
        print(f"{giro}: {len(voci)} riletture, non concluse {sum(not x['concluso'] for _, x in voci)}, "
              f"bozze sbagliate con rilievi {sum(bool(x['rilievi']) for x in sbagliate)}/{len(sbagliate)}, "
              f"giuste con rilievi {sum(bool(x['rilievi']) for v, x in voci if not v['falliti'])}/{len(voci) - len(sbagliate)}, "
              f"passi mediana {statistics.median(x['passi'] for _, x in voci):.0f}, "
              f"secondi mediana {statistics.median(x['secondi'] for _, x in voci):.0f}, "
              f"totale {sum(x['secondi'] for _, x in voci) / 60:.0f} min")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--bozze", type=Path, required=True, help="la cartella della prova della coppia")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--solo", nargs="+", help="solo queste corse, per il giro di prova")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.repo, a.out, a.bozze = a.repo.resolve(), a.out.resolve(), a.bozze.resolve()
    sys.path.insert(0, str(a.repo))
    if a.figlio:
        corsa, giro = a.figlio.split("/")
        if giro.startswith("venti"):
            accendi()
        a.radice = a.bozze
        coppia.rileggi(a, corsa, "glimmer")
        return 0
    voci = [v | {"falliti": coppia.INTERE.get(v["corsa"], v["falliti"])} for v in coppia.leggi(a.bozze / "scelta.json")]
    corse = [v for v in voci if v["falliti"]][:coppia.SBAGLIATE] + [v for v in voci if not v["falliti"]][:coppia.GIUSTE]
    corse = [v for v in corse if not a.solo or v["corsa"] in a.solo]
    if a.riepilogo:
        riepilogo(a, corse)
        return 0
    inizio = time.time()
    for v in corse:
        for giro in GIRI:
            d = a.out / f"rilettura-{v['corsa']}.{giro}"
            if not (d / "esito.json").exists():
                shutil.rmtree(d, ignore_errors=True)
                attese = 0
                while not coppia.libero(a.api):
                    attese += 1
                    if attese > 60:
                        raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                    time.sleep(10)
                with tempfile.TemporaryDirectory(prefix="rev20-") as cwd:
                    r = subprocess.run(
                        [sys.executable, str(Path(__file__).resolve()), "--figlio", f"{v['corsa']}/{giro}", "--repo", str(a.repo),
                         "--api", a.api, "--image", a.image, "--bozze", str(a.bozze), "--out", str(d)],
                        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env={**os.environ, "PYTHONUTF8": "1"}, timeout=coppia.base.MAX_SECONDI + 1800)
                if r.returncode or not (d / "esito.json").exists():
                    print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                    continue
            print(f"{time.time() - inizio:6.0f}s  {d.name}", flush=True)
    riepilogo(a, corse)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
