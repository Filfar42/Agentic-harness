"""La seconda richiesta sulla stessa conversazione: distillazione, archivio, riassunto.

    python scripts/prova_funzioni.py --api http://HOST:8090 --image IMMAGINE \\
        --conferma CARTELLA_DELLA_CONFERMA --base BRACCIO --out CARTELLA [--entro 12:00]

``distillazione``  la seconda richiesta sulla stessa conversazione, senza riassunti: niente,
                   distillato com'e' oggi, ragionamento intero.
``archivio``       la seconda richiesta con la conversazione che si riassume: riassunto e basta,
                   riassunto archiviato, archiviato piu' distillato (com'e' oggi).
``riassunto``      la conversazione tagliata una volta all'inizio della seconda richiesta: riassunto
                   del modello, scheda dell'harness senza modello, nessun taglio. Si chiede con
                   ``--fasi riassunto`` e vuole il ramo claude/project-thread-u1usm7-riassunto.

I protocolli sono docs/esperimenti/QUATTRO_FUNZIONI.md e docs/esperimenti/PROVA_RIASSUNTO.md.
Una richiesta alla volta, ogni corsa in un processo suo. Una corsa salvata non si rifa'.
``--riepilogo`` rilegge i risultati, ``--a-secco`` dice quali lavori userebbe.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

os.environ.setdefault("MAX_SECONDI", "1200")
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
import esperimento_difficile as base  # noqa: E402
import harness_leggero as leggero  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, libero  # noqa: E402

SECONDA = (
    "Prima di usarlo sul serio vorrei essere sicuro che il lavoro sia giusto. Rileggi la mia richiesta punto per "
    "punto, cerca i casi in cui il codice sbaglia ancora e correggili. Alla fine dimmi che cosa hai trovato e che "
    "cosa hai cambiato."
)
# Senza riassunti la domanda e' solo che cosa torna del ragionamento. Con i riassunti la
# soglia e' quella di serie dell'app (32.768): a quella di Filfar (98.304) un turno non ci arriva.
_INTERA = {"compact_history": False}
_RIASSUNTA = {"compact_history": True, "compact_max_tokens": 32768}
# La soglia di Filfar e del ramo del riassunto: dopo il taglio iniziale si ricompatta solo a 98.304.
_TAGLIATA = {"compact_history": True, "compact_max_tokens": 98304}
_LIBRERIA = {"libreria_attiva": True, "estratto_pensiero": False}
_DISTILLA = {"libreria_attiva": True, "estratto_pensiero": True}
MODI: dict[str, dict[str, dict[str, Any]]] = {
    "distillazione": {
        "niente": {"ciclo": _INTERA},
        "distillato": {"ciclo": {**_INTERA, **_DISTILLA}, "estratti": True},
        "intero": {"ciclo": {**_INTERA, "rendi_pensiero": True}, "tutto": True},
    },
    "archivio": {
        "riassunto": {"ciclo": _RIASSUNTA},
        "archiviato": {"ciclo": {**_RIASSUNTA, **_LIBRERIA}},
        "archiviato_distillato": {"ciclo": {**_RIASSUNTA, **_DISTILLA}, "estratti": True},
    },
    "riassunto": {
        "modello": {"ciclo": _TAGLIATA, "taglio": "modello"},
        "scheda": {"ciclo": _TAGLIATA, "taglio": "scheda"},
        "nessuno": {"ciclo": _INTERA},
    },
}
QUANTI = {"distillazione": 8, "archivio": 8, "riassunto": 8}
# (fase, senza, con): le coppie che misurano ogni funzione.
CONFRONTI = {
    "distillazione": [("distillazione", "niente", "distillato"), ("archivio", "archiviato", "archiviato_distillato")],
    "ragionamento intero": [("distillazione", "niente", "intero")],
    "archivio": [("archivio", "riassunto", "archiviato")],
    "scheda al posto del riassunto": [("riassunto", "modello", "scheda")],
    "nessun taglio al posto del riassunto": [("riassunto", "modello", "nessuno")],
    "nessun taglio al posto della scheda": [("riassunto", "scheda", "nessuno")],
}


def leggi(f: Path) -> Any:
    return json.loads(f.read_text(encoding="utf-8"))


def conferma(a: argparse.Namespace, compito: str, braccio: str = "") -> Path:
    return a.conferma / f"1-1_{compito}.{braccio or a.base}"


def per_durata(a: argparse.Namespace) -> list[str]:
    """I compiti della conferma dal piu' breve, col tempo mediano sui quattro modi."""
    def tempo(c: str) -> float:
        return statistics.median(leggi(conferma(a, c, b) / "turno.json")["secondi"] for b in leggero.BRACCI)
    return sorted(leggero.COMPITI_INTERI, key=tempo)


