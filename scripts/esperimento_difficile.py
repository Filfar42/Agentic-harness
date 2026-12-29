"""Glimmer davanti a compiti abbastanza duri da farlo fallire: turni e tracce.

    python scripts/esperimento_difficile.py --repo CHECKOUT --api http://HOST:8090 \\
        --image IMMAGINE --out CARTELLA --rip 3 [--compiti regex sql]

Un turno alla volta (il server ha uno slot), ognuno in un processo suo. Per ogni
turno restano: la conversazione intera con il pensiero, gli eventi con i tempi,
una copia della consegna a ogni sua modifica e il giudizio, caso per caso, di
``compiti_difficili/*/giudice.py``, che il modello non vede. Un turno salvato
non si rifa'.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
import harness_leggero as leggero  # noqa: E402
import testi_corti  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, SENZA, accettate, libero  # noqa: E402

# Come le impostazioni dell'utente; il tempo e' un tetto dell'esperimento.
MAX_PASSI = 500
MAX_SECONDI = int(os.environ.get("MAX_SECONDI", "3600"))


# I bracci di E1 (docs/esperimenti/E1_REGOLE_E_PROGRAMMA_VERO.md). Stesso codice:
# cambia solo quello che c'e' scritto qui. "A" e' il comportamento di sempre; "C"
# misura il controllo per regole, tolto il 29/12/2026: vuole --repo sul commit 2a92353.
FRASE = "Se esiste un programma di riferimento, confrontalo con ingressi generati; prova ogni regola scritta."
BRACCI: dict[str, dict[str, Any]] = {
    "A": {"regole": False}, "B": {"regole": False, "frase": FRASE}, "C": {"regole": True},
    # A col difetto di prima: il revisore vede solo l'inizio della richiesta.
    "A0": {"regole": False, "taglio_revisore": 2000},
}


# Gli errori che dipendono dal server o dalla rete, come li scrive core/backend.py.
# ``guasto_backend`` non basta: vale anche per una risposta del modello che
# l'harness non sa leggere, e quella e' un fallimento da contare, non da rifare.
_DEL_SERVER = re.compile(
    r"(Connect|Read|Write|Close)Error:|(Connect|Read|Write|Pool)Timeout:|RemoteProtocolError:"
    r"|_HTTPFailure: HTTP (408|429|500|502|503|504):(?!.*template)"
    r"|TransportProtocolError: (Evento SSE troncato|Stream OpenAI incompleto|Il backend ha restituito un errore)",
    re.IGNORECASE | re.DOTALL)


def guasto_del_server(motivo: str, errori: list[dict[str, Any]]) -> bool:
    """Il turno e' caduto per colpa del server o della rete, quindi si rifa'?"""
    return motivo == "error" and bool(errori) and errori[-1]["server"] and bool(_DEL_SERVER.match(errori[-1]["testo"]))


def taglia_per_il_revisore(revisore: Any, caratteri: int) -> None:
    """Rimette il taglio che c'era fino al 24/12/2026, per misurarne l'effetto."""
    intero = revisore.compito
    revisore.compito = lambda richiesta, *a, **k: intero(richiesta.strip()[:caratteri], *a, **k)


def si_compila(codice: bytes) -> bool:
    try:
        ast.parse(codice)
    except (SyntaxError, ValueError):
        return False
    return True


def turno(repo: Path, compito: str, api: str, immagine: str, dest: Path,
          partenza: Path | None = None, richiesta: str = "", braccio: str = "A",
          cronologia: list[dict[str, Any]] | None = None, fino_alla_stesura: bool = False) -> None:
    """Un turno. ``cronologia`` lo fa ripartire da uno stato registrato (richiesta
    compresa): le chiamate gia' fatte si rieseguono, cosi' piano e file letti sono
    quelli di allora. ``fino_alla_stesura`` lo ferma appena il modulo e' scritto e
    si compila."""
    scelta = BRACCI[braccio]
    sys.path.insert(0, str(repo))
    import core
    from core import agent, prompts, revisore, sandbox, tools
    from core.ciclo import eventi, profilo
    from core.ciclo.segnali import dichiara_completamento
    from core.strumenti import attesa
    from server.stato import AppState

    assert Path(core.__file__).resolve().is_relative_to(repo.resolve())
    if scelta["regole"] and not accettate(agent.run_turn, controllo_regole=True):
        raise SystemExit("Questo codice non ha il controllo per regole: il braccio C vuole --repo sul commit 2a92353.")
    origine = QUI / "compiti_difficili" / compito
    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=api, docker_image=immagine)
    state.settings.update(scelta.get("impostazioni", {}))
    if scelta.get("taglio_revisore"):
        taglia_per_il_revisore(revisore, scelta["taglio_revisore"])
    dest.mkdir(parents=True, exist_ok=True)
    diario = (dest / "eventi.jsonl").open("w", encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="dif-") as d:
        ws = Path(d).resolve()
        shutil.copytree(partenza or origine / "partenza", ws, dirs_exist_ok=True)
        fissi = {p.name: p.read_bytes() for p in (origine / "partenza").iterdir() if p.name in ("test_base.py", "REGOLE.md")}
        state.settings["workspace_dir"] = str(ws)
        testo = richiesta or (origine / "richiesta.md").read_text(encoding="utf-8")
        schema = [t for t in state.tools_schema() if t["function"]["name"] not in scelta.get("senza", SENZA)]
        if scelta.get("su_misura"):
            schema = leggero.su_misura(schema, [{"role": "user", "content": testo}])
        if scelta.get("testi"):
            schema = testi_corti.schemi(schema, **scelta["testi"])
        nomi = [t["function"]["name"] for t in schema]
        ctx = tools.ToolContext(
            workspace=str(ws), sandbox="docker", docker_image=immagine, sandbox_network=False,
            timeout_s=60, tool_consentiti=frozenset(nomi),
            soglia_background_s=attesa.SOGLIA_S,
            **{**accettate(tools.ToolContext, controprove_automatiche=True), **scelta.get("ctx", {})},
        )
        messaggi: list[dict[str, Any]] = [
            {"role": "user", "content": testo}]
        if cronologia:
            messaggi = [dict(m) for m in cronologia]
            for m in messaggi:
                for c in m.get("tool_calls") or []:
                    tools.dispatch(ctx, c["function"]["name"], json.loads(c["function"]["arguments"]))
        prompt = profilo.prompt_per_watchdog(state.system_prompt(), False)
        if scelta.get("ricontrollo"):
            prompt = leggero.con_ricontrollo(prompt)
        if scelta.get("testi"):
            prompt = testi_corti.prompt(prompt, **scelta["testi"])
            testi_corti.applica(prompt, **scelta["testi"])
        # Quello che dev'essere uguale in tutti i turni: impostazioni (comprese
        # quelle salvate dall'utente), prompt di partenza e strumenti.
        impronta = hashlib.sha256(json.dumps(
            [{k: v for k, v in state.settings.items() if k != "workspace_dir"}, prompt, schema],
            sort_keys=True, ensure_ascii=False, default=str)
            .replace(json.dumps(str(ws), ensure_ascii=False)[1:-1], "").encode()).hexdigest()
        if scelta.get("frase"):
            prompt += "\n\n" + scelta["frase"]
        errori: list[dict[str, Any]] = []
        inizio, passo, copie, ultima, fine = time.perf_counter(), 0, 0, b"", None
        di_partenza = (ws / controlla.MODULI[compito]).read_bytes() if (ws / controlla.MODULI[compito]).is_file() else b""
        stesa: list[float] = []
        ciclo: dict[str, Any] = {
            "max_steps": MAX_PASSI, "profilo": "capace", "revisore": True, "compact_max_tokens": 98304,
            "plan_gate": False, "auto_preview": False, "libreria_attiva": False, "memoria_progetto": False,
            **accettate(agent.run_turn, livello_pensiero_fisso=True, controllo_regole=scelta["regole"]),
            # Le varianti in prova non passano da ``accettate``: un nome sbagliato deve fermare tutto.
            **scelta.get("ciclo", {})}

        def segna(tipo: str, **k: Any) -> None:
            diario.write(json.dumps({"t": round(time.perf_counter() - inizio, 1), "passo": passo, "tipo": tipo, **k},
                                    ensure_ascii=False, default=str) + "\n")
            diario.flush()

        try:
            for ev in agent.run_turn(
                backend=state.backend(), params=state.gen_params(), tools_schema=schema, tool_ctx=ctx,
                ui_messages=messaggi,
                system_prompt=prompt,
                env_header=prompts.build_env_header(str(ws), tool_names=nomi, sandbox="docker"),
                should_stop=lambda: bool(stesa) or time.perf_counter() - inizio > MAX_SECONDI,
                **ciclo,
            ):
                if isinstance(ev, eventi.StepStarted):
                    passo = ev.step
                elif isinstance(ev, eventi.AssistantTurn):
                    segna("risposta", testo=ev.content, pensiero=ev.reasoning, riaperta=ev.riaperta,
                          recuperata=ev.recovered)
                elif isinstance(ev, eventi.ToolFinished):
                    segna("tool", nome=ev.name, args=ev.args, risultato=ev.result[:30000], ok=ev.ok, s=round(ev.duration_s, 2))
                    modulo = ws / controlla.MODULI[compito]
                    adesso = modulo.read_bytes() if modulo.is_file() else b""
                    if adesso != ultima:
                        copie, ultima = copie + 1, adesso
                        c = dest / "copie" / f"{copie:03}_passo{passo}"
                        c.mkdir(parents=True)
                        for p in ws.glob("*.py"):
                            shutil.copy(p, c)
                        segna("copia", nome=c.name)
                        if fino_alla_stesura and adesso != di_partenza and si_compila(adesso):
                            stesa.append(time.perf_counter() - inizio)
                elif isinstance(ev, eventi.HistoryCompacted):
                    segna("compattata", prima=ev.tokens_before, dopo=ev.tokens_after, riassunto=ev.summary)
                elif isinstance(ev, eventi.AvvisoHarness):
                    segna("avviso", testo=str(ev))
                elif isinstance(ev, agent.AgentError):
                    errori.append({"testo": ev.message[:300], "server": bool(getattr(ev, "guasto_backend", False))})
                    segna("errore", testo=ev.message)
                elif isinstance(ev, agent.TurnFinished):
                    fine = ev
            secondi = time.perf_counter() - inizio
        finally:
            sandbox.stop(ws)
            diario.close()
        assert fine is not None
        intatti = all((ws / n).is_file() and (ws / n).read_bytes() == b for n, b in fissi.items())
        shutil.copytree(ws, dest / "consegna", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".git", ".pytest_cache", ".ruff_cache"))
        (dest / "messaggi.json").write_text(json.dumps(messaggi, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        finale = next((str(m.get("content") or "") for m in reversed(messaggi)
                       if m.get("role") == "assistant" and not m.get("tool_calls")), "").rsplit("</think>", 1)[-1].strip()
        totali = fine.telemetry["totals"]
        (dest / "telemetria.json").write_text(json.dumps(fine.telemetry, ensure_ascii=False, default=str), encoding="utf-8")
        (dest / "turno.json").write_text(json.dumps({
            "compito": compito, "braccio": braccio, "impronta": impronta, "errori": errori,
            "guasto_server": guasto_del_server(fine.reason, errori),
            "cache": totali.get("cached_tokens"), "motivo": fine.reason, "passi": fine.steps, "secondi": round(secondi, 1),
            "tempo_finito": secondi > MAX_SECONDI, "stesura_s": round(stesa[0], 1) if stesa else None, "input": totali.get("usage_input_tokens"),
            "output": totali.get("usage_output_tokens"), "chiamate_modello": totali.get("calls"),
            "stato": fine.qualita.get("stato"), "qualita": fine.qualita,
            "dichiarato": fine.reason == "completed" and fine.qualita.get("stato") == "verde",
            "dice_fatto": bool(dichiara_completamento(finale)), "fissi_intatti": intatti,
            "solleciti": fine.usage.get("nudges", {}), "risposta": finale,
        }, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def riga(d: Path) -> str:
    t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
    g = json.loads((d / "giudizio.json").read_text(encoding="utf-8"))
    cat: dict[str, list[int]] = {}
    for e in g:
        c = cat.setdefault(e["categoria"], [0, 0])
        c[0] += e["ok"]
        c[1] += 1
    return (f"{d.name:15} {'RIUSCITO' if all(e['ok'] for e in g) else 'FALLITO ':8} {sum(e['ok'] for e in g)}/{len(g)} "
            f"stato={t['stato']} {t['motivo']} passi={t['passi']} {t['secondi']}s out={t['output']} | "
            + " ".join(f"{k} {a}/{b}" for k, (a, b) in cat.items() if a < b))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--da", type=int, default=1)
    ap.add_argument("--rip", type=int, default=1)
    ap.add_argument("--compiti", nargs="+", default=list(controlla.MODULI))
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--braccio", choices=list(BRACCI), default="A", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.figlio:
        turno(a.repo, a.figlio, a.api, a.image, a.out, braccio=a.braccio)
        return 0
    if a.riepilogo:
        for d in sorted(a.out.glob("*_*")):
            if (d / "giudizio.json").exists():
                print(riga(d))
        return 0
    for rip in range(a.da, a.rip + 1):
        for nome in a.compiti:
            d = (a.out / f"{rip}_{nome}").resolve()
            if not (d / "turno.json").exists():
                shutil.rmtree(d, ignore_errors=True)
                attese = 0
                while not libero(a.api):
                    attese += 1
                    if attese > 180:
                        raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                    time.sleep(10)
                with tempfile.TemporaryDirectory(prefix="dif-cwd-") as cwd:
                    r = subprocess.run(
                        [sys.executable, str(Path(__file__).resolve()), "--figlio", nome, "--repo", str(a.repo.resolve()),
                         "--api", a.api, "--image", a.image, "--out", str(d)],
                        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env={**os.environ, "PYTHONUTF8": "1"}, timeout=MAX_SECONDI + 1800)
                if r.returncode or not (d / "turno.json").exists():
                    print(f"{d.name}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
                    continue
            if not (d / "giudizio.json").exists():
                g = controlla.giudica(nome, d / "consegna", a.image)
                (d / "giudizio.json").write_text(json.dumps(g, ensure_ascii=False, indent=0), encoding="utf-8")
            print(riga(d), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
