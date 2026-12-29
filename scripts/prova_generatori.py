"""Glimmer sa scrivere il generatore del confronto automatico? (``core/ciclo/confronto.py``)

Circa un'ora di modello, prima di spenderne diciotto in una misura. Nessun turno:
si chiedono solo le due letture (programma di riferimento e generatore), tre volte
per compito, e ogni confronto ottenuto si gioca su consegne di cui il giudice ha
gia' detto l'esito.

Regola fissata il 28/12/2026, prima di qualunque risposta del modello. Un
generatore e' **buono** se
  * sulla soluzione di riferimento non trova differenze (niente falsi allarmi);
  * trova differenze in almeno meta' delle consegne con risultati sbagliati.
Un compito passa con almeno 2 generatori buoni su 3. Vale la pena misurare se
passano almeno 4 compiti su 5; con 2 o meno no; con 3 si guarda perche'.

Le consegne sbagliate solo per lentezza non contano: il confronto non misura il tempo.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI.parent), str(QUI), str(QUI / "compiti_difficili")]

import controlla  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI  # noqa: E402

from core import sandbox  # noqa: E402
from core.ciclo import confronto, regole  # noqa: E402

COMPITI = ("csvmini", "formati", "sql", "regex", "interprete")


def consegne(compito: str, cartelle: list[Path]) -> list[tuple[str, str, bool]]:
    """``(nome, codice, sbagliata)``: la soluzione di riferimento e i turni registrati."""
    modulo = controlla.MODULI[compito]
    trovate = [("riferimento", (QUI / "compiti_difficili" / compito / "riferimento.py").read_text(encoding="utf-8"),
                False)]
    for c in cartelle:
        for d in sorted(c.glob(f"[0-9]_{compito}")):
            if not (d / "giudizio.json").is_file() or not (d / "consegna" / modulo).is_file():
                continue
            rossi = [e for e in json.loads((d / "giudizio.json").read_text(encoding="utf-8")) if not e["ok"]]
            if rossi and all(e["categoria"] == "prestazioni" for e in rossi):
                continue
            trovate.append((f"{c.name}/{d.name}", (d / "consegna" / modulo).read_text(encoding="utf-8"), bool(rossi)))
    return trovate


def prova(compito: str, dest: Path, stato: Any, immagine: str, cartelle: list[Path]) -> dict[str, Any]:
    richiesta = (QUI / "compiti_difficili" / compito / "richiesta.md").read_text(encoding="utf-8")
    modulo, inizio = controlla.MODULI[compito], time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="gen-") as d:
        ws = Path(d).resolve()

        def lancia(comando: str, secondi: int = 100) -> sandbox.CommandResult:
            return sandbox.run(comando, ws, timeout_s=secondi, image=immagine, network=False)

        traccia: list[dict[str, Any]] = []      # serve a capire i rifiuti, non a giudicare

        def scrivi(testo: str) -> None:
            traccia.append({"script": testo})
            (ws / ".analisi").mkdir(exist_ok=True)
            (ws / confronto.FILE).write_text(testo, encoding="utf-8", newline="\n")

        def esegui(argomenti: str) -> tuple[int, str]:
            try:
                r = lancia(f"python3 {confronto.FILE} {argomenti}")
            except sandbox.SandboxError as e:
                # Nel turno vero l'harness lascia perdere il confronto: qui vale "nessun esito".
                traccia.append({"argomenti": argomenti, "guasto": str(e)})
                return 1, ""
            traccia.append({"argomenti": argomenti, "codice": r.returncode,
                            "stdout": r.stdout[-1500:], "stderr": r.stderr[-1500:]})
            return r.returncode, f"{r.stdout}\n{r.stderr}"

        chiedi = confronto.service_text

        def chiedi_e_segna(*args: Any, **k: Any) -> str:
            testo = chiedi(*args, **k)
            traccia.append({"domanda": args[1][-1]["content"][-1500:], "risposta": testo})
            return testo

        confronto.service_text = chiedi_e_segna
        try:
            tutte = consegne(compito, cartelle)
            (ws / modulo).write_text(tutte[0][1], encoding="utf-8", newline="\n")
            rif = regole.trova_riferimento(richiesta, backend=stato.backend(), params=stato.gen_params(),
                                           disponibile=lambda c: lancia(c, 20).returncode == 0)
            esito: dict[str, Any] = {"compito": compito, "riferimento": rif and [rif.tipo, rif.nome],
                                     "usabile": False, "giochi": []}
            if rif is not None:
                c = confronto.prepara(richiesta, rif, {modulo: tutte[0][1]}, backend=stato.backend(),
                                      params=stato.gen_params(), scrivi=scrivi, esegui=esegui)
                esito["secondi_modello"] = round(time.perf_counter() - inizio)
                if c is not None:
                    esito.update(usabile=True, mancano=c.mancano, script=c.script)
                    for nome, codice, sbagliata in tutte:
                        (ws / modulo).write_text(codice, encoding="utf-8", newline="\n")
                        g = confronto.gioca(c, scrivi=scrivi, esegui=esegui) or {}
                        esito["giochi"].append({"nome": nome, "sbagliata": sbagliata, **g})
        finally:
            confronto.service_text = chiedi
            sandbox.stop(ws)
    esito["traccia"] = traccia
    g = esito["giochi"]
    male = [x for x in g if x["sbagliata"]]
    esito["trovate"] = [sum(bool(x.get("diversi")) for x in male), len(male)]
    esito["buono"] = bool(g and g[0].get("diversi") == 0 and male and esito["trovate"][0] * 2 >= len(male))
    dest.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return esito


def riassunto(out: Path, compiti: list[str]) -> str:
    righe, passati = [], 0
    for compito in compiti:
        esiti = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob(f"*_{compito}.json"))]
        buoni = sum(e["buono"] for e in esiti)
        passati += buoni >= 2
        righe.append(f"{compito:11} buoni {buoni}/{len(esiti)}")
    return "\n".join([*righe, f"FINE compiti passati {passati}/{len(compiti)}"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--consegne", type=Path, nargs="+", required=True)
    ap.add_argument("--compiti", nargs="+", default=list(COMPITI))
    ap.add_argument("--rip", type=int, default=3)
    a = ap.parse_args()
    from server.stato import AppState

    stato = AppState()
    stato.memories = []
    stato.settings.update(IMPOSTAZIONI, api_base=a.api, docker_image=a.image)
    a.out.mkdir(parents=True, exist_ok=True)
    for rip in range(1, a.rip + 1):
        for compito in a.compiti:
            dest = a.out / f"{rip}_{compito}.json"
            if dest.exists():
                continue
            e = prova(compito, dest, stato, a.image, a.consegne)
            corretto = next((x.get("diversi") for x in e["giochi"] if x["nome"] == "riferimento"), None)
            print(f"{rip}_{compito:11} {'BUONO' if e['buono'] else 'no'} rif={e['riferimento']} usabile={e['usabile']} "
                  f"falsi={corretto} trovate={e['trovate']} s={e.get('secondi_modello')} "
                  f"mancano={e.get('mancano', [])[:8]}", flush=True)
    print(riassunto(a.out, a.compiti))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
