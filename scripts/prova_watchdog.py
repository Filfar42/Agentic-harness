"""Gli avvisi di rilettura e di stallo servono? Corse gemelle dal punto in cui sono scattati.

    python scripts/prova_watchdog.py --dati GLIMMER-CAMPAGNA --image IMMAGINE --out CARTELLA --a-secco
    python scripts/prova_watchdog.py --dati GLIMMER-CAMPAGNA --image IMMAGINE --out CARTELLA \\
        --api http://HOST:8090 --giri 2 [--entro 12:00]

Si riparte da un turno registrato, subito dopo il primo avviso: ``con`` trova l'avviso
nella conversazione, com'e' andata allora; ``senza`` trova la stessa conversazione senza
quell'avviso, e non ne riceve altri dello stesso gruppo fino alla fine.

``--a-secco`` non chiama il modello: rifa' le chiamate registrate e controlla che il modulo
torni identico a quello di allora. Gli altri punti restano fuori, e lo si decide prima di
vedere un risultato. ``--riepilogo`` rilegge gli esiti. Una corsa salvata non si rifa'.
Il protocollo e' docs/esperimenti/WATCHDOG.md.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

os.environ.setdefault("MAX_SECONDI", "1800")
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
import esperimento_difficile as base  # noqa: E402
from ab_affidabilita import libero  # noqa: E402

GRUPPI = {"rilettura": ("rilettura", "ripetizione"), "stallo": ("stallo", "riorienta")}
BRACCI = ("con", "senza")
SECONDA = "Prima di usarlo sul serio vorrei essere sicuro"
# Solo l'harness di oggi: fuori il leggero, l'archivio a 32k, il ragionamento intero e il
# revisore Mistral. Il secondo valore dice se in quel turno la cronologia si riassumeva.
FONTI = {
    "conferma/1-1_*.oggi": True, "conferma/1-1_*.oggi_senza_invito": True,
    "funzioni/distillazione-*.niente": False, "funzioni/distillazione-*.distillato": False,
    "riassunto/riassunto-*.modello": True, "riassunto/riassunto-*.scheda": True,
    "riassunto/riassunto-*.nessuno": False,
}


def leggi(f: Path) -> Any:
    return json.loads(f.read_text(encoding="utf-8"))


def inizio_seconda(messaggi: list[dict[str, Any]]) -> int:
    """Dove comincia la seconda richiesta; 0 se il turno e' il primo."""
    return max((i for i, m in enumerate(messaggi) if m["role"] == "user" and not m.get("hidden")
                and str(m.get("content")).startswith(SECONDA)), default=0)


def primo_avviso(messaggi: list[dict[str, Any]], gruppo: str) -> int | None:
    da = inizio_seconda(messaggi)
    return next((i for i, m in enumerate(messaggi) if i > da and m.get("rete") in GRUPPI[gruppo]), None)


def cronologia(messaggi: list[dict[str, Any]], indice: int, braccio: str) -> list[dict[str, Any]]:
    return messaggi[:indice + (braccio == "con")]


def punti(dati: Path, gruppi: Iterable[str] = GRUPPI) -> list[dict[str, Any]]:
    """Il primo avviso di ogni gruppo in ogni turno. La regola e' questa, nessuna scelta a mano."""
    trovati = []
    for fonte, riassume in FONTI.items():
        for d in sorted(dati.glob(fonte)):
            if not (d / "messaggi.json").exists():
                continue
            messaggi = leggi(d / "messaggi.json")
            for gruppo in gruppi:
                i = primo_avviso(messaggi, gruppo)
                if i is not None:
                    compito, modo = d.name.split("_", 1)[1].split(".") if d.name.startswith("1-1_") \
                        else d.name.split("-", 1)[1].split(".")
                    trovati.append({
                        "nome": f"{gruppo}-{fonte.split('/')[0]}-{compito}-{modo}", "gruppo": gruppo, "compito": compito,
                        "turno": d.relative_to(dati).as_posix(), "indice": i, "riassume": riassume})
    return trovati


