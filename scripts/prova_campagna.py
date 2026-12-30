"""Le prove brevi della campagna Glimmer (docs/esperimenti/CAMPAGNA_GLIMMER.md).

    python scripts/prova_campagna.py PROVA --api http://HOST:8090 --image IMMAGINE --out CARTELLA

``gemello``   da uno stato registrato, subito prima della prima stesura: lo stesso
              passo con e senza il ragionamento gia' fatto.
``revisore``  lo stesso lavoro consegnato, riletto a due livelli di ragionamento.
``stesura``   dalla richiesta alla prima stesura, con livelli e campionamenti diversi.
``conferma``  turni interi, harness di oggi o leggero, con e senza invito a chiudere.
``testi``     turni interi, testi di oggi o corti, con e senza piano (PROMPT_E_PIANO.md).
              ``--base`` e' il braccio della conferma diventato l'harness.

Una richiesta alla volta (il server ha uno slot), ogni corsa in un processo suo,
l'ordine dei bracci si inverte a ogni voce. Una corsa salvata non si rifa'.
``--riepilogo`` rilegge i risultati, ``--a-secco`` controlla gli stati senza modello.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

# Un turno intero ha un'ora, una stesura o una rilettura venti minuti.
os.environ.setdefault("MAX_SECONDI", "3600" if sys.argv[1:2] in (["conferma"], ["testi"]) else "1200")
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
import esperimento_difficile as base  # noqa: E402
import harness_leggero as leggero  # noqa: E402
import testi_corti  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, SENZA, libero  # noqa: E402

LUNGO = {"max_tokens": 98304}
base.BRACCI.update(leggero.BRACCI)
base.BRACCI.update({
    # Come lavora oggi: livello alto, 34.560 token, valori di campionamento in uso.
    "ora": {"regole": False},
    "reso": {"regole": False, "ciclo": {"rendi_pensiero": True}},
    "massimo": {"regole": False, "impostazioni": {"native_think": "max", **LUNGO}},
    "meta": {"regole": False, "impostazioni": {"temperature": 1.0, "top_p": 0.95, "top_k": 64}},
})
PROVE: dict[str, list[str]] = {
    "gemello": ["ora", "reso"], "revisore": ["ora", "alto"], "stesura": ["ora", "massimo", "meta"],
    "conferma": list(leggero.BRACCI), "testi": list(testi_corti.MODI)}
# Turni interi in quattro modi incrociati: (modi, fattori).
INCROCIATE = {"conferma": leggero.FATTORI, "testi": testi_corti.FATTORI}
LIVELLI = {"ora": "", "basso": "low", "alto": "high", "massimo": "max"}
# Lo stesso esame su un altro modello dello stesso server: ``--modello alias``, piu'
# ``--imposta chiave=valore`` per i valori consigliati dalla sua scheda. Passano ai
# processi figli per ambiente, cosi' ``ora`` vuol dire "come oggi, ma con quel modello".
IMPOSTAZIONI.update(json.loads(os.environ.get("CAMPAGNA_IMPOSTAZIONI", "{}")))

# Stati in cui prima della stesura ci sono solo letture e piano, uno per compito
# dove si puo': (raccolta, corsa). Scelti prima di vedere qualunque risultato.
STATI = [
    ("e1", "1_borsa_A"), ("e1", "1_cassa_A"), ("dif", "1_foglio"), ("e1", "1_classifica_A"),
    ("dif", "2_lavori"), ("e1", "1_orari_A"), ("e1", "1_parcheggio_A"), ("dif_mod", "1_foglio"),
    ("e1", "1_permessi_A"), ("e1", "1_agenda_C"), ("dif_mod", "3_lavori"), ("e1", "1_prestito_C"),
    ("e1", "1_versioni_C"), ("dif_base", "1_magazzino"), ("dif", "3_interprete"), ("e1", "1_borsa_C"),
]
# Lavori consegnati: dodici sbagliati, poi quattro giusti per i falsi allarmi.
CONSEGNE = [
    ("dif", "1_difetti"), ("dif", "3_lavori"), ("dif", "1_foglio"), ("dif", "2_regex"),
    ("dif", "3_foglio"), ("dif", "2_sql"), ("dif", "1_interprete"), ("dif_base", "1_csvmini"),
    ("dif_base", "2_formati"), ("dif_base", "1_magazzino"), ("dif", "2_lavori"), ("dif_mod", "3_foglio"),
    ("dif_mod", "2_difetti"), ("dif_mod", "2_lavori"), ("dif_mod", "2_magazzino"), ("dif_mod", "2_formati"),
]
# Per la stesura: compiti con un minimo di margine e una stesura sotto gli 8 minuti al livello di oggi.
COMPITI = ["foglio", "lavori", "regex", "borsa", "versioni", "orari", "agenda", "classifica"]


def compito_di(corsa: str) -> str:
    return next(p for p in corsa.split("_") if p in controlla.MODULI)


def prefisso(messaggi: list[dict[str, Any]], modulo: str) -> list[dict[str, Any]]:
    """Tutto quello che c'era prima del passo che scrive il modulo la prima volta."""
    for i, m in enumerate(messaggi):
        for c in m.get("tool_calls") or []:
            f = c["function"]
            if f["name"] in ("write_file", "edit_file", "edit_files", "script") and modulo in f["arguments"]:
                return messaggi[:i]
    raise SystemExit("il modulo non viene mai scritto")


