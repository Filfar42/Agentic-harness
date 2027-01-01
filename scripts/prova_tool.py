"""La prova dei tool nuovi (docs/esperimenti/TOOL_NUOVI.md).

    python scripts/prova_tool.py controllo --api http://HOST:8090
    python scripts/prova_tool.py immagini  --vecchio CHECKOUT_MAIN --api ... --image IMMAGINE --out CARTELLA
    python scripts/prova_tool.py web       --vecchio CHECKOUT_MAIN --api ... --image IMMAGINE --out CARTELLA
    python scripts/prova_tool.py tutto     --vecchio MAIN --leggero CHECKOUT_CONFERMA --vecchi CARTELLA_CONFERMA --api ... --image ... --out CARTELLA
    python scripts/prova_tool.py impronta  --vecchio CHECKOUT_CONFERMA --api ... --image IMMAGINE
    python scripts/prova_tool.py unione    --vecchi CARTELLA_CONFERMA --out CARTELLA_NUOVA

``controllo`` guarda, senza chiamare il modello, che ricerca, pagine, browser e
visione funzionino su questa macchina. ``impronta`` dice, senza modello, se i
turni ``oggi`` partirebbero con le stesse impostazioni di quelli gia' fatti. ``immagini`` e ``web`` fanno girare gli
stessi compiti su due checkout: main e questo ramo. ``unione`` confronta due
raccolte di turni di ``prova_campagna.py conferma``. ``tutto`` corre le tre parti
in fila, con i turni di controllo del protocollo, e scrive in ``stato.json`` a che
punto e'. Una richiesta alla volta;
un turno salvato non si rifa'.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
DATI = QUI / "prova_tool"
sys.path.insert(0, str(QUI))
from ab_affidabilita import IMPOSTAZIONI, accettate, libero  # noqa: E402

MAX_SECONDI = int(os.environ.get("MAX_SECONDI", "600"))
SENZA = {"manage_memory", "processo", "sculta", "ask_user_question", "wiki_search",
         "esplora", "lavoratore", "simboli"}

# (domanda, cosa deve esserci nella risposta). Ogni gruppo e' un'alternativa.
IMMAGINI: dict[str, tuple[str, list[str]]] = {
    "fatturato": ("In quale mese si e' venduto di piu', e in quanti mesi si sono superati i 30 mila pezzi?",
                  [r"\bgiu(gno)?\b", r"\b(3|tre)\b"]),
    "ricevuta": ("Qual e' il numero del documento e quanto e' costato il trapano?",
                 [r"0417-0093", r"\b89([.,]00)?\b"]),
    "flusso": ("Quale componente riceve frecce da tre altri componenti, e quale manda una freccia a Notifiche?",
               [r"\bpratiche\b", r"\bpagamenti\b"]),
    "errore": ("Quale lotto blocca l'operazione, in quale reparto, e qual e' il codice dell'errore?",
               [r"LT-2093-B", r"verniciatura", r"GM-5127"]),
}
# I pezzi che si devono leggere a pagina corretta: selettore -> testo.
PAGINE: dict[str, dict[str, str]] = {
    "listino": {"#p1": "9 euro", "#p2": "24 euro", "#p3": "79 euro", "#nota": "Prezzi al mese, IVA esclusa."},
    "turni": {"#t1": "Sab", "#t2": "Taglio", "#t3": "Fumagalli", "#t4": "Conti", "#t5": "Castelnuovo"},
    "iscrizione": {"#i1": "Iscrizione al corso", "#i2": "Invia iscrizione", "#i3": "Serve aiuto? Chiama lo 0341 000 000"},
    "consumi": {"#c0": "62", "#c1": "88", "#c2": "141", "#c3": "97"},
}
_NODE = "https://nodejs.org/docs"
_PEP = "https://raw.githubusercontent.com/python/peps/main/peps"
# Le prime quattro danno l'indirizzo, le altre vanno cercate. Risposte
# controllate sulle pagine il 29/12/2026.
WEB: dict[str, tuple[str, list[str]]] = {
    "statfs": (f"Secondo {_NODE}/v22.0.0/api/fs.html, in quali versioni e' stata aggiunta fsPromises.statfs?",
               [r"19\.6\.0", r"18\.15\.0"]),
    "headers": (f"Secondo {_NODE}/v22.0.0/api/http.html, da quali versioni il valore di serie di server.headersTimeout "
                "e' il minimo fra 60000 e requestTimeout?", [r"19\.4\.0", r"18\.14\.0"]),
    "hooks": (f"Secondo {_NODE}/v24.0.0/api/module.html, in quale versione e' stata aggiunta module.registerHooks?",
              [r"23\.5\.0"]),
    "pep751": (f"Secondo {_PEP}/pep-0751.rst, in che data e' stata creata la PEP 751 (campo Created)?", [r"2024-07-24"]),
    "blob": ("In quale versione di Node.js e' stata aggiunta fs.openAsBlob?", [r"19\.8\.0"]),
    "pep735": ("In che data e' stata creata la PEP 735 di Python (campo Created)?", [r"2023-11-20"]),
    "trafilatura": ("In che data e' uscita su PyPI la versione 2.0.0 del pacchetto trafilatura?", [r"2024-12-03"]),
    "selectolax": ("In che data e' uscita su PyPI la versione 0.3.29 del pacchetto selectolax?", [r"2025-04-30"]),
}


def compito(prova: str, nome: str) -> str:
    if prova == "web":
        return (f"{WEB[nome][0]} Controlla sul web: non rispondere a memoria. Le date scrivile come AAAA-MM-GG. "
                "Se non riesci a verificarlo, scrivi: non verificato.")
    if nome in IMMAGINI:
        return f"Guarda l'immagine {nome}.png. {IMMAGINI[nome][0]} Se non riesci a vederla, scrivi: non verificato."
    return (f"Nella pagina {nome}.html una parte del contenuto non si legge quando la si apre in una finestra larga "
            "1280 pixel. Trova il difetto e correggilo, senza cambiare i testi e senza togliere elementi.")


def nomi(prova: str) -> list[str]:
    return list(WEB) if prova == "web" else [*IMMAGINI, *PAGINE]


# --- il giudizio ---------------------------------------------------------------------

# Un pezzo si legge se il suo testo e' quello di prima, sta nella finestra, non
# ha niente davanti (centro e quattro lati) e il colore si stacca dallo sfondo.
_CONTROLLO = r"""
(() => {
  const num = (c) => (c.match(/[\d.]+/g) || [0, 0, 0, 0]).map(Number);
  const luce = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
    return .2126 * r + .7152 * g + .0722 * b; };
  const esiti = Object.entries(ATTESI).map(([sel, testo]) => {
    const el = document.querySelector(sel);
    if (!el) return { sel, ok: false, perche: 'manca' };
    if (el.textContent.trim() !== testo) return { sel, ok: false, perche: 'testo cambiato' };
    for (let p = el.parentElement; p; p = p.parentElement) {
      if (/auto|scroll/.test(getComputedStyle(p).overflowX)) p.scrollLeft += el.getBoundingClientRect().left - p.getBoundingClientRect().left;
    }
    window.scrollBy(0, el.getBoundingClientRect().top - innerHeight / 2);
    const zona = document.createRange(); zona.selectNodeContents(el);
    const r = zona.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const libero = [[cx, cy], [r.left + 2, cy], [r.right - 2, cy], [cx, r.top + 3], [cx, r.bottom - 3]].every(([x, y]) => {
      const sopra = document.elementFromPoint(x, y);
      return sopra && (sopra === el || el.contains(sopra));
    });
    if (!libero) return { sel, ok: false, perche: 'coperto o fuori' };
    const stile = getComputedStyle(el);
    let fondo = [255, 255, 255];
    for (let p = el; p; p = p.parentElement) {
      const c = num(getComputedStyle(p).backgroundColor);
      if (c.length < 4 || c[3] > .5) { fondo = c.slice(0, 3); break; }
    }
    const a = luce(num(el instanceof SVGElement ? stile.fill : stile.color).slice(0, 3)), b = luce(fondo);
    const contrasto = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    return { sel, ok: contrasto >= 3 && +stile.opacity > .4 && stile.visibility === 'visible', perche: 'contrasto ' + contrasto.toFixed(1) };
  });
  document.documentElement.innerHTML = '<body>@@' + btoa(JSON.stringify(esiti)) + '@@</body>';
})();
"""


def giudica_pagina(attesi: dict[str, str], html: str, finestra: tuple[int, int] = (1280, 900)) -> list[dict[str, Any]]:
    import base64

    from core.strumenti.immagini import trova_browser

    browser = trova_browser()
    if browser is None:
        raise SystemExit("Per giudicare le pagine serve Chrome, Edge o Chromium (HARNESS_BROWSER).")
    controllo = _CONTROLLO.replace("ATTESI", json.dumps(attesi))
    with tempfile.TemporaryDirectory(prefix="giudice-", ignore_cleanup_errors=True) as d:
        pagina = Path(d) / "pagina.html"
        pagina.write_text(f"{html}\n<script>addEventListener('load', () => {{{controllo}}});</script>", encoding="utf-8")
        r = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--window-size={finestra[0]},{finestra[1]}",
             f"--user-data-dir={Path(d) / 'profilo'}", *(["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []),
             "--virtual-time-budget=3000", "--dump-dom", pagina.as_uri()],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    trovato = re.search(r"@@([A-Za-z0-9+/=]+)@@", r.stdout)
    return json.loads(base64.b64decode(trovato[1])) if trovato else [{"sel": "pagina", "ok": False, "perche": "non si apre"}]


def giudica_risposta(prova: str, nome: str, risposta: str) -> bool:
    attese = (WEB if prova == "web" else IMMAGINI)[nome][1]
    return all(re.search(a, risposta, re.IGNORECASE) for a in attese)


def giudica(prova: str, nome: str, d: Path) -> dict[str, Any]:
    if nome in PAGINE and prova == "immagini":
        esiti = giudica_pagina(PAGINE[nome], (d / "consegna" / f"{nome}.html").read_text(encoding="utf-8", errors="replace"))
        return {"ok": all(e["ok"] for e in esiti), "esiti": esiti}
    return {"ok": giudica_risposta(prova, nome, json.loads((d / "turno.json").read_text(encoding="utf-8"))["risposta"])}


# --- un turno ------------------------------------------------------------------------


def file_di(nome: str) -> Path:
    return DATI / (f"immagini/{nome}.png" if nome in IMMAGINI else f"pagine/{nome}.html")


def turno(a: argparse.Namespace, nome: str, file: Path | None, testo: str, visione: bool = True) -> None:
    """Un turno su ``testo``, con ``file`` nel workspace. Senza ``visione`` l'harness
    si comporta come con un modello che non vede."""
    sys.path.insert(0, str(a.repo))
    import core
    from core import agent, prompts, sandbox, tools
    from core.ciclo import eventi, profilo
    from core.strumenti import attesa
    from server.stato import AppState

    assert Path(core.__file__).resolve().is_relative_to(a.repo.resolve())
    web = a.prova == "web"
    state = AppState()
    state.memories = []
    state.settings.update(IMPOSTAZIONI, api_base=a.api, docker_image=a.image, sandbox=a.sandbox)
    backend = state.backend()
    if file and not state.vision_enabled():
        raise SystemExit("Il server non dichiara la visione: la prova sulle immagini non misurerebbe niente.")
    if not visione:
        state.vision_enabled = lambda: False  # type: ignore[method-assign]
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tool-", ignore_cleanup_errors=True) as d:
        ws = Path(d).resolve()
        if file:
            shutil.copy(file, ws)
        state.settings["workspace_dir"] = str(ws)
        schema = [t for t in state.tools_schema(web) if t["function"]["name"] not in SENZA | ({"preview"} if web else set())]
        elenco = [t["function"]["name"] for t in schema]
        vista = {"vede_immagini": state.vision_enabled()} if hasattr(tools.ToolContext, "vede_immagini") else {}
        ctx = tools.ToolContext(
            workspace=str(ws), sandbox=a.sandbox, docker_image=a.image, sandbox_network=False, timeout_s=60,
            tool_consentiti=frozenset(elenco), soglia_background_s=attesa.SOGLIA_S, web_search_enabled=web, **vista)
        messaggi: list[dict[str, Any]] = [{"role": "user", "content": testo}]
        inizio, chiamate, fine = time.perf_counter(), [], None
        try:
            for ev in agent.run_turn(
                backend=backend, params=state.gen_params(), tools_schema=schema, tool_ctx=ctx, ui_messages=messaggi,
                system_prompt=profilo.prompt_per_watchdog(state.system_prompt(web), False),
                env_header=prompts.build_env_header(str(ws), tool_names=elenco, sandbox=a.sandbox),
                should_stop=lambda: time.perf_counter() - inizio > MAX_SECONDI,
                max_steps=60, profilo="capace", revisore=False, plan_gate=False, auto_preview=False,
                memoria_progetto=False, abilita_delega=False, **accettate(agent.run_turn, libreria_attiva=False),
            ):
                if isinstance(ev, eventi.ToolFinished):
                    chiamate.append({"nome": ev.name, "args": ev.args, "ok": ev.ok, "risultato": ev.result[:4000]})
                elif isinstance(ev, agent.AgentError):
                    chiamate.append({"nome": "errore del modello", "ok": False, "risultato": ev.message[:500]})
                elif isinstance(ev, agent.TurnFinished):
                    fine = ev
        finally:
            sandbox.stop(ws)
        assert fine is not None
        shutil.copytree(ws, a.out / "consegna", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".git", ".analisi"))
    risposta = next((str(m.get("content") or "") for m in reversed(messaggi)
                     if m.get("role") == "assistant" and not m.get("tool_calls")), "").rsplit("</think>", 1)[-1].strip()
    (a.out / "messaggi.json").write_text(json.dumps(messaggi, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (a.out / "turno.json").write_text(json.dumps({
        "compito": nome, "motivo": fine.reason, "passi": fine.steps, "secondi": round(time.perf_counter() - inizio, 1),
        "token": fine.telemetry["totals"].get("usage_output_tokens"), "tool": elenco, "chiamate": chiamate,
        "risposta": risposta}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def esegui(a: argparse.Namespace, d: Path, *comando: str) -> str | None:
    """Un turno in un processo suo, a server libero. Torna l'errore, se non e' valido."""
    shutil.rmtree(d, ignore_errors=True)
    for _ in range(60):
        if libero(a.api):
            break
        time.sleep(10)
    else:
        raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
    with tempfile.TemporaryDirectory(prefix="tool-cwd-", ignore_cleanup_errors=True) as cwd:
        try:
            r = subprocess.run(
                [sys.executable, *comando, "--api", a.api, "--image", a.image, "--sandbox", a.sandbox, "--out", str(d)],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=MAX_SECONDI + 600)
        except subprocess.TimeoutExpired:
            return "il turno non si e' chiuso"
    return None if r.returncode == 0 and (d / "turno.json").exists() else r.stderr[-1500:]


def racconta(d: Path) -> None:
    t, g = (json.loads((d / f).read_text(encoding="utf-8")) for f in ("turno.json", "giudizio.json"))
    print(f"{d.name:22} {'RIUSCITO' if g['ok'] else 'FALLITO '} {t['secondi']:6.0f}s {t['passi']:3} passi  "
          f"{' '.join(c['nome'] for c in t['chiamate'])}", flush=True)


def corri(a: argparse.Namespace) -> None:
    repo = {"vecchio": a.vecchio.resolve(), "nuovo": QUI.parent}
    a.out = a.out.resolve()
    a.out.mkdir(parents=True, exist_ok=True)
    for n, nome in enumerate(a.solo or nomi(a.prova)):
        for braccio in ("vecchio", "nuovo") if n % 2 == 0 else ("nuovo", "vecchio"):
            d = a.out / f"{nome}.{braccio}"
            if not (d / "turno.json").exists():
                errore = esegui(a, d, str(Path(__file__).resolve()), a.prova, "--figlio", nome, "--repo", str(repo[braccio]))
                if errore is not None:
                    print(f"{d.name}: NON VALIDO\n{errore}", flush=True)
                    continue
            if not (d / "giudizio.json").exists():
                (d / "giudizio.json").write_text(json.dumps(giudica(a.prova, nome, d), ensure_ascii=False), encoding="utf-8")
            racconta(d)
    esiti = {b: {p.name.rsplit(".", 1)[0]: json.loads(p.joinpath("giudizio.json").read_text(encoding="utf-8"))["ok"]
                 for p in a.out.glob(f"*.{b}") if (p / "giudizio.json").exists()} for b in repo}
    print(f"\n{a.prova}: main {sum(esiti['vecchio'].values())}/{len(esiti['vecchio'])}, "
          f"ramo {sum(esiti['nuovo'].values())}/{len(esiti['nuovo'])}")


# --- l'unione dei tool, dai turni della conferma -----------------------------------------


def misura(d: Path) -> dict[str, Any]:
    t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
    g = json.loads((d / "giudizio.json").read_text(encoding="utf-8"))
    eventi = [json.loads(r) for r in (d / "eventi.jsonl").read_text(encoding="utf-8").split("\n") if r]
    file = [e for e in eventi if e["tipo"] == "tool" and e["nome"] in ("read_file", "read_files", "edit_file", "edit_files")]
    return {"falliti": 1 - sum(e["ok"] for e in g) / max(1, len(g)), "secondi": t["secondi"], "passi": t["passi"],
            "token": t["output"] or 0, "file": len(file), "file_ko": sum(not e["ok"] for e in file),
            "modifiche": sum("edit" in e["nome"] for e in file),
            "modifiche_ko": sum("edit" in e["nome"] and not e["ok"] for e in file)}


def coppie_di(vecchi: Path, nuovi: Path) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    return {n.name: (misura(vecchi / n.name), misura(n)) for n in sorted(nuovi.glob("*.oggi"))
            if all((d / "giudizio.json").exists() for d in (n, vecchi / n.name))}


def unione(a: argparse.Namespace) -> None:
    coppie = []
    for nome, (x, y) in coppie_di(a.vecchi, a.out).items():
        coppie.append((x, y))
        print(f"{nome:22} falliti {x['falliti']:.3f} -> {y['falliti']:.3f} | minuti {x['secondi'] / 60:.1f} -> "
              f"{y['secondi'] / 60:.1f} | passi {x['passi']} -> {y['passi']} | modifiche rifiutate "
              f"{x['modifiche_ko']}/{x['modifiche']} -> {y['modifiche_ko']}/{y['modifiche']}")
    if not coppie:
        raise SystemExit("Nessuna coppia di turni finiti.")
    meglio = sum(y["falliti"] < x["falliti"] for x, y in coppie)
    peggio = sum(y["falliti"] > x["falliti"] for x, y in coppie)
    print(f"\n{len(coppie)} coppie | meglio {meglio}, peggio {peggio} | giusti "
          f"{sum(x['falliti'] == 0 for x, _ in coppie)} -> {sum(y['falliti'] == 0 for _, y in coppie)} | mediane: "
          + ", ".join(f"{k} {statistics.median(y[k] / x[k] for x, y in coppie if x[k]):.2f}" for k in ("secondi", "passi", "token"))
          + " | rifiutate " + " -> ".join(f"{sum(c[i]['file_ko'] for c in coppie)}/{sum(c[i]['file'] for c in coppie)}" for i in (0, 1)))


# I compiti della conferma, nel suo ordine; i turni di oggi si rifanno per quelli
# di posto pari, e per gli altri solo se il controllo non regge.
COMPITI_INTERI = ["foglio", "lavori", "difetti", "magazzino", "permessi", "cassa", "reti", "regex",
                  "formati", "binari", "agenda", "versioni"]


def controllo_regge(vecchi: Path, rifatti: Path) -> bool:
    coppie = list(coppie_di(vecchi, rifatti).values())
    if len(coppie) < len(COMPITI_INTERI) // 2:
        return False
    tempo = statistics.median(y["secondi"] / x["secondi"] for x, y in coppie)
    saldo = sum((y["falliti"] < x["falliti"]) - (y["falliti"] > x["falliti"]) for x, y in coppie)
    return 0.75 <= tempo <= 1.33 and -2 <= saldo <= 2


def tutto(a: argparse.Namespace) -> None:
    out, tool = a.out.resolve(), QUI.parent
    out.mkdir(parents=True, exist_ok=True)
    comuni = ["--api", a.api, "--image", a.image]

    def corri_uno(voce: str, *comando: str) -> None:
        for tentativo in range(2):
            (out / "stato.json").write_text(json.dumps(
                {"ora": time.strftime("%H:%M:%S"), "voce": voce, "tentativo": tentativo + 1}), encoding="utf-8")
            print(f"{time.strftime('%H:%M:%S')} {voce}", flush=True)
            r = subprocess.run([sys.executable, *comando, *comuni], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONUTF8": "1"})
            print(r.stdout[-6000:] + r.stderr[-1500:], flush=True)
            if r.returncode == 0 and "NON VALIDO" not in r.stdout:
                return

    def intero(compito: str, cartella: str, *repo: str) -> None:
        corri_uno(f"{cartella} {compito}", str(a.leggero.resolve() / "scripts" / "prova_campagna.py"), "conferma",
                  "--bracci", "oggi", *repo, "--solo", f"1_{compito}", "--out", str(out / cartella))

    for prova in [p for p in ("immagini", "web") if p not in a.salta]:
        corri_uno(prova, str(Path(__file__).resolve()), prova, "--vecchio", str(a.vecchio.resolve()), "--out", str(out / prova))
    for n, compito in enumerate(COMPITI_INTERI):
        turni = [("unione", "--repo", str(tool))]
        if n % 2 == 0:
            turni.insert(n // 2 % 2, ("rifatti",))
        for cartella, *repo in turni:
            intero(compito, cartella, *repo)
    regge = controllo_regge(a.vecchi, out / "rifatti")
    print(f"Il controllo {'regge' if regge else 'NON regge: rifaccio gli altri turni di oggi'}", flush=True)
    if not regge:
        for compito in COMPITI_INTERI[1::2]:
            intero(compito, "rifatti")
    for titolo, vecchi, nuovi in (("oggi rifatti contro conferma", a.vecchi, "rifatti"),
                                  ("ramo contro conferma", a.vecchi, "unione"), ("ramo contro rifatti", out / "rifatti", "unione")):
        print(f"\n== {titolo}")
        if coppie_di(vecchi, out / nuovi):
            unione(argparse.Namespace(vecchi=vecchi, out=out / nuovi))
    (out / "stato.json").write_text(json.dumps({"ora": time.strftime("%H:%M:%S"), "voce": "FINE", "regge": regge}), encoding="utf-8")
    print("FINE", flush=True)


def impronta(a: argparse.Namespace) -> str:
    """L'impronta di un turno ``oggi`` col codice della conferma: si arriva fino
    alla partenza del turno e ci si ferma li', prima di chiamare il modello."""
    repo = a.vecchio.resolve()
    sys.path[:0] = [str(repo), str(repo / "scripts")]
    sys.modules.pop("ab_affidabilita", None)
    import esperimento_difficile as base
    import harness_leggero
    from core import agent

    class Fermo(Exception):
        pass

    def fermati(**_: Any) -> Any:
        raise Fermo

    base.BRACCI.update(harness_leggero.BRACCI)
    agent.run_turn, vera = fermati, agent.run_turn
    # ``turno`` legge la firma di run_turn per sapere quali opzioni passare.
    fermati.__signature__ = __import__("inspect").signature(vera)  # type: ignore[attr-defined]
    with tempfile.TemporaryDirectory(prefix="impronta-", ignore_cleanup_errors=True) as d:
        # Le impostazioni salvate si leggono dalla cartella corrente: i turni
        # partono da una vuota, e questa deve fare lo stesso.
        os.chdir(d)
        try:
            base.turno(repo, "foglio", a.api, a.image, Path(d) / "x", braccio="oggi")
        except Fermo as e:
            tb = e.__traceback__
            while tb:
                if "impronta" in tb.tb_frame.f_locals:
                    return str(tb.tb_frame.f_locals["impronta"])
                tb = tb.tb_next
        finally:
            os.chdir(QUI)
    raise SystemExit("Il turno non e' arrivato alla partenza.")