def impronta(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""


def modulo_di_allora(d: Path, messaggi: list[dict[str, Any]], indice: int, modulo: str) -> Path:
    """L'ultima copia del modulo salvata prima dell'avviso."""
    passi = max([(m.get("think") or {}).get("passo") or 0 for m in messaggi[inizio_seconda(messaggi):indice]], default=0)
    copie = [c for c in sorted((d / "copie").iterdir()) if int(c.name.split("_passo")[1]) <= passi]
    return copie[-1] / modulo


def chiamate(messaggi: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    return [(c["function"]["name"], json.loads(c["function"]["arguments"]))
            for m in messaggi for c in m.get("tool_calls") or []]


def rimetti(tools: Any, ctx: Any, dati: Path, p: dict[str, Any]) -> None:
    """Rifa' le chiamate registrate: file, piano, comandi e test scritti tornano quelli di allora."""
    messaggi = leggi(dati / p["turno"] / "messaggi.json")
    da = inizio_seconda(messaggi)
    if da:
        # Il primo turno e' gia' nei file di partenza: mancano il piano e di chi sono i test.
        prima = leggi(dati / "conferma" / f"1-1_{p['compito']}.oggi" / "messaggi.json")
        for nome, args in chiamate(prima):
            if nome == "manage_plan":
                tools.dispatch(ctx, nome, args)
    for nome, args in chiamate(messaggi[da:p["indice"]]):
        tools.dispatch(ctx, nome, args)
    if da:
        # Solo adesso: nei turni registrati il secondo turno trovava l'elenco vuoto, e rifare
        # le chiamate con l'elenco pieno cambierebbe che cosa la guardia aveva respinto.
        dati_in_partenza = {f.name for f in (QUI / "compiti_difficili" / p["compito"] / "partenza").iterdir()}
        ctx.authored_tests |= {f.name for f in Path(ctx.workspace).glob("test_*.py")} - dati_in_partenza


def aggancia(dati: Path, p: dict[str, Any], braccio: str, a_secco: Path | None) -> None:
    from core import agent, sandbox, tools
    from core.ciclo import reti

    run_turn, note = agent.run_turn, reti.note_dopo_tool

    @functools.wraps(run_turn)
    def primo(**kw: Any) -> Any:
        agent.run_turn = run_turn
        ctx, modulo = kw["tool_ctx"], controlla.MODULI[p["compito"]]
        d = dati / p["turno"]
        rimetti(tools, ctx, dati, p)
        atteso = impronta(modulo_di_allora(d, leggi(d / "messaggi.json"), p["indice"], modulo))
        uguale = bool(atteso) and impronta(Path(ctx.workspace) / modulo) == atteso
        if a_secco:
            a_secco.write_text(json.dumps(uguale), encoding="utf-8")
            sandbox.stop(Path(ctx.workspace))
            sys.stdout.flush()
            os._exit(0)
        if not uguale:
            raise SystemExit("Il modulo non e' quello di allora: la corsa non vale.")
        yield from run_turn(**{**kw, "compact_history": p["riassume"]})

    agent.run_turn = primo
    if braccio == "senza":
        reti.note_dopo_tool = lambda c: [n for n in note(c) if n.conteggio not in GRUPPI[p["gruppo"]]]


def figlio(a: argparse.Namespace) -> None:
    nome, braccio = a.figlio.split("/")
    p = next(p for p in punti(a.dati) if p["nome"] == nome)
    messaggi = leggi(a.dati / p["turno"] / "messaggi.json")
    if a.a_secco:
        a.out.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(a.repo))
    aggancia(a.dati, p, braccio, a.out if a.a_secco else None)
    partenza = a.dati / "conferma" / f"1-1_{p['compito']}.oggi" / "consegna" if inizio_seconda(messaggi) else None
    dest = a.out.with_suffix(".tmp") if a.a_secco else a.out
    base.turno(a.repo, p["compito"], a.api or "http://127.0.0.1:9", a.image, dest, partenza=partenza,
               cronologia=cronologia(messaggi, p["indice"], braccio))


def misura(d: Path) -> dict[str, Any]:
    t, g = leggi(d / "turno.json"), leggi(d / "giudizio.json")
    falliti = sum(not e["ok"] for e in g)
    return {"falliti": falliti, "casi": len(g), "quota": falliti / len(g), "secondi": t["secondi"], "passi": t["passi"],
            "token": t["output"] or 0, "stato": t["stato"], "solleciti": t["solleciti"]}


def riepilogo(out: Path) -> None:
    for gruppo in GRUPPI:
        coppie = []
        for con in sorted(out.glob(f"*_{gruppo}-*.con")):
            senza = con.with_suffix(".senza")
            if not all((d / f).exists() for d in (con, senza) for f in ("turno.json", "giudizio.json")):
                continue
            x, y = misura(con), misura(senza)
            coppie.append((x, y))
            for b, m in (("con", x), ("senza", y)):
                print(f"{con.stem:48} {b:6} {m['falliti']}/{m['casi']} {m['secondi']:.0f}s {m['passi']} passi "
                      f"{m['token']} token {m['stato']} {m['solleciti']}")
        if coppie:
            print(f"\n{gruppo}: {len(coppie)} coppie; senza avviso meglio {sum(y['quota'] < x['quota'] for x, y in coppie)}, "
                  f"peggio {sum(y['quota'] > x['quota'] for x, y in coppie)}, pari {sum(y['quota'] == x['quota'] for x, y in coppie)}; "
                  f"giusti con {sum(not x['falliti'] for x, _ in coppie)}, senza {sum(not y['falliti'] for _, y in coppie)}; "
                  + ", ".join(f"{k} mediana con {statistics.median(x[k] for x, _ in coppie):.0f}, "
                              f"senza {statistics.median(y[k] for _, y in coppie):.0f}" for k in ("secondi", "passi", "token"))
                  + f"; minuti in tutto con {sum(x['secondi'] for x, _ in coppie) / 60:.0f}, "
                    f"senza {sum(y['secondi'] for _, y in coppie) / 60:.0f}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--dati", type=Path)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--giri", type=int, default=1)
    ap.add_argument("--gruppi", nargs="+", choices=list(GRUPPI), default=["rilettura"])
    ap.add_argument("--entro", default="", metavar="HH:MM", help="dopo quest'ora non comincia un'altra coppia")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--a-secco", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.out = a.out.resolve()
    if a.riepilogo:
        riepilogo(a.out)
        return 0
    if not a.dati or not a.image:
        ap.error("servono --dati e --image")
    a.repo, a.dati = a.repo.resolve(), a.dati.resolve()
    if a.figlio:
        figlio(a)
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    esito = a.out / "a_secco.json"

    def lancia(voce: str, uscita: Path, *altro: str) -> bool:
        with tempfile.TemporaryDirectory(prefix="watchdog-") as cwd:
            r = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--figlio", voce, "--repo", str(a.repo), "--dati", str(a.dati),
                 "--api", a.api, "--image", a.image, "--out", str(uscita), *altro],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=base.MAX_SECONDI + 1200)
        prodotto = uscita if altro else uscita / "turno.json"
        if r.returncode or not prodotto.exists():
            print(f"{voce}: NON VALIDO\n{(r.stderr or r.stdout)[-1500:]}", flush=True)
            return False
        return True

    if a.a_secco:
        validi = {}
        for p in punti(a.dati, a.gruppi):
            f = a.out / "secco" / f"{p['nome']}.json"
            inizio = time.time()
            validi[p["nome"]] = lancia(f"{p['nome']}/con", f, "--a-secco") and leggi(f)
            print(f"{'vale ' if validi[p['nome']] else 'FUORI'} {p['nome']}  ({time.time() - inizio:.0f}s)", flush=True)
        esito.write_text(json.dumps(validi, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if not a.api or not esito.exists():
        ap.error("serve --api, e prima il controllo --a-secco nella stessa cartella --out")
    validi = leggi(esito)
    limite = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + a.entro, "%Y-%m-%d %H:%M")) if a.entro else float("inf")
    for giro in range(1, a.giri + 1):
        for n, p in enumerate(p for p in punti(a.dati, a.gruppi) if validi.get(p["nome"])):
            if time.time() > limite:
                print(f"{giro}_{p['nome']}: oltre le {a.entro}, non comincia", flush=True)
                continue
            # Chi va per primo si alterna: la cache del server aiuta il secondo.
            for braccio in BRACCI if (n + giro) % 2 else BRACCI[::-1]:
                d = a.out / f"{giro}_{p['nome']}.{braccio}"
                if not (d / "turno.json").exists():
                    shutil.rmtree(d, ignore_errors=True)
                    attese = 0
                    while not libero(a.api):
                        attese += 1
                        if attese > 60:
                            raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                        time.sleep(10)
                    if not lancia(f"{p['nome']}/{braccio}", d):
                        continue
                    if leggi(d / "turno.json")["guasto_server"]:
                        print(f"{d.name}: NON VALIDO, guasto del server", flush=True)
                        d.rename(d.with_name(f"guasto-{int(time.time())}-{d.name}"))
                        continue
                if not (d / "giudizio.json").exists():
                    (d / "giudizio.json").write_text(json.dumps(
                        controlla.giudica(p["compito"], d / "consegna", a.image), ensure_ascii=False), encoding="utf-8")
                print(d.name, flush=True)
    riepilogo(a.out)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
