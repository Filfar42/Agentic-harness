"""Glimmer scrive, Mistral rivede: stessa bozza, revisore diverso, corregge sempre Glimmer.

    python scripts/prova_coppia.py --api http://HOST:8090 --image IMMAGINE \\
        --conferma CARTELLA_DELLA_CONFERMA --out CARTELLA

Ogni turno della conferma ha un punto preciso in cui l'harness ha chiamato il revisore.
Da li' si riparte: la bozza di allora si rilegge con Glimmer (come oggi) e con Mistral,
e i rilievi tornano a Glimmer con le parole dell'harness. Quattro passaggi:

``scelta``      giudica le 48 bozze e prende le prime sbagliate e le prime giuste (senza modelli);
``bozza``       rifa' le chiamate registrate e salva la cartella com'era (senza modelli);
``rilettura``   il revisore dell'harness sulla bozza: prima tutte quelle di Mistral, poi Glimmer;
``correzione``  Glimmer riprende la sua conversazione con i rilievi. Senza rilievi vale la bozza.

Il protocollo e' docs/esperimenti/PROVA_COPPIA.md. Una richiesta alla volta, ogni corsa in un
processo suo, una corsa salvata non si rifa'. ``--fino`` si ferma a un passaggio, ``--riepilogo``
rilegge i risultati.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import shutil
import statistics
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
import esperimento_difficile as base  # noqa: E402
import harness_leggero as leggero  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, libero  # noqa: E402

PASSAGGI = ("scelta", "bozza", "rilettura", "correzione")
# Le stesse impostazioni dell'esame del 29/12 e della prova 5: Glimmer come oggi, Mistral con i
# valori della sua scheda. Il ragionamento e' quello che l'harness da' al revisore.
REVISORI: dict[str, dict[str, Any]] = {
    "mistral": {"model_name": "Mistral-5-Nano", "temperature": 1.0, "top_p": 1.0, "top_k": 0, "num_ctx": 131072},
    "glimmer": {},
}
SBAGLIATE, GIUSTE = 20, 10
# La scelta giudicava le copie dell'harness, che non contengono i test scritti da Glimmer: in
# ``difetti`` mancavano i venti casi su quei test. Valori rigiudicati sulla cartella intera il
# 1 gennaio 2027. Quali bozze si provano non cambia.
INTERE = {"1-1_difetti.oggi": 25, "1-1_difetti.oggi_senza_invito": 4, "1-1_difetti.leggero": 19,
          "1-1_difetti.leggero_senza_invito": 2}


def leggi(f: Path) -> Any:
    return json.loads(f.read_text(encoding="utf-8"))


def scrivi(f: Path, dati: Any) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dati, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def compito_di(corsa: str) -> str:
    return corsa.split("_", 1)[1].split(".")[0]


def punto(d: Path) -> dict[str, Any]:
    """Dove l'harness ha chiamato il revisore: fin dove arriva la conversazione e che bozza c'era."""
    eventi = [json.loads(r) for r in (d / "eventi.jsonl").read_text(encoding="utf-8").split("\n") if r]
    messaggi = leggi(d / "messaggi.json")
    i = next(i for i, e in enumerate(eventi) if e["tipo"] == "tool" and e["nome"] == "revisore")
    prima = [e for e in eventi[:i] if e["tipo"] == "tool" and not (e.get("args") or {}).get("notifica")]
    risultati = [j for j, m in enumerate(messaggi) if m.get("role") == "tool"]
    fine = risultati[len(prima) - 1]
    if messaggi[fine].get("name") != prima[-1]["nome"]:
        raise SystemExit(f"{d.name}: eventi e messaggi non combaciano")
    # Il revisore parte a piano chiuso, oppure su una risposta gia' scritta: quella sta nello
    # stesso passo e nella conversazione viene prima dei rilievi.
    dopo = next((e for e in eventi[i:] if e["tipo"] == "risposta"), {})
    detta = dopo.get("passo") == eventi[i]["passo"]
    return {"messaggi": messaggi[:fine + 1], "risposta": messaggi[fine + 1] if detta else None,
            "file": eventi[i]["args"]["file"], "secondi": eventi[i]["t"] - eventi[i]["s"],
            "copia": d / "copie" / [e["nome"] for e in eventi[:i] if e["tipo"] == "copia"][-1]}


def scegli(a: argparse.Namespace) -> list[dict[str, Any]]:
    """Le bozze in prova: la regola e' scritta nel protocollo, qui non c'e' scelta a mano."""
    f = a.out / "scelta.json"
    if not f.exists():
        voci = []
        for braccio in leggero.BRACCI:
            for c in leggero.COMPITI_INTERI:
                corsa = f"1-1_{c}.{braccio}"
                g = controlla.giudica(c, punto(a.conferma / corsa)["copia"], a.image)
                voci.append({"corsa": corsa, "falliti": sum(not e["ok"] for e in g), "casi": len(g),
                             "quali": [f"{e['categoria']}/{e['nome']}" for e in g if not e["ok"]]})
                print(f"{corsa:34} {voci[-1]['falliti']}/{len(g)}", flush=True)
        scrivi(f, voci)
    voci = [v | {"falliti": INTERE.get(v["corsa"], v["falliti"])} for v in leggi(f)]
    return [v for v in voci if v["falliti"]][:SBAGLIATE] + [v for v in voci if not v["falliti"]][:GIUSTE]