def rivedi(a: argparse.Namespace, compito: str, consegna: Path, dest: Path) -> None:
    """Il revisore dell'harness su un lavoro consegnato, con il livello del braccio."""
    sys.path.insert(0, str(a.repo))
    from core import agent, prompts, revisore, sandbox, tools
    from core.ciclo.messaggi import build_api_messages
    from core.config import budgets_for
    from server.stato import AppState

    origine = QUI / "compiti_difficili" / compito
    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=a.api, docker_image=a.image)
    dest.mkdir(parents=True, exist_ok=True)
    visti: list[list[dict[str, Any]]] = []

    def gira(**kw: Any) -> Any:
        visti.append(kw["ui_messages"])
        for ev in agent.run_turn(**kw):
            if isinstance(ev, agent.TurnFinished):
                (dest / "telemetria.json").write_text(json.dumps(ev.telemetry, default=str), encoding="utf-8")
            yield ev

    with tempfile.TemporaryDirectory(prefix="riv-") as d:
        ws = Path(d).resolve()
        shutil.copytree(consegna, ws, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".analisi", "__pycache__"))
        state.settings["workspace_dir"] = str(ws)
        schema = [t for t in state.tools_schema() if t["function"]["name"] not in SENZA]
        nomi = [t["function"]["name"] for t in schema]
        ctx = tools.ToolContext(workspace=str(ws), sandbox="docker", docker_image=a.image, sandbox_network=False,
                                timeout_s=60, tool_consentiti=frozenset(nomi))
        file = [p.name for p in sorted(ws.glob("*.py"))
                if not (origine / "partenza" / p.name).is_file()
                or (origine / "partenza" / p.name).read_bytes() != p.read_bytes()]
        testo = revisore.compito((origine / "richiesta.md").read_text(encoding="utf-8"), "", file, [], ["python -m pytest -q"])
        # Come nel turno vero: senza, il revisore avrebbe i limiti di una finestra da 16k
        # e vedrebbe 6.000 caratteri per lettura invece di 44.000.
        ctx.budgets = budgets_for(state.gen_params().num_ctx, 98304)
        inizio = time.perf_counter()
        try:
            esito = revisore.esegui(
                testo, backend=state.backend(), params=state.gen_params(), tools_schema=schema, tool_ctx=ctx,
                env_header=prompts.build_env_header(str(ws), tool_names=nomi, sandbox="docker"), run_turn=gira,
                build_messages=build_api_messages, livello=LIVELLI[a.braccio],
                should_stop=lambda: time.perf_counter() - inizio > base.MAX_SECONDI)
        finally:
            sandbox.stop(ws)
    (dest / "messaggi.json").write_text(json.dumps(visti, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (dest / "turno.json").write_text(json.dumps(
        {"compito": compito, "braccio": a.braccio, "secondi": round(time.perf_counter() - inizio, 1), **esito},
        ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def figlio(a: argparse.Namespace) -> None:
    raccolta, corsa = a.figlio.split("/")
    compito = compito_di(corsa)
    if a.prova == "revisore":
        rivedi(a, compito, a.dati[raccolta] / corsa / "consegna", a.out)
    elif a.prova in ("stesura", *INCROCIATE):
        base.turno(a.repo, compito, a.api, a.image, a.out, braccio=a.braccio, fino_alla_stesura=a.prova == "stesura")
    else:
        m = json.loads((a.dati[raccolta] / corsa / "messaggi.json").read_text(encoding="utf-8"))
        base.turno(a.repo, compito, a.api, a.image, a.out, braccio=a.braccio, fino_alla_stesura=True,
                   cronologia=prefisso(m, controlla.MODULI[compito]))


def voci(a: argparse.Namespace) -> list[str]:
    if a.prova in ("stesura", *INCROCIATE):
        compiti = COMPITI if a.prova == "stesura" else leggero.COMPITI_INTERI
        tutte = [f"{r}/{r}_{c}" for r in range(1, a.rip + 1) for c in compiti]
    else:
        tutte = [f"{r}/{c}" for r, c in (STATI if a.prova == "gemello" else CONSEGNE)]
    return [v for v in tutte if not a.solo or v in a.solo or v.split("/")[1] in a.solo]


def misura(d: Path) -> dict[str, Any]:
    """Quanto e' costata una corsa, dalle chiamate registrate, e quanti casi passa."""
    t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
    chiamate = json.loads((d / "telemetria.json").read_text(encoding="utf-8"))["calls"] \
        if (d / "telemetria.json").exists() else []
    g = json.loads((d / "giudizio.json").read_text(encoding="utf-8")) if (d / "giudizio.json").exists() else []
    uso = [c.get("usage") or {} for c in chiamate]
    return {"secondi": t["secondi"], "passi": t.get("passi"), "stesa": t.get("stesura_s"), "motivo": t.get("motivo"),
            "token": sum(u.get("completion_tokens") or 0 for u in uso),
            "tagliate": sum(u.get("done_reason") == "length" for u in uso),
            "rilettura_s": round(sum(u.get("prompt_eval_ms") or 0 for u in uso) / 1000, 1),
            "ok": sum(e["ok"] for e in g), "casi": len(g), "rilievi": t.get("rilievi"), "concluso": t.get("concluso")}


# Le chiamate che non sono partite perche' il modello ha sbagliato a scriverle. "Tool non
# disponibile" e "inesistente" non hanno un codice, solo la frase di ``core.tools.dispatch``.
RIFIUTI = {"invalid_json", "invalid_arguments", "unknown_tool", "tool_not_allowed"}


def chiamate_di(d: Path) -> dict[str, Any]:
    """I tool usati in una corsa, quante chiamate sono state rifiutate e quante sono finite in errore."""
    m = json.loads((d / "messaggi.json").read_text(encoding="utf-8"))
    nomi = [c["function"]["name"] for x in m for c in x.get("tool_calls") or []]
    rifiutate = errori = 0
    for x in m:
        if x.get("role") != "tool":
            continue
        try:
            esito = json.loads(x.get("content") or "")
        except ValueError:
            continue
        if isinstance(esito, dict) and esito.get("error"):
            no = esito.get("error_code") in RIFIUTI or str(esito["error"]).startswith("Tool '")
            rifiutate, errori = rifiutate + no, errori + (not no)
    return {"nomi": set(nomi), "chiamate": len(nomi), "rifiutate": rifiutate, "errori": errori}


def quota_fallita(x: dict[str, Any]) -> float:
    return 1 - x["ok"] / x["casi"]


def fattori(a: argparse.Namespace) -> None:
    """L'effetto di ogni fattore su tutte le coppie, e i turni che non chiudono da soli."""
    corse = {}
    for v in voci(a):
        for b in [*PROVE[a.prova], *(testi_corti.RISERVA if a.prova == "testi" else ())]:
            d = a.out / f"{v.replace('/', '-')}.{b}"
            if (d / "turno.json").exists():
                x = corse[v, b] = misura(d)
                print(f"{v:18} {b:21} {x['ok']:4}/{x['casi']:<4} {x['secondi'] / 60:5.1f} min  {x['passi']:3} passi  "
                      f"{x['token']:7} token  {x['motivo']}")
    for nome, coppie in INCROCIATE[a.prova].items():
        c = [(corse[v, p], corse[v, q]) for v in voci(a) for p, q in coppie
             if (v, p) in corse and (v, q) in corse and corse[v, p]["casi"] and corse[v, q]["casi"]]
        if not c:
            continue
        r = [(quota_fallita(x), quota_fallita(y)) for x, y in c]
        rapporto = {k: statistics.median(y[k] / x[k] for x, y in c if x[k]) for k in ("secondi", "passi", "token")}
        print(f"\n{nome}: {len(c)} coppie | meglio {sum(q < p for p, q in r)}, peggio {sum(q > p for p, q in r)}, "
              f"pari {sum(q == p for p, q in r)} | pieni {sum(p == 0 for p, _ in r)} -> {sum(q == 0 for _, q in r)} | "
              f"quota fallita {statistics.mean(p for p, _ in r):.3f} -> {statistics.mean(q for _, q in r):.3f} | "
              f"non chiudono da soli {sum(x['motivo'] != 'completed' for x, _ in c)} -> "
              f"{sum(y['motivo'] != 'completed' for _, y in c)} | mediane: tempo {rapporto['secondi']:.2f}, "
              f"passi {rapporto['passi']:.2f}, token {rapporto['token']:.2f}")
    if a.prova == "testi":
        print()
        for b, modo in {**testi_corti.MODI, **testi_corti.RISERVA}.items():
            conti = [chiamate_di(a.out / f"{v.replace('/', '-')}.{b}") for v, c in corse if c == b]
            tutti = [c["nomi"] for c in conti]
            x = [corse[k] for k in corse if k[1] == b]
            if x:
                fatte, no, errori = (sum(c[k] for c in conti) for k in ("chiamate", "rifiutate", "errori"))
                print(f"{b:18} pieni {sum(y['ok'] == y['casi'] > 0 for y in x)}/{len(x)} | chiamate {fatte}, rifiutate per nome o "
                      f"argomenti {no} ({no / max(fatte, 1):.1%}), altri errori dei tool {errori} ({errori / max(fatte, 1):.1%})"
                      + (f" | turni con un piano {sum(testi_corti.PIANO in t for t in tutti)}, "
                         f"con note libere {sum(testi_corti.NOTE in t for t in tutti)}" if modo["piano"] else ""))


def riepilogo(a: argparse.Namespace) -> None:
    if a.prova in INCROCIATE:
        fattori(a)
        return
    bracci = a.bracci or PROVE[a.prova]
    coppie: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {b: [] for b in bracci[1:]}
    for v in voci(a):
        m = {b: misura(d) for b in bracci if ((d := a.out / f"{v.replace('/', '-')}.{b}") / "turno.json").exists()}
        for b, x in m.items():
            punti = f"{x['ok']}/{x['casi']}" if x["casi"] else ("concluso" if x["concluso"] else "NON concluso")
            print(f"{v:24} {b:8} {x['stesa'] or x['secondi']:7.0f}s {x['token']:7} token  rilettura {x['rilettura_s']:5.1f}s "
                  f"tagliate {x['tagliate']}  {punti}" + ("" if x["stesa"] or a.prova == "revisore" else "  SENZA STESURA"))
        for b in coppie:
            if bracci[0] in m and b in m:
                coppie[b].append((m[bracci[0]], m[b]))
    if a.prova == "revisore":
        return
    for b, c in coppie.items():
        validi = [(x, y) for x, y in c if x["stesa"] and y["stesa"] and x["casi"] and y["casi"]]
        if not validi:
            continue
        rossi = [(1 - x["ok"] / x["casi"], 1 - y["ok"] / y["casi"]) for x, y in validi]
        print(f"\n{b} contro {bracci[0]}: {len(validi)} coppie | "
              f"tempo {statistics.median(y['stesa'] / x['stesa'] for x, y in validi):.2f} (mediana dei rapporti), "
              f"token {statistics.median(y['token'] / x['token'] for x, y in validi):.2f} | casi falliti: "
              f"meglio {sum(q < p for p, q in rossi)}, peggio {sum(q > p for p, q in rossi)}, pari {sum(q == p for p, q in rossi)}; "
              f"quota media {statistics.mean(p for p, _ in rossi):.3f} -> {statistics.mean(q for _, q in rossi):.3f} | "
              f"pieni {sum(p == 0 for p, _ in rossi)} -> {sum(q == 0 for _, q in rossi)}")


def testi_a_secco(a: argparse.Namespace) -> None:
    """Quello che partirebbe in ogni modo, senza modello: pesi, strumenti e residui."""
    sys.path.insert(0, str(a.repo))
    from core.ciclo import profilo
    from core.textutils import estimate_tokens
    from server.stato import AppState

    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, workspace_dir=tempfile.gettempdir())
    for nome in PROVE["testi"]:
        b = base.BRACCI[nome]
        schema = [t for t in state.tools_schema() if t["function"]["name"] not in b["senza"]]
        if b.get("su_misura"):
            schema = leggero.su_misura(schema, [{"role": "user", "content": ""}])
        schema = testi_corti.schemi(schema, **b["testi"])
        prompt = profilo.prompt_per_watchdog(state.system_prompt(), False)
        if b.get("ricontrollo"):
            prompt = leggero.con_ricontrollo(prompt)
        prompt = testi_corti.prompt(prompt, **b["testi"])
        parti = json.dumps(schema, ensure_ascii=False)
        print(f"{nome:18} prompt {estimate_tokens(prompt):5} token, {len(schema):2} strumenti {estimate_tokens(parti):5} token | "
              f"parla di piano: prompt {testi_corti.PIANO in prompt}, strumenti {testi_corti.PIANO in parti}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prova", choices=list(PROVE))
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dati", nargs="+", default=[], metavar="NOME=CARTELLA", help="le raccolte di corse registrate")
    ap.add_argument("--solo", nargs="+")
    ap.add_argument("--base", choices=list(leggero.BRACCI), help="solo per testi: il modo della conferma da cui si parte")
    ap.add_argument("--bracci", nargs="+")
    ap.add_argument("--rip", type=int, default=1)
    ap.add_argument("--modello", default="", help="alias di un altro modello sullo stesso server")
    ap.add_argument("--imposta", nargs="+", default=[], metavar="CHIAVE=VALORE", help="impostazioni per quel modello")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--a-secco", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--braccio", help=argparse.SUPPRESS)
    a = ap.parse_args()
    raccolte = a.dati
    a.dati = {n: Path(c) for n, c in (x.split("=", 1) for x in raccolte)}
    a.repo, a.out = a.repo.resolve(), a.out.resolve()
    if a.prova == "testi" and not a.riepilogo:
        if not a.base:
            ap.error("testi vuole --base: il modo della conferma diventato l'harness")
        base.BRACCI.update(testi_corti.bracci(leggero.BRACCI[a.base]))
    if a.figlio:
        figlio(a)
        return 0
    altre = dict(x.split("=", 1) for x in a.imposta)
    altre = {k: json.loads(v) if v[:1] in "-0123456789tf" else v for k, v in altre.items()}
    if a.modello:
        altre["model_name"] = a.modello
    if altre:
        os.environ["CAMPAGNA_IMPOSTAZIONI"] = json.dumps(altre)
    if a.riepilogo:
        riepilogo(a)
        return 0
    if a.a_secco and a.prova == "testi":
        testi_a_secco(a)
        return 0
    if a.a_secco:
        for v in voci(a):
            raccolta, corsa = v.split("/")
            if a.prova == "gemello":
                m = json.loads((a.dati[raccolta] / corsa / "messaggi.json").read_text(encoding="utf-8"))
                p = prefisso(m, controlla.MODULI[compito_di(corsa)])
                print(v, len(p), "messaggi:", [c["function"]["name"] for x in p for c in x.get("tool_calls") or []])
            elif a.prova == "revisore":
                print(v, (a.dati[raccolta] / corsa / "consegna" / controlla.MODULI[compito_di(corsa)]).is_file())
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    giudizi = ThreadPoolExecutor(1)

    def giudica(d: Path, compito: str) -> None:
        f = d / "giudizio.json"
        if a.prova != "revisore" and not f.exists():
            f.write_text(json.dumps(controlla.giudica(compito, d / "consegna", a.image), ensure_ascii=False), encoding="utf-8")

    inizio = time.time()
    for n, v in enumerate(voci(a)):
        bracci = a.bracci or PROVE[a.prova]
        for b in leggero.ruota(bracci, n) if a.prova in INCROCIATE else bracci if n % 2 == 0 else bracci[::-1]:
            d = a.out / f"{v.replace('/', '-')}.{b}"
            if not (d / "turno.json").exists():
                shutil.rmtree(d, ignore_errors=True)
                attese = 0
                while not libero(a.api):
                    attese += 1
                    if attese > 60:
                        raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                    time.sleep(10)
                with tempfile.TemporaryDirectory(prefix="campagna-") as cwd:
                    r = subprocess.run(
                        [sys.executable, str(Path(__file__).resolve()), a.prova, "--figlio", v, "--braccio", b, "--repo", str(a.repo),
                         "--api", a.api, "--image", a.image, "--out", str(d), *(["--base", a.base] if a.base else []), *(["--dati", *raccolte] if raccolte else [])],
                        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env={**os.environ, "PYTHONUTF8": "1"}, timeout=base.MAX_SECONDI + 900)
                if r.returncode or not (d / "turno.json").exists():
                    print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                    continue
            giudizi.submit(giudica, d, compito_di(v.split("/")[1]))
            print(f"{time.time() - inizio:6.0f}s  {d.name}", flush=True)
    giudizi.shutdown()
    riepilogo(a)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