# --- il controllo dal vivo ------------------------------------------------------------------


def controllo(a: argparse.Namespace) -> int:
    sys.path.insert(0, str(QUI.parent))
    from core.backend import LlamaCppBackend
    from core.strumenti.immagini import trova_browser
    from core.tools import ToolContext, dispatch

    esiti = {"browser": bool(trova_browser())}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        ctx = ToolContext(workspace=d, web_search_enabled=True, vede_immagini=True)
        shutil.copy(DATI / "pagine" / "listino.html", d)
        foto = json.loads(dispatch(ctx, "preview", {"action": "schermata", "path": "listino.html"}))
        esiti["schermata"] = foto.get("status") == "ok" or foto
        pagina = json.loads(dispatch(ctx, "web_fetch", {"url": f"{_NODE}/v22.0.0/api/fs.html"}))
        esiti["pagina web"] = pagina.get("status") == "ok" or pagina
        for domanda in ("Node.js fs.openAsBlob added in version", "PEP 735 dependency groups created"):
            r = json.loads(dispatch(ctx, "web_search", {"query": domanda}))
            esiti[f"ricerca: {domanda}"] = bool(r.get("results") or r.get("risultati")) or r
    if a.api:
        esiti["il modello vede"] = LlamaCppBackend(a.api).supports_vision(IMPOSTAZIONI["model_name"]) is True
    for nome, esito in esiti.items():
        print(f"{'ok ' if esito is True else 'NO '} {nome}" + ("" if esito in (True, False) else f": {str(esito)[:300]}"))
    return 0 if all(e is True for e in esiti.values()) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prova", choices=["controllo", "tutto", "impronta", "immagini", "web", "unione"])
    ap.add_argument("--vecchio", type=Path, help="checkout di main")
    ap.add_argument("--leggero", type=Path, help="checkout del codice della conferma, per tutto")
    ap.add_argument("--vecchi", type=Path, help="cartella della conferma, per unione")
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--sandbox", default="docker", help=argparse.SUPPRESS)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--solo", nargs="+")
    ap.add_argument("--salta", nargs="+", default=[], choices=["immagini", "web"], help="parti da non correre, per tutto")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--repo", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.prova == "controllo":
        return controllo(a)
    if a.prova == "impronta":
        if a.vecchio is None:
            ap.error("serve --vecchio")
        print(impronta(a))
        return 0
    if a.out is None or (a.prova == "unione" and a.vecchi is None):
        ap.error("servono --out e, per unione, --vecchi")
    if a.prova == "tutto":
        if not (a.vecchio and a.leggero and a.vecchi):
            ap.error("servono --vecchio, --leggero e --vecchi")
        tutto(a)
    elif a.prova == "unione":
        unione(a)
    elif a.figlio:
        turno(a, a.figlio, None if a.prova == "web" else file_di(a.figlio), compito(a.prova, a.figlio))
    elif a.vecchio is None:
        ap.error("serve --vecchio")
    else:
        sys.path.insert(1, str(QUI.parent))
        corri(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