def lunghezza(d: Path) -> int:
    """Il prompt piu' lungo di una corsa, in token contati dal server."""
    return max((c.get("usage") or {}).get("prompt_tokens") or 0 for c in leggi(d / "telemetria.json")["calls"]
               if c.get("purpose") == "main")


def compiti(a: argparse.Namespace, fase: str) -> list[str]:
    """Quali lavori: la regola e' scritta nel protocollo, qui non c'e' scelta a mano."""
    from core.pensiero import MIN_CHARS_PENSIERO, blocchi_del_punto

    if fase == "riassunto":
        def finito(c: str) -> bool:
            d = conferma(a, c)
            return (d / "consegna" / controlla.MODULI[c]).is_file() and not leggi(d / "turno.json")["tempo_finito"]
        return sorted(filter(finito, leggero.COMPITI_INTERI), key=lambda c: -lunghezza(conferma(a, c)))[:QUANTI[fase]]

    def adatto(c: str) -> bool:
        d = conferma(a, c)
        messaggi = leggi(d / "messaggi.json")
        punti = {str((m.get("think") or {}).get("punto") or "") for m in messaggi} - {""}
        return (d / "consegna" / controlla.MODULI[c]).is_file() and not leggi(d / "turno.json")["tempo_finito"] \
            and any(sum(map(len, blocchi_del_punto(messaggi, p))) >= MIN_CHARS_PENSIERO for p in punti)

    adatti = [c for c in per_durata(a) if adatto(c)]
    sbagliati = [c for c in adatti if not all(e["ok"] for e in leggi(conferma(a, c) / "giudizio.json"))]
    return (sbagliati + [c for c in adatti if c not in sbagliati])[:QUANTI[fase]]


def solo_il_piano(tools: Any) -> Any:
    """Un ``dispatch`` che di una conversazione registrata rifa' solo il piano: i file sono gia' quelli finali."""
    vero = tools.dispatch
    return lambda ctx, nome, args: vero(ctx, nome, args) if nome == "manage_plan" else ""


def distilla(a: argparse.Namespace, compito: str) -> None:
    """Gli estratti che l'app avrebbe scritto alla fine della prima richiesta, una volta per lavoro."""
    from core import pensiero, tools
    from server.stato import AppState

    messaggi = leggi(conferma(a, compito) / "messaggi.json")
    state = AppState()
    state.settings.update(IMPOSTAZIONI, api_base=a.api, docker_image=a.image)
    righe = []
    with tempfile.TemporaryDirectory(prefix="est-") as d:
        ctx = tools.ToolContext(workspace=d)
        rifai = solo_il_piano(tools)
        for m in messaggi:
            for c in m.get("tool_calls") or []:
                rifai(ctx, c["function"]["name"], json.loads(c["function"]["arguments"]))
        for p in ctx.punti_chiusi:
            blocchi = pensiero.blocchi_del_punto(messaggi, p["id"])
            inizio = time.perf_counter()
            testo = pensiero.estrai(blocchi, punto=p["text"], backend=state.backend(), params=state.gen_params())
            righe.append({**p, "caratteri": sum(map(len, blocchi)), "secondi": round(time.perf_counter() - inizio, 1),
                          "estratto": testo})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(righe, ensure_ascii=False, indent=1), encoding="utf-8")


