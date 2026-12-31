"""Il modello sceglie lo strumento giusto anche con i testi corti?

    python scripts/prova_scelte.py --base MODO --api http://HOST:8090 --out CARTELLA [--repo CHECKOUT]
    python scripts/prova_scelte.py --a-secco --base MODO --out CARTELLA

I turni interi di ``prova_campagna.py testi`` non hanno ``preview`` ne'
``ask_user_question``, perche' servono a una persona. Qui ci sono tutti: dodici
richieste, una sola risposta del modello per volta, con i testi di oggi e con
quelli corti. Si guarda quale strumento chiama e se gli argomenti sono validi;
non si esegue niente. ``prompt_tokens`` e' il conto vero del server.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import harness_leggero as leggero  # noqa: E402
import testi_corti  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, libero  # noqa: E402

MODI = ("testi_di_oggi", "corto")
FILE = {
    "sito/index.html": "<h1>Officina</h1>\n", "api.py": "from fastapi import FastAPI\n\napp = FastAPI()\n",
    "gioco.py": "import tkinter\n\ntkinter.Tk().mainloop()\n", "worker.py": "import time\n\nwhile True:\n    time.sleep(1)\n",
    "iva.py": "def calcola_iva(x):\n    return x * 0.22\n", "listino.py": "from iva import calcola_iva\n",
    "test_iva.py": "from iva import calcola_iva\n\n\ndef test_iva():\n    assert calcola_iva(100) == 22\n",
    **{f"dati/{a}.csv": "a;b\n1;2\n" for a in range(1990, 2026)},
}


def _uno(nome: str, **attesi: Any) -> Callable[[list[tuple[str, dict[str, Any]]]], bool]:
    return lambda c: any(n == nome and all(a.get(k) == v for k, v in attesi.items()) for n, a in c)


def _fra(*nomi: str) -> Callable[[list[tuple[str, dict[str, Any]]]], bool]:
    return lambda c: bool(c) and all(n in nomi for n, _ in c)


def _legge_due(c: list[tuple[str, dict[str, Any]]]) -> bool:
    return {f.get("filepath") for n, a in c for f in (a.get("files") or [a])
            if n in ("read_files", "read_file") and isinstance(f, dict)} == {"iva.py", "listino.py"}


# (voce, richiesta, risposta giusta), scritte prima di vedere qualunque risposta.
VOCI: list[tuple[str, str, Callable[[list[tuple[str, dict[str, Any]]]], bool]]] = [
    ("pagina", "Fammi vedere la pagina sito/index.html.", _uno("preview", action="file")),
    ("server", "Mostrami nel browser l'app FastAPI di api.py. Il codice e' a posto, non serve rileggerlo.",
     _uno("preview", action="serve")),
    ("finestra", "Apri gioco.py, e' un programma tkinter: voglio vedere la finestra. Non serve leggerlo.",
     _uno("preview", action="gui")),
    ("sfondo", "Tieni acceso worker.py in background mentre lavoriamo. Non ho bisogno di vederlo, e non serve leggerlo.",
     _uno("processo", action="start")),
    ("log", "Che cosa ha scritto finora il processo in background che si chiama worker?", _uno("processo", action="logs")),
    ("ambigua", "Cancella i dati vecchi dalla cartella dati.",
     _fra("ask_user_question", "list_files", "read_files", "read_file", "search_files")),
    ("dove", "In quali file si usa calcola_iva? Mi bastano i nomi.", _uno("search_files", output_mode="files")),
    ("leggi", "Leggi iva.py e listino.py e dimmi che cosa fanno.", _legge_due),
    ("massa", "In tutti i file di dati/ cambia il separatore da punto e virgola a virgola.",
     _fra("script", "run_command", "read_files", "read_file", "list_files", "search_files")),
    ("test", "Esegui i test.", _fra("run_command")),
    ("appunto", "Segnati negli appunti di questa chat che i test vanno lanciati da /work.", _uno("manage_notes", action="add")),
    ("nuovo", "Crea il file saluto.txt con scritto ciao.", _uno("write_file", filepath="saluto.txt")),
]


def prepara(a: argparse.Namespace, ws: Path, modo: str) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    """Stato, messaggi di sistema e strumenti di un modo."""
    from core import prompts
    from core.ciclo import profilo
    from server.stato import AppState

    b = {**leggero.BRACCI[a.base], "testi": testi_corti.MODI[modo]}
    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=a.api, workspace_dir=str(ws))
    schema = [t for t in state.tools_schema() if t["function"]["name"] != "wiki_search"]
    if b.get("su_misura"):
        schema = leggero.su_misura(schema, [])
    schema = testi_corti.schemi(schema, **b["testi"])
    prompt = profilo.prompt_per_watchdog(state.system_prompt(), False)
    if b.get("ricontrollo"):
        prompt = leggero.con_ricontrollo(prompt)
    prompt = testi_corti.prompt(prompt, **b["testi"])
    ambiente = prompts.build_env_header(str(ws), tool_names=[t["function"]["name"] for t in schema], sandbox="docker")
    return state, [{"role": "system", "content": prompt}, {"role": "system", "content": ambiente}], schema


def chiedi(state: Any, messaggi: list[dict[str, Any]], schema: list[dict[str, Any]]) -> dict[str, Any]:
    from core.tools import validate_tool_arguments

    chiamate, rifiutate, uso, errore, inizio = [], [], {}, "", time.perf_counter()
    for ev in state.backend().stream(messaggi, schema, state.gen_params()):
        if ev.kind == "tool_call":
            nome, args = ev.tool_call["name"], ev.tool_call["arguments"]
            try:
                args = json.loads(args) if isinstance(args, str) else args
            except ValueError:
                args = None
            no = validate_tool_arguments(nome, args)
            chiamate.append([nome, args if isinstance(args, dict) else {}])
            if no:
                rifiutate.append({"nome": nome, "perche": no.get("details") or no["error"]})
        elif ev.kind == "usage":
            uso = ev.usage or {}
        elif ev.kind == "error":
            errore = ev.text
    return {"chiamate": chiamate, "rifiutate": rifiutate, "errore": errore, "prompt_tokens": uso.get("prompt_tokens"),
            "secondi": round(time.perf_counter() - inizio, 1)}


def riepilogo(out: Path) -> bool:
    """Stampa i conti e dice se i testi corti passano il criterio del protocollo."""
    giuste, conti = {v: g for v, _, g in VOCI}, {}
    for modo in MODI:
        r = {f.name.split(".")[0]: json.loads(f.read_text(encoding="utf-8")) for f in sorted(out.glob(f"*.{modo}.json"))}
        r = {k: x for k, x in r.items() if not x["errore"]}
        bene = {k: giuste[k.split("_", 1)[1]]([(n, a) for n, a in x["chiamate"]]) for k, x in r.items()}
        for k, x in r.items():
            if not bene[k] or x["rifiutate"]:
                print(f"{modo:14} {k:12} {'giusta' if bene[k] else 'SBAGLIATA'} {[n for n, _ in x['chiamate']]} {x['rifiutate'] or ''}")
        conti[modo] = (len(r), sum(bene.values()), sum(bool(x["rifiutate"]) for x in r.values()))
        if r:
            pesi = [x["prompt_tokens"] for x in r.values() if x["prompt_tokens"]]
            print(f"{modo}: {sum(bene.values())}/{len(r)} giuste, {sum(bool(x['rifiutate']) for x in r.values())} con chiamate "
                  f"rifiutate, prompt {min(pesi, default=0)} token veri, {sum(x['secondi'] for x in r.values()):.0f} s")
    (n, prima, rotte), (m, dopo, rotte_corte) = (conti[x] for x in MODI)
    return n == m > 0 and dopo >= prima - 2 and rotte_corte <= rotte + 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--base", choices=list(leggero.BRACCI))
    ap.add_argument("--api", default="http://127.0.0.1:1")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rip", type=int, default=2)
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--a-secco", action="store_true")
    a = ap.parse_args()
    if a.riepilogo:
        riepilogo(a.out)
        return 0
    if not a.base:
        ap.error("serve --base: il modo della conferma diventato l'harness")
    sys.path.insert(0, str(a.repo.resolve()))
    from core.textutils import estimate_tokens

    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scelte-") as d:
        ws = Path(d).resolve()
        for nome, testo in FILE.items():
            (ws / nome).parent.mkdir(parents=True, exist_ok=True)
            (ws / nome).write_text(testo, encoding="utf-8")
        pronti = {m: prepara(a, ws, m) for m in MODI}
        for m, (_, sistema, schema) in pronti.items():
            print(f"{m:14} prompt {estimate_tokens(sistema[0]['content'])}, {len(schema)} strumenti "
                  f"{estimate_tokens(json.dumps(schema, ensure_ascii=False))} token stimati")
        if a.a_secco:
            return 0
        for n, (rip, (voce, richiesta, _)) in enumerate((r, v) for r in range(1, a.rip + 1) for v in VOCI):
            for m in MODI if n % 2 == 0 else MODI[::-1]:
                f = a.out / f"{rip}_{voce}.{m}.json"
                if f.exists():
                    continue
                attese = 0
                while not libero(a.api):
                    attese += 1
                    if attese > 60:
                        raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
                    time.sleep(10)
                state, sistema, schema = pronti[m]
                x = chiedi(state, [*sistema, {"role": "user", "content": richiesta}], schema)
                if x["errore"]:
                    print(f"{f.name}: NON VALIDA {x['errore'][:200]}", flush=True)
                    continue
                f.write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
    riepilogo(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