def contesto(a: argparse.Namespace, ws: Path, **altro: Any) -> tuple[Any, Any, list[dict[str, Any]], list[str]]:
    """Stato, contesto dei tool e schema, come li prepara ``esperimento_difficile.turno``."""
    from core import tools
    from core.config import budgets_for
    from server.stato import AppState

    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=a.api, docker_image=a.image, workspace_dir=str(ws))
    schema = [t for t in state.tools_schema() if t["function"]["name"] not in leggero.SENZA_CONFERMA]
    nomi = [t["function"]["name"] for t in schema]
    ctx = tools.ToolContext(workspace=str(ws), sandbox="docker", docker_image=a.image, sandbox_network=False,
                            timeout_s=60, tool_consentiti=frozenset(nomi), **altro)
    ctx.budgets = budgets_for(state.gen_params().num_ctx if a.api else 131072, 98304)
    return state, ctx, schema, nomi


def rifai_bozza(a: argparse.Namespace, corsa: str) -> None:
    """La cartella com'era quando e' partito il revisore, e quello che l'harness gli avrebbe detto."""
    from core import sandbox, tools
    from core.ciclo import profilo
    from core.strumenti import attesa
    from core.verifiche import VERDE, RegistroVerifiche

    compito, p = compito_di(corsa), punto(a.conferma / corsa)
    origine = QUI / "compiti_difficili" / compito
    with tempfile.TemporaryDirectory(prefix="boz-") as d:
        ws = Path(d).resolve()
        shutil.copytree(origine / "partenza", ws, dirs_exist_ok=True)
        _, ctx, _, _ = contesto(a, ws, soglia_background_s=attesa.SOGLIA_S)
        registro = RegistroVerifiche(filtro=profilo.misura_il_progetto)
        try:
            for m in p["messaggi"]:
                for c in m.get("tool_calls") or []:
                    tools.dispatch(ctx, c["function"]["name"], json.loads(c["function"]["arguments"]))
                    for in_corso in attesa.in_corso(ctx):
                        attesa.aspetta(in_corso, 120)
                if m.get("role") == "tool":
                    registro.record(str(m.get("name")), str(m.get("content")))
        finally:
            sandbox.stop(ws)
        modulo = controlla.MODULI[compito]
        uguale = (ws / modulo).is_file() and (ws / modulo).read_bytes() == (p["copia"] / modulo).read_bytes()
        if not uguale:
            shutil.copy(p["copia"] / modulo, ws / modulo)
        shutil.copytree(ws, a.out / "ws", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".git", ".pytest_cache", ".ruff_cache"))
        scrivi(a.out / "stato.json", {
            "file": p["file"], "mancanti": [f for f in p["file"] if not (ws / f).is_file()], "modulo_uguale": uguale,
            "fatto_quando": str((getattr(ctx.plan, "contratto", {}) or {}).get("fatto_quando") or ""),
            "simboli": sorted(ctx.new_symbols), "verdi": [v.comando for v in registro.verifiche.values() if v.stato == VERDE],
            "conosciuti": sorted(ctx.known_files), "secondi": round(p["secondi"], 1)})