def scheda(piano: Any) -> str:
    """Quello che l'harness sa da solo del lavoro fatto, nel formato del riassunto. Richieste
    dell'utente, file scritti ed esiti dei test li aggiunge gia' il messaggio, con qualunque riassunto."""
    chiusi = [" ".join(f"{p.text} ({'saltato' if p.status == 'skipped' else 'chiuso'}). {p.note}".split()) for p in (piano.closed_steps if piano else [])]
    aperti = [" ".join(p.text.split()) for p in (piano.open_steps if piano else [])]
    righe = ["FATTO:", *(f"- {r}" for r in chiusi or ["nessun punto del piano chiuso"])]
    return "\n".join(righe + (["", "APERTO:", *(f"- {r}" for r in aperti)] if aperti else []))


def taglia(kw: dict[str, Any], come: str) -> Any:
    """Il taglio che l'app farebbe se la soglia scattasse adesso, con la stessa coda per tutti."""
    from core import compaction, config
    from core.ciclo import cronologia, eventi

    if not hasattr(compaction, "senza_stato"):
        raise SystemExit("Questo codice ripete lo stato nel riassunto: serve il ramo claude/project-thread-u1usm7-riassunto.")
    if come == "scheda":
        # Per tutto il turno: se la soglia scatta di nuovo, scrive ancora l'harness.
        cronologia.costruisci_riassunto = lambda *_a, **_k: scheda(kw["tool_ctx"].plan)
    messaggi, params = kw["ui_messages"], kw["params"]
    budgets = config.budgets_for(params.num_ctx, _TAGLIATA["compact_max_tokens"])

    def token() -> int:
        from core import agent
        return cronologia.estimate_messages_tokens(agent.build_api_messages(
            messaggi, system_prompt=kw["system_prompt"], env_header=kw["env_header"], strip_thinking=True, budgets=budgets))

    prima, limita = token(), compaction.limita_stato_attivo
    # Senza archivio l'app rinuncia al taglio quando vincoli e cose aperte superano il tetto
    # (e' successo in ``lavori``): in questo taglio restano interi.
    compaction.limita_stato_attivo = lambda stato, *_a, **_k: stato
    try:
        esito = cronologia.compatta_cronologia(
            messaggi, backend=kw["backend"], params=params, budgets=budgets, strip_thinking=True,
            finestra=int(prima / config.HISTORY_COMPACT_THRESHOLD), should_stop=kw.get("should_stop"))
    finally:
        compaction.limita_stato_attivo = limita
    if esito is None:
        raise SystemExit("Il taglio non e' riuscito: la corsa non vale.")
    return eventi.HistoryCompacted(messages=esito.messaggi_prima, tokens_before=prima, tokens_after=token(),
                                   summary=esito.riassunto)


def aggancia(modo: dict[str, Any], estratti: list[dict[str, Any]]) -> None:
    """Prepara il secondo turno: piano di allora, estratti sul disco, ragionamento vecchio se il modo lo vuole."""
    from core import agent, libreria, tools

    dispatch, run_turn, costruisci = tools.dispatch, agent.run_turn, agent.build_api_messages

    @functools.wraps(run_turn)
    def primo(**kw: Any) -> Any:
        # Una volta sola: i sotto-turni (il revisore) devono trovare quelli veri.
        tools.dispatch, agent.run_turn = dispatch, run_turn
        ctx = kw["tool_ctx"]
        ctx.punti_chiusi.clear()
        for e in estratti:
            if e["estratto"]:
                libreria.archivia_estratto(ctx.base, punto=e["text"], estratto=e["estratto"], saltato=e["saltato"])
        if modo.get("taglio"):
            yield taglia(kw, modo["taglio"])
        yield from run_turn(**kw)

    def tutto(messaggi: Any, **kw: Any) -> Any:
        # Il ragionamento reso parte dall'ultima richiesta visibile: con le precedenti
        # nascoste (qui soltanto) parte dalla prima. Il testo inviato non cambia.
        visibili = [i for i, m in enumerate(messaggi) if m.get("role") == "user" and not m.get("hidden")]
        return costruisci([{**m, "hidden": True} if i in visibili[1:] else m for i, m in enumerate(messaggi)], **kw)

    tools.dispatch, agent.run_turn = solo_il_piano(tools), primo
    if modo.get("tutto"):
        agent.build_api_messages = tutto


