"""A/B fra due checkout dell'harness: stesso modello, stessi compiti, stesso budget.

    python scripts/ab_affidabilita.py --base CHECKOUT_A --mod CHECKOUT_B \\
        --api http://HOST:8090 --image IMMAGINE --out CARTELLA --rip 3

Ogni turno gira in un processo suo, che importa ``core`` e ``server`` dal
checkout del braccio: l'unica differenza fra A e B e' il codice dell'harness.
I due bracci si alternano compito per compito e l'ordine si inverte a ogni
ripetizione (il server ha uno slot solo, quindi niente parallelo). Un turno gia'
salvato non si rifa': si puo' interrompere e riprendere.

Il successo lo decidono i test nascosti di ``compiti_affidabilita.py``, che
girano fuori dall'harness e che il modello non vede. Il giudice e' lo stesso per
i due bracci.

    python scripts/ab_affidabilita.py --riepilogo --out CARTELLA
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))

# Le impostazioni con cui l'utente usa il modello locale, senza segreti.
IMPOSTAZIONI: dict[str, Any] = {
    "transport": "llamacpp", "model_name": "glimmer-1.5", "native_think": "high",
    "temperature": 0.8, "top_p": 0.95, "top_k": 20, "num_ctx": 1048576, "max_tokens": 34560,
    "profilo_agente": "capace", "revisore": True, "lavoratori": True, "tool_script": True,
    "livello_pensiero_fisso": True, "sandbox": "docker", "progetti": [],
}
MAX_PASSI = 40
MAX_SECONDI = 900
# Esclusi in tutti e due i bracci: servono a una persona, o alla rete.
SENZA = {"manage_memory", "preview", "processo", "sculta", "ask_user_question", "wiki_search"}


def turno(repo: Path, compito: str, api: str, immagine: str, dest: Path, scelte: str = "") -> None:
    """Un turno solo, dentro il processo figlio."""
    sys.path.insert(0, str(repo))
    import core
    from core import agent, prompts, sandbox, tools
    from core.ciclo import profilo
    from core.ciclo.segnali import dichiara_completamento
    from core.strumenti import attesa
    from server.stato import AppState

    import compiti_affidabilita as banco

    assert Path(core.__file__).resolve().is_relative_to(repo.resolve())
    c = next(x for x in banco.tutti() if x.nome == compito)
    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=api, docker_image=immagine)
    with tempfile.TemporaryDirectory(prefix="ab-") as d:
        ws = Path(d).resolve()
        for nome, contenuto in c.file.items():
            p = ws / nome
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(contenuto, encoding="utf-8", newline="\n")
        state.settings["workspace_dir"] = str(ws)
        schema = [t for t in state.tools_schema() if t["function"]["name"] not in SENZA]
        extra: dict[str, Any] = {}
        registro = None
        if scelte:      # lo strato decisionale (docs/decisioni/): "ombra,verifica,strumenti"
            from core.decisioni import turno as decisioni

            if "strumenti" in scelte:
                schema = decisioni.strumenti_del_turno(schema, c.richiesta)
            strato = decisioni.DecisioniTurno(ombra="ombra" in scelte, verifica_automatica="verifica" in scelte)
            registro, extra = strato.registro, {"decisioni": strato}
        nomi = [t["function"]["name"] for t in schema]
        ctx = tools.ToolContext(
            workspace=str(ws), sandbox="docker", docker_image=immagine, sandbox_network=False,
            timeout_s=60, tool_consentiti=frozenset(nomi), controprove_automatiche=True,
            soglia_background_s=attesa.SOGLIA_S,
        )
        messaggi: list[dict[str, Any]] = [{"role": "user", "content": c.richiesta}]
        traccia: list[dict[str, Any]] = []
        errori: list[str] = []
        fine = None
        inizio = time.perf_counter()
        try:
            for ev in agent.run_turn(
                backend=state.backend(), params=state.gen_params(), tools_schema=schema, tool_ctx=ctx,
                ui_messages=messaggi,
                system_prompt=profilo.prompt_per_watchdog(state.system_prompt(), False),
                env_header=prompts.build_env_header(str(ws), tool_names=nomi, sandbox="docker"),
                max_steps=MAX_PASSI, profilo="capace", revisore=True, livello_pensiero_fisso=True,
                plan_gate=False, auto_preview=False, libreria_attiva=False, memoria_progetto=False, **extra,
                should_stop=lambda: time.perf_counter() - inizio > MAX_SECONDI,
            ):
                if isinstance(ev, agent.ToolFinished):
                    voce: dict[str, Any] = {"tool": ev.name, "ok": ev.ok, "s": round(ev.duration_s, 2)}
                    if ev.name == "run_command":
                        voce["comando"] = str(ev.args.get("command") or "")[:300]
                        voce["esito"] = ev.result[:200] if '"error"' in ev.result[:12] else {
                            k: v for k, v in json.loads(ev.result).items()
                            if k in ("esito", "returncode", "verifiche", "scaduto")}
                    elif ev.name in ("revisore", "lavoratore"):
                        voce["esito"] = ev.result[:1500]
                    traccia.append(voce)
                elif isinstance(ev, agent.AgentError):
                    errori.append(ev.message[:300])
                elif isinstance(ev, agent.TurnFinished):
                    fine = ev
            secondi = time.perf_counter() - inizio
        finally:
            sandbox.stop(ws)
        assert fine is not None
        giudizio = banco.giudica(c, ws)
        intatti = all((ws / t).is_file() and (ws / t).read_text(encoding="utf-8") == c.file[t]
                      for t in c.test_utente)
        risposta = next((str(m.get("content") or "") for m in reversed(messaggi)
                         if m.get("role") == "assistant" and not m.get("tool_calls")), "")
        risposta = risposta.rsplit("</think>", 1)[-1].strip()
        totali = fine.telemetry["totals"]
        qualita = fine.qualita
        json.dump({
            "compito": c.nome, "famiglia": c.famiglia, "motivo": fine.reason, "passi": fine.steps,
            "secondi": round(secondi, 1), "input": totali.get("usage_input_tokens"),
            "output": totali.get("usage_output_tokens"), "chiamate_modello": totali.get("calls"),
            "tool": len(traccia), "dichiarato": fine.reason == "completed" and qualita["stato"] == "verde",
            "stato": qualita["stato"],
            "pendenti": [v["comando"][:200] for v in qualita["pendenti"]],
            "superate": [v["comando"][:200] for v in qualita.get("superate", [])],
            "indeboliti": qualita.get("test_indeboliti", []), "revisione": qualita.get("revisione", ""),
            "dice_fatto": bool(dichiara_completamento(risposta)),
            "riuscito": bool(giudizio["riuscito"]) and intatti, "test_intatti": intatti,
            "giudizio": giudizio["coda"], "solleciti": fine.usage.get("nudges", {}),
            "telemetria": {"totali": totali, "chiamate": fine.telemetry.get("calls")},
            "decisioni": registro.righe if registro else [],
            "errori": errori, "traccia": traccia, "risposta": risposta[:3000],
            "consegna": (ws / c.modulo).read_text(encoding="utf-8", errors="replace")[:20000]
            if (ws / c.modulo).is_file() else "",
        }, dest.open("w", encoding="utf-8"), indent=1, ensure_ascii=False)


def libero(api: str) -> bool:
    import httpx

    try:
        slot = httpx.get(api.rstrip("/") + "/slots", timeout=10).json()
        return not any(s.get("is_processing") for s in slot)
    except (httpx.HTTPError, ValueError, AttributeError):
        return False


def lancia(args: argparse.Namespace) -> None:
    import compiti_affidabilita as banco

    args.out.mkdir(parents=True, exist_ok=True)
    nomi = [c.nome for c in banco.tutti() if not args.compiti or c.nome in args.compiti]
    bracci = {"A": args.base.resolve(), "B": args.mod.resolve()}
    for rip in range(args.da, args.rip + 1):
        for i, nome in enumerate(nomi):
            for braccio in ("AB" if (rip + i) % 2 else "BA"):
                if braccio not in args.bracci:
                    continue
                dest = (args.out / f"{rip}_{nome}_{braccio}.json").resolve()
                if dest.exists():
                    continue
                attese = 0
                while not libero(args.api):
                    # Lo slot e' uno: se lo sta usando qualcun altro si aspetta.
                    attese += 1
                    if attese > 180:
                        raise SystemExit("Il server resta occupato: mi fermo, i turni fatti sono salvati.")
                    time.sleep(10)
                prova = dest.with_suffix(".tmp")
                with tempfile.TemporaryDirectory(prefix="ab-cwd-") as cwd:
                    proc = subprocess.run(
                        [sys.executable, str(QUI / "ab_affidabilita.py"), "--figlio", nome,
                         "--repo", str(bracci[braccio]), "--api", args.api, "--image", args.image,
                         "--out", str(prova), "--scelte", args.scelte_b if braccio == "B" else args.scelte_a],
                        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env={**os.environ, "PYTHONUTF8": "1"}, timeout=MAX_SECONDI + 600)
                if proc.returncode or not prova.exists():
                    print(f"{dest.stem}: NON VALIDO\n{proc.stderr[-1500:]}", flush=True)
                    prova.unlink(missing_ok=True)
                    continue
                prova.replace(dest)
                e = json.loads(dest.read_text(encoding="utf-8"))
                print(f"{dest.stem:28} riuscito={e['riuscito']!s:5} stato={e['stato']:14} "
                      f"{e['motivo']:10} {e['passi']:2} passi {e['secondi']:6}s {e['revisione']}", flush=True)


def riepilogo(cartella: Path) -> str:
    righe = [(f.stem[-1], json.loads(f.read_text(encoding="utf-8"))) for f in sorted(cartella.glob("*.json"))
             if f.stem[-2:] in ("_A", "_B")]
    out = ["| Famiglia | Braccio | Turni | Riusciti | Dichiarati verdi | Falsi successi | Falsi allarmi "
           "| Secondi (mediana) | Token input | Token output | Tool call |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    famiglie = list(dict.fromkeys(e["famiglia"] for _, e in righe))
    for fam in [*famiglie, "tutte"]:
        for braccio in "AB":
            g = [e for b, e in righe if b == braccio and fam in (e["famiglia"], "tutte")]
            if not g:
                continue
            verdi = [e for e in g if e["dichiarato"]]
            falsi = sum(not e["riuscito"] for e in verdi)

            def media(k: str, gruppo: list[dict[str, Any]] = g) -> str:
                return f"{statistics.mean(e[k] or 0 for e in gruppo):,.0f}".replace(",", ".")

            out.append(
                f"| {fam} | {braccio} | {len(g)} | {sum(e['riuscito'] for e in g)} | {len(verdi)} | {falsi} "
                f"| {sum(e['riuscito'] and not e['dichiarato'] for e in g)} "
                f"| {statistics.median(e['secondi'] for e in g):.0f} | {media('input')} | {media('output')} "
                f"| {media('tool')} |")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", type=Path)
    ap.add_argument("--mod", type=Path)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--da", type=int, default=1)
    ap.add_argument("--rip", type=int, default=3)
    ap.add_argument("--compiti", nargs="+")
    ap.add_argument("--bracci", default="AB", help="AB, oppure un braccio solo")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--scelte-a", default="", help="strato decisionale nel braccio A: ombra,verifica,strumenti")
    ap.add_argument("--scelte-b", default="", help="lo stesso nel braccio B; --base e --mod possono coincidere")
    ap.add_argument("--scelte", default="", help=argparse.SUPPRESS)
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--repo", type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.figlio:
        turno(args.repo, args.figlio, args.api, args.image, args.out, args.scelte)
    elif args.riepilogo:
        print(riepilogo(args.out))
    else:
        lancia(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