def rileggi(a: argparse.Namespace, corsa: str, chi: str) -> None:
    """Il revisore dell'harness sulla bozza, con il modello di ``chi``."""
    from core import agent, prompts, revisore, sandbox
    from core.ciclo.messaggi import build_api_messages

    IMPOSTAZIONI.update(REVISORI[chi])
    bozza, visti = a.radice / f"bozza-{corsa}", []
    s = leggi(bozza / "stato.json")
    a.out.mkdir(parents=True, exist_ok=True)

    def gira(**kw: Any) -> Any:
        visti.append(kw["ui_messages"])
        for ev in agent.run_turn(**kw):
            if isinstance(ev, agent.TurnFinished):
                scrivi(a.out / "telemetria.json", ev.telemetry)
            yield ev

    with tempfile.TemporaryDirectory(prefix="ril-") as d:
        ws = Path(d).resolve()
        shutil.copytree(bozza / "ws", ws, dirs_exist_ok=True)
        state, ctx, schema, nomi = contesto(a, ws)
        ctx.known_files |= set(s["conosciuti"])
        richiesta = (QUI / "compiti_difficili" / compito_di(corsa) / "richiesta.md").read_text(encoding="utf-8")
        inizio = time.perf_counter()
        try:
            esito = revisore.esegui(
                revisore.compito(richiesta, s["fatto_quando"], s["file"], s["simboli"], s["verdi"]),
                backend=state.backend(), params=state.gen_params(), tools_schema=schema, tool_ctx=ctx,
                env_header=prompts.build_env_header(str(ws), tool_names=nomi, sandbox="docker"), run_turn=gira,
                build_messages=build_api_messages, should_stop=lambda: time.perf_counter() - inizio > base.MAX_SECONDI)
            secondi = round(time.perf_counter() - inizio, 1)
        finally:
            sandbox.stop(ws)
        if base._DEL_SERVER.match(str(esito.get("motivo") or "")):
            raise SystemExit(f"Guasto del server, la rilettura si rifa': {esito['motivo'][:300]}")
        shutil.copytree(ws, a.out / "ws", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".git", ".pytest_cache", ".ruff_cache"))
    scrivi(a.out / "messaggi.json", visti)
    scrivi(a.out / "esito.json", {"secondi": secondi, "modello": state.settings["model_name"], **esito})


def ripresa(p: dict[str, Any], rilievi: str) -> list[dict[str, Any]]:
    """La conversazione di allora con i rilievi in fondo, con le parole dell'harness."""
    from core import prompts

    nota = prompts.REVISIONE_NOTA.format(rilievi=rilievi)
    if p["risposta"]:
        return [*p["messaggi"], p["risposta"],
                {"role": "user", "hidden": True, "rete": "revisione", "content": nota + prompts.RIAPERTA_SUFFISSO}]
    return [*p["messaggi"], {"role": "user", "hidden": True, "rete": "controlli_chiusura",
                             "content": prompts.CONTROLLI_CHIUSURA_NOTA.format(voci=nota)}]


def correggi(a: argparse.Namespace, corsa: str, chi: str) -> None:
    """Glimmer riprende dalla cartella lasciata dal revisore. Della conversazione si rifa' solo il piano."""
    from core import agent, tools

    rilettura = a.radice / f"rilettura-{corsa}.{chi}"
    conosciuti = set(leggi(a.radice / f"bozza-{corsa}" / "stato.json")["conosciuti"])
    dispatch, run_turn = tools.dispatch, agent.run_turn

    @functools.wraps(run_turn)
    def primo(**kw: Any) -> Any:
        tools.dispatch, agent.run_turn = dispatch, run_turn
        kw["tool_ctx"].known_files |= conosciuti
        kw["tool_ctx"].punti_chiusi.clear()
        yield from run_turn(**kw)

    tools.dispatch = lambda ctx, nome, args: dispatch(ctx, nome, args) if nome == "manage_plan" else ""
    agent.run_turn = primo
    # Il revisore ha gia' parlato, e le sue prove in .analisi/ devono restare leggibili.
    base.BRACCI["prova"] = {**leggero.BRACCI["oggi"], "ciclo": {"revisore": False, "initialize_workspace": False}}
    base.turno(a.repo, compito_di(corsa), a.api, a.image, a.out, braccio="prova", partenza=rilettura / "ws",
               cronologia=ripresa(punto(a.conferma / corsa), leggi(rilettura / "esito.json")["rilievi"]))


def figlio(a: argparse.Namespace) -> None:
    passaggio, corsa, chi = a.figlio.split("/")
    a.radice = a.out.parent
    if passaggio == "bozza":
        rifai_bozza(a, corsa)
    elif passaggio == "rilettura":
        rileggi(a, corsa, chi)
    else:
        correggi(a, corsa, chi)


def esito(a: argparse.Namespace, v: dict[str, Any], chi: str) -> dict[str, Any] | None:
    """Com'e' finita la bozza con quel revisore. Senza rilievi non corregge nessuno e vale la bozza."""
    r = a.out / f"rilettura-{v['corsa']}.{chi}" / "esito.json"
    if not r.exists():
        return None
    x = leggi(r)
    y = {"falliti": v["falliti"], "casi": v["casi"], "rilettura": x["secondi"], "correzione": 0.0, "passi": 0,
         "detto": "rilievi" if x["rilievi"] else "niente" if x["concluso"] else "non concluso", "motivo": ""}
    if x["rilievi"]:
        d = a.out / f"correzione-{v['corsa']}.{chi}"
        if not (d / "giudizio.json").exists():
            return None
        g, t = leggi(d / "giudizio.json"), leggi(d / "turno.json")
        y |= {"falliti": sum(not e["ok"] for e in g), "casi": len(g), "correzione": t["secondi"], "passi": t["passi"],
              "motivo": t["motivo"]}
    return y