def figlio(a: argparse.Namespace) -> None:
    fase, compito, nome = a.figlio.split("/")
    if fase == "estratti":
        distilla(a, compito)
        return
    modo, di_base = MODI[fase][nome], base.BRACCI[a.base]
    base.BRACCI["prova"] = {**di_base, **{k: {**di_base.get(k, {}), **modo.get(k, {})} for k in ("ciclo", "ctx")}}
    prima = conferma(a, compito)
    aggancia(modo, leggi(a.out.parent / "estratti" / f"{compito}.json") if modo.get("estratti") else [])
    base.turno(a.repo, compito, a.api, a.image, a.out, braccio="prova", partenza=prima / "consegna",
               cronologia=[*leggi(prima / "messaggi.json"), {"role": "user", "content": SECONDA}])


def misura(d: Path) -> dict[str, Any]:
    t, g = leggi(d / "turno.json"), leggi(d / "giudizio.json")
    uso = [c.get("usage") or {} for c in leggi(d / "telemetria.json")["calls"]]
    eventi = [json.loads(r) for r in (d / "eventi.jsonl").read_text(encoding="utf-8").split("\n") if r]
    nomi = [e["nome"] for e in eventi if e["tipo"] == "tool"]
    return {"rossi": sum(not e["ok"] for e in g) / len(g), "falliti": sum(not e["ok"] for e in g), "casi": len(g),
            "secondi": t["secondi"], "passi": t["passi"], "motivo": t["motivo"],
            "token": sum(u.get("completion_tokens") or 0 for u in uso), "ingresso": sum(u.get("prompt_tokens") or 0 for u in uso),
            "letture": sum(n in ("read_file", "read_files", "search_files") for n in nomi),
            "riassunti": sum(e["tipo"] == "compattata" for e in eventi)}


