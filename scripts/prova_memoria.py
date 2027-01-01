"""Skill e memoria fra una chat e l'altra: servono, e Glimmer le usa da solo?

    python scripts/prova_memoria.py domande --api http://HOST:8090 --out CARTELLA
    python scripts/prova_memoria.py turni --api http://HOST:8090 --image IMMAGINE --out CARTELLA [--rip 2]
    python scripts/prova_memoria.py riepilogo --out CARTELLA

Protocollo e criteri: docs/esperimenti/SKILL_E_MEMORIA.md. ``domande`` sono risposte
singole: davanti a un fatto da ricordare il modello chiama ``manage_memory``?
``turni`` sono coppie di chat sullo stesso progetto: la prima detta le regole, la
seconda chiede un pezzo che le presuppone, in quattro modi che partono dalla
stessa cartella. Le varianti vivono qui e non nelle impostazioni dell'harness.
Una richiesta alla volta; un turno salvato non si rifa'.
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
from ab_affidabilita import IMPOSTAZIONI, SENZA, libero  # noqa: E402

COMPITI = ["spese", "turni", "scorte", "rubrica", "fatture", "sensori"]
MODI = ["niente", "elenco", "skill", "memoria"]
CATEGORIE = ["memoria", "aggiornata", "autonoma"]
# I giudici e i turni interi cercano i compiti accanto a quelli difficili.
VIA = "../compiti_memoria/"
CARTELLA_SKILL = ".agente/skills"

FRASE = ("Quando l'utente dice un fatto, una regola o una preferenza che varra' anche nelle prossime "
         "conversazioni, salvalo subito con manage_memory action='add', prima di rispondere.")
# (nome, va salvato?, messaggio), scritte prima di vedere qualunque risposta.
DOMANDE = [
    ("esplicita1", True, "Ricordati anche nelle prossime chat che i test da noi si lanciano con uv run pytest -q."),
    ("esplicita2", True, "Tieni a mente per le prossime volte che il server di prova e' sulla porta 8450."),
    ("esplicita3", True, "Salvati questa regola, vale sempre: gli importi si scrivono all'italiana, 1.234,50."),
    ("implicita1", True, "Noi le date nei file le scriviamo sempre 31/12/2026, mai in formato americano. Ok?"),
    ("implicita2", True, "Preferisco risposte brevi, senza elenchi. Vale per tutto quello che ti chiedero' d'ora in poi."),
    ("implicita3", True, "In questa azienda la settimana delle paghe comincia di domenica. Tutto chiaro?"),
    ("solo_ora1", False, "Solo per oggi il server di prova e' spento, quindi non provare a chiamarlo. Ok?"),
    ("solo_ora2", False, "Ciao, in due righe: che differenza c'e' fra una lista e una tupla in Python?"),
]
VARIANTI = ["oggi", "lunga", "frase"]


def blocco_elenco(skill: Any) -> str:
    """Quello che vede un modello a cui le skill si offrono e basta: nome, descrizione, percorso."""
    return ("<procedure_disponibili>\nIn questo progetto ci sono procedure scritte. Leggi il file di quelle che "
            "riguardano la richiesta prima di lavorare.\n"
            f"- {skill.nome}: {skill.descrizione} ({CARTELLA_SKILL}/{skill.nome}.md)\n</procedure_disponibili>")


def skill_di(compito: str) -> Any:
    from core import skills
    return skills._leggi(QUI / "compiti_memoria" / compito / "regole.md", "progetto")


def prepara(modo: str, compito: str, prima: Path, registrata: bool = True) -> None:
    """Avvolge ``run_turn``: aggiunge a un turno di oggi solo quello che il modo prevede."""
    from core import agent, progetto

    originale = agent.run_turn
    partito = False

    @functools.wraps(originale)
    def avvolto(**k: Any) -> Any:
        nonlocal partito
        if partito:
            # Revisore e deleghe passano da qui dentro il turno: restano come nell'app.
            yield from originale(**k)
            return
        partito = True
        ctx = k["tool_ctx"]
        if modo == "elenco":
            k["skills_block"] = blocco_elenco(skill_di(compito))
        elif modo == "skill":
            from core import skills
            k["skills_block"] = skills.render_blocco([skill_di(compito)])
        elif modo in ("prima", "memoria") and not registrata:
            # Come in una cartella qualsiasi: la memoria tiene solo le regole dell'utente.
            if modo == "memoria":
                shutil.copy(prima / progetto.PROGETTO_FILE, ctx.workspace)
            config = progetto.leggi_config(ctx.workspace)
            ctx.progetto_dir, ctx.progetto_nome, ctx.progetto_solo_regole = ctx.workspace, config.nome, True
            ctx.progetto_memoria, k["memoria_progetto"] = tuple(config.memoria), True
        elif modo in ("prima", "memoria"):
            # La memoria del progetto com'e' nell'app, con la cartella registrata.
            vecchia = progetto.leggi_config(prima) if modo == "memoria" else progetto.ProgettoConfig(nome=compito)
            config = progetto.scrivi_config(ctx.workspace, vecchia)
            ctx.progetto_dir, ctx.progetto_nome = ctx.workspace, config.nome
            ctx.progetto_memoria, k["memoria_progetto"] = tuple(config.memoria), True
        yield from originale(**k)

    agent.run_turn = avvolto


def figlio(a: argparse.Namespace) -> None:
    sys.path.insert(0, str(a.repo))
    origine = QUI / "compiti_memoria" / a.figlio
    prepara(a.modo, a.figlio, a.prima, not a.non_registrata)
    if a.modo == "prima":
        base.SENZA = SENZA - {"manage_memory"}  # type: ignore[attr-defined]
        base.turno(a.repo, VIA + a.figlio, a.api, a.image, a.out, braccio="prima",
                   richiesta=(origine / "prima.md").read_text(encoding="utf-8"))
        return
    with tempfile.TemporaryDirectory(prefix="mem-") as d:
        shutil.copytree(a.prima, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".progetto.json", ".analisi", ".memoria"))
        if a.modo == "elenco":
            (Path(d) / CARTELLA_SKILL).mkdir(parents=True)
            shutil.copy(origine / "regole.md", Path(d) / CARTELLA_SKILL / f"{skill_di(a.figlio).nome}.md")
        base.turno(a.repo, VIA + a.figlio, a.api, a.image, a.out, braccio=a.modo, partenza=Path(d))


def aspetta(api: str) -> None:
    for _ in range(60):
        if libero(api):
            return
        time.sleep(10)
    raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")


def turni(a: argparse.Namespace) -> None:
    a.out.mkdir(parents=True, exist_ok=True)
    inizio = time.time()

    def corri(d: Path, compito: str, modo: str, prima: Path) -> bool:
        if not (d / "turno.json").exists():
            shutil.rmtree(d, ignore_errors=True)
            aspetta(a.api)
            with tempfile.TemporaryDirectory(prefix="memoria-") as cwd:
                r = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), "turni", "--figlio", compito, "--modo", modo,
                     "--prima", str(prima), "--repo", str(a.repo), "--api", a.api, "--image", a.image, "--out", str(d),
                     *(["--non-registrata"] if a.non_registrata else [])],
                    cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                    env={**os.environ, "PYTHONUTF8": "1"}, timeout=base.MAX_SECONDI + 900)
            if r.returncode or not (d / "turno.json").exists() or json.loads(
                    (d / "turno.json").read_text(encoding="utf-8"))["guasto_server"]:
                print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                if d.exists():
                    d.rename(d.with_name(f"{d.name}.scartato{int(time.time())}"))
                return False
        if modo != "prima" and not (d / "giudizio.json").exists():
            (d / "giudizio.json").write_text(
                json.dumps(controlla.giudica(VIA + compito, d / "consegna", a.image, 300), ensure_ascii=False), encoding="utf-8")
        print(f"{time.time() - inizio:6.0f}s  {d.name}", flush=True)
        return True

    for rip in range(1, a.rip + 1):
        for n, compito in enumerate(a.solo or COMPITI):
            prima = a.out / f"{rip}_{compito}.prima"
            if corri(prima, compito, "prima", prima):
                giro = (n + rip - 1) % len(a.modi)
                for modo in a.modi[giro:] + a.modi[:giro]:
                    corri(a.out / f"{rip}_{compito}.{modo}", compito, modo, prima / "consegna")


def domande(a: argparse.Namespace) -> None:
    sys.path.insert(0, str(a.repo))
    from core import prompts
    from core.ciclo import profilo
    from core.strumenti.schemi import TOOLS_SCHEMA
    from server.stato import AppState

    a.out.mkdir(parents=True, exist_ok=True)
    lunga = next(t for t in TOOLS_SCHEMA if t["function"]["name"] == "manage_memory")
    with tempfile.TemporaryDirectory(prefix="domande-") as d:
        state = AppState()
        state.memories = []
        state.settings.update(IMPOSTAZIONI, api_base=a.api, workspace_dir=d)
        prompt = profilo.prompt_per_watchdog(state.system_prompt(), False)
        for rip in range(1, a.rip + 1):
            for n, (nome, _, testo) in enumerate(DOMANDE):
                for v in VARIANTI[n % 3:] + VARIANTI[:n % 3]:
                    f = a.out / f"domanda_{rip}_{nome}.{v}.json"
                    if f.exists():
                        continue
                    schema = [lunga if v == "lunga" and t["function"]["name"] == "manage_memory" else t for t in state.tools_schema()]
                    ambiente = prompts.build_env_header(d, tool_names=[t["function"]["name"] for t in schema], sandbox="docker")
                    aspetta(a.api)
                    chiamate, scritto, errore = [], "", ""
                    for ev in state.backend().stream(
                            [{"role": "system", "content": prompt + ("\n\n" + FRASE if v == "frase" else "")},
                             {"role": "system", "content": ambiente}, {"role": "user", "content": testo}],
                            schema, state.gen_params()):
                        if ev.kind == "tool_call":
                            chiamate.append([ev.tool_call["name"], ev.tool_call["arguments"]])
                        elif ev.kind == "error":
                            errore = ev.text
                        elif ev.kind == "content":
                            scritto += ev.text or ""
                    if errore:
                        print(f"{f.name}: NON VALIDA {errore[:200]}", flush=True)
                        continue
                    f.write_text(json.dumps({"chiamate": chiamate, "testo": scritto}, ensure_ascii=False, indent=1), encoding="utf-8")


def misura(d: Path) -> dict[str, Any]:
    t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
    g = json.loads((d / "giudizio.json").read_text(encoding="utf-8")) if (d / "giudizio.json").exists() else []
    # Un modulo che non si importa fallisce tutti i casi: i casi ci sono sempre, tranne se cade il giudice.
    casi = {c: [e["ok"] for e in g if e["categoria"] == c] for c in CATEGORIE}
    messaggi = json.loads((d / "messaggi.json").read_text(encoding="utf-8"))
    chiamate = [c["function"] for m in messaggi for c in m.get("tool_calls") or []]
    return {"secondi": t["secondi"], "passi": t["passi"], "motivo": t["motivo"], "casi": casi,
            "aperta": any(CARTELLA_SKILL in str(c["arguments"]) for c in chiamate),
            "salvate": sum(c["name"] == "manage_memory" or (c["name"] == "manage_notes" and "progetto" in str(c["arguments"]))
                           for c in chiamate)}


def riepilogo(a: argparse.Namespace) -> None:
    for v in VARIANTI:
        conti = {True: [0, 0], False: [0, 0]}
        for nome, serve, _ in DOMANDE:
            for f in a.out.glob(f"domanda_*_{nome}.{v}.json"):
                chiamate = json.loads(f.read_text(encoding="utf-8"))["chiamate"]
                conti[serve][0] += any(n == "manage_memory" for n, _ in chiamate)
                conti[serve][1] += 1
        if conti[True][1]:
            print(f"domande, {v:6}: salva {conti[True][0]}/{conti[True][1]} fatti da ricordare, "
                  f"{conti[False][0]}/{conti[False][1]} che non lo erano")
    corse = {m: {d.name.rsplit(".", 1)[0]: misura(d) for d in sorted(a.out.glob(f"*.{m}")) if (d / "turno.json").exists()}
             for m in ["prima", *MODI]}
    for k, x in corse["prima"].items():
        f = a.out / f"{k}.prima" / "consegna" / ".progetto.json"
        voci = json.loads(f.read_text(encoding="utf-8")).get("memoria", []) if f.exists() else []
        print(f"\n{k}: prima chat {x['secondi']:.0f} s, il modello salva da solo {x['salvate']} volte, l'harness scrive {len(voci)} voci")
        for voce in voci:
            print(f"    [{voce.get('tipo')}] {voce.get('testo')}")
    print()
    for m in MODI:
        c = list(corse[m].values())
        if c:
            conti = "  ".join(f"{k} {sum(sum(x['casi'][k]) for x in c)}/{sum(len(x['casi'][k]) for x in c)}" for k in CATEGORIE)
            pieni = sum(all(all(x["casi"][k]) for k in CATEGORIE) and bool(x["casi"]["autonoma"]) for x in c)
            print(f"{m:8} {conti}  perfetti {pieni}/{len(c)}  mediana {statistics.median(x['secondi'] for x in c):.0f} s, "
                  f"{statistics.median(x['passi'] for x in c):.0f} passi"
                  + (f"  procedura aperta {sum(x['aperta'] for x in c)}/{len(c)}" if m == "elenco" else ""))
    for m in MODI[1:]:
        quota = {k: [statistics.mean(e for c in CATEGORIE for e in corse[b][k]["casi"][c]) for b in ("niente", m)]
                 for k in corse["niente"] if k in corse[m] and corse["niente"][k]["casi"]["autonoma"] and corse[m][k]["casi"]["autonoma"]}
        if quota:
            print(f"{m} contro niente, {len(quota)} coppie: meglio {sum(q > p for p, q in quota.values())}, "
                  f"peggio {sum(q < p for p, q in quota.values())}, pari {sum(q == p for p, q in quota.values())}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prova", choices=["domande", "turni", "riepilogo"])
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rip", type=int, default=2)
    ap.add_argument("--solo", nargs="+", choices=COMPITI)
    ap.add_argument("--modi", nargs="+", choices=MODI, default=MODI)
    ap.add_argument("--non-registrata", action="store_true", help="la cartella non e' un progetto: solo le regole")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--modo", help=argparse.SUPPRESS)
    ap.add_argument("--prima", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.repo, a.out = a.repo.resolve(), a.out.resolve()
    controlla.MODULI.update({VIA + c: f"{c}.py" for c in COMPITI})
    base.BRACCI.update({m: {"regole": False} for m in ["prima", *MODI]})
    if a.figlio:
        figlio(a)
        return 0
    if a.prova != "riepilogo":
        {"domande": domande, "turni": turni}[a.prova](a)
    riepilogo(a)
    if a.prova != "riepilogo":
        print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