def riepilogo(a: argparse.Namespace) -> None:
    righe = []
    for v in scegli(a):
        x = {chi: esito(a, v, chi) for chi in REVISORI}
        print(f"{v['corsa']:34} bozza {v['falliti']:3}/{v['casi']:<4} " + "  ".join(
            f"{chi} {y['falliti']:3} ({y['detto']}, {y['rilettura']:.0f}+{y['correzione']:.0f}s, {y['passi']} passi) {y['motivo']}"
            if y else f"{chi} manca" for chi, y in x.items()))
        if all(x.values()):
            righe.append((v, x["glimmer"], x["mistral"]))
    if not righe:
        return

    def conta(nome: str, coppie: list[tuple[dict[str, Any], dict[str, Any]]]) -> None:
        q = [(p["falliti"] / p["casi"], d["falliti"] / d["casi"]) for p, d in coppie]
        print(f"{nome}: {len(q)} coppie, meglio {sum(d < p for p, d in q)}, peggio {sum(d > p for p, d in q)}, "
              f"pari {sum(d == p for p, d in q)}; lavori giusti {sum(p == 0 for p, _ in q)} -> {sum(d == 0 for _, d in q)}; "
              f"giusti rovinati {sum(p == 0 < d for p, d in q)}")

    print()
    conta("dalla bozza a Glimmer revisore", [(v, g) for v, g, _ in righe])
    conta("dalla bozza a Mistral revisore", [(v, m) for v, _, m in righe])
    conta("da Glimmer a Mistral revisore ", [(g, m) for _, g, m in righe])
    for i, chi in ((1, "glimmer"), (2, "mistral")):
        piu = [r[i]["rilettura"] + r[i]["correzione"] for r in righe]
        print(f"{chi}: rilettura e correzione, mediana {statistics.median(piu):.0f}s, totale {sum(piu) / 60:.0f} min")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--conferma", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fino", choices=PASSAGGI, default=PASSAGGI[-1])
    ap.add_argument("--solo", nargs="+", help="solo queste corse, per il giro di prova")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.repo, a.out, a.conferma = a.repo.resolve(), a.out.resolve(), a.conferma.resolve()
    base.BRACCI.update(leggero.BRACCI)
    sys.path.insert(0, str(a.repo))
    if a.figlio:
        figlio(a)
        return 0
    if a.riepilogo:
        riepilogo(a)
        return 0
    inizio, fino = time.time(), PASSAGGI.index(a.fino)
    corse = [v["corsa"] for v in scegli(a) if not a.solo or v["corsa"] in a.solo]

    def lancia(passaggio: str, corsa: str, chi: str = "") -> bool:
        d = a.out / f"{passaggio}-{corsa}{'.' + chi if chi else ''}"
        prodotto = d / {"bozza": "stato.json", "rilettura": "esito.json", "correzione": "turno.json"}[passaggio]
        if not prodotto.exists():
            shutil.rmtree(d, ignore_errors=True)
            attese = 0
            while passaggio != "bozza" and not libero(a.api):
                attese += 1
                if attese > 60:
                    raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                time.sleep(10)
            with tempfile.TemporaryDirectory(prefix="coppia-") as cwd:
                r = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), "--figlio", f"{passaggio}/{corsa}/{chi}", "--repo", str(a.repo),
                     "--api", a.api, "--image", a.image, "--conferma", str(a.conferma), "--out", str(d)],
                    cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                    env={**os.environ, "PYTHONUTF8": "1"}, timeout=base.MAX_SECONDI + 1800)
            if r.returncode or not prodotto.exists():
                print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                return False
            if passaggio == "correzione" and leggi(prodotto)["guasto_server"]:
                print(f"{d.name}: NON VALIDO, guasto del server", flush=True)
                d.rename(d.with_name(f"guasto-{int(time.time())}-{d.name}"))
                return False
        print(f"{time.time() - inizio:6.0f}s  {d.name}", flush=True)
        return True

    if fino >= 1:
        corse = [c for c in corse if lancia("bozza", c)]
    if fino >= 2:
        # Un cambio di modello solo: prima tutte le riletture di Mistral, poi Glimmer fino alla fine.
        for chi in REVISORI:
            for c in corse:
                lancia("rilettura", c, chi)
    if fino >= 3:
        for n, c in enumerate(corse):
            for chi in leggero.ruota(list(REVISORI), n):
                r = a.out / f"rilettura-{c}.{chi}" / "esito.json"
                if r.exists() and leggi(r)["rilievi"] and lancia("correzione", c, chi):
                    d = a.out / f"correzione-{c}.{chi}"
                    if not (d / "giudizio.json").exists():
                        scrivi(d / "giudizio.json", controlla.giudica(compito_di(c), d / "consegna", a.image))
        riepilogo(a)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