def riepilogo(a: argparse.Namespace) -> None:
    fatte: dict[tuple[str, str, str], dict[str, Any]] = {}
    for fase in a.fasi:
        modi = MODI[fase]
        for c in compiti(a, fase):
            prima = misura(conferma(a, c))
            print(f"{fase} {c:10} {'prima':22} {prima['falliti']}/{prima['casi']}  {prima['secondi']:.0f}s {prima['passi']} passi")
            for m in modi:
                d = a.out / f"{fase}-{c}.{m}"
                if (d / "turno.json").exists() and (d / "giudizio.json").exists():
                    x = fatte[fase, c, m] = misura(d)
                    print(f"{fase} {c:10} {m:22} {x['falliti']}/{x['casi']}  {x['secondi']:.0f}s {x['passi']} passi  "
                          f"{x['token']} token scritti, {x['ingresso']} letti, letture {x['letture']}, "
                          f"riassunti {x['riassunti']}  {x['motivo']}")
    for nome, confronti in CONFRONTI.items():
        coppie = [(fatte[f, c, s], x) for f, s, con in confronti for (ff, c, m), x in fatte.items()
                  if ff == f and m == con and (f, c, s) in fatte]
        if coppie:
            print(f"\n{nome}: {len(coppie)} coppie, casi falliti: meglio {sum(y['rossi'] < x['rossi'] for x, y in coppie)}, "
                  f"peggio {sum(y['rossi'] > x['rossi'] for x, y in coppie)}, pari {sum(y['rossi'] == x['rossi'] for x, y in coppie)}; "
                  f"giusti {sum(not x['falliti'] for x, _ in coppie)} -> {sum(not y['falliti'] for _, y in coppie)}; rapporti mediani: "
                  + ", ".join(f"{k} {statistics.median(y[k] / max(1, x[k]) for x, y in coppie):.2f}"
                              for k in ("secondi", "passi", "token", "ingresso")))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=QUI.parent)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--conferma", type=Path, required=True)
    ap.add_argument("--base", choices=list(leggero.BRACCI), required=True, help="il braccio della conferma da cui si parte")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fasi", nargs="+", choices=list(MODI), default=["distillazione", "archivio"])
    ap.add_argument("--entro", default="", metavar="HH:MM", help="dopo quest'ora non comincia un altro lavoro")
    ap.add_argument("--riepilogo", action="store_true")
    ap.add_argument("--a-secco", action="store_true")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.repo, a.out, a.conferma = a.repo.resolve(), a.out.resolve(), a.conferma.resolve()
    base.BRACCI.update(leggero.BRACCI)
    sys.path.insert(0, str(a.repo))
    if a.figlio:
        figlio(a)
        return 0
    if a.a_secco:
        for fase in a.fasi:
            print(fase, list(MODI[fase]), compiti(a, fase))
        return 0
    if a.riepilogo:
        riepilogo(a)
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    limite = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + a.entro, "%Y-%m-%d %H:%M")) if a.entro else float("inf")
    giudizi, inizio = ThreadPoolExecutor(1), time.time()

    def lancia(voce: str, uscita: Path, prodotto: Path) -> bool:
        attese = 0
        while not libero(a.api):
            attese += 1
            if attese > 60:
                raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo.")
            time.sleep(10)
        with tempfile.TemporaryDirectory(prefix="funzioni-") as cwd:
            r = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--figlio", voce, "--repo", str(a.repo), "--api", a.api,
                 "--image", a.image, "--conferma", str(a.conferma), "--base", a.base, "--out", str(uscita)],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=base.MAX_SECONDI + 900)
        if r.returncode or not prodotto.exists():
            print(f"{voce}: NON VALIDO\n{r.stderr[-1500:]}", flush=True)
            return False
        return True

    def giudica(d: Path, compito: str) -> None:
        if not (d / "giudizio.json").exists():
            (d / "giudizio.json").write_text(
                json.dumps(controlla.giudica(compito, d / "consegna", a.image), ensure_ascii=False), encoding="utf-8")

    for fase in a.fasi:
        for n, compito in enumerate(compiti(a, fase)):
            # Il limite vale per il lavoro intero: un lavoro ha tutti i suoi modi o nessuno.
            if time.time() > limite:
                print(f"{fase} {compito}: oltre le {a.entro}, non comincia", flush=True)
                continue
            estratti = a.out / "estratti" / f"{compito}.json"
            servono = any(m.get("estratti") for m in MODI[fase].values())
            if servono and not estratti.exists() and not lancia(f"estratti/{compito}/", estratti, estratti):
                continue
            for modo in leggero.ruota(list(MODI[fase]), n):
                d = a.out / f"{fase}-{compito}.{modo}"
                if not (d / "turno.json").exists():
                    shutil.rmtree(d, ignore_errors=True)
                    if not lancia(f"{fase}/{compito}/{modo}", d, d / "turno.json"):
                        continue
                    if leggi(d / "turno.json")["guasto_server"]:
                        print(f"{d.name}: NON VALIDO, guasto del server", flush=True)
                        d.rename(d.with_name(f"guasto-{int(time.time())}-{d.name}"))
                        continue
                giudizi.submit(giudica, d, compito)
                print(f"{time.time() - inizio:6.0f}s  {d.name}", flush=True)
    giudizi.shutdown()
    riepilogo(a)
    print("FINE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
