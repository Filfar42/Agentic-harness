"""E1: il controllo per regole contro una frase sola. Piano, turni, analisi.

Il protocollo, con la regola di decisione scritta prima dei dati, e' in
``docs/esperimenti/E1_REGOLE_E_PROGRAMMA_VERO.md``. I bracci sono in
``esperimento_difficile.BRACCI`` e girano tutti sullo stesso commit.

    python scripts/esperimento_regole.py piano    --fase conferma
    python scripts/esperimento_regole.py esegui   --fase conferma --api http://HOST:8090 --image IMMAGINE --out CARTELLA
    python scripts/esperimento_regole.py curva    --image IMMAGINE --out CARTELLA
    python scripts/esperimento_regole.py analizza --out CARTELLA

``piano`` non tocca niente. ``esegui`` riprende da dove era rimasto, e si ferma
se qualcosa che doveva restare fermo e' cambiato.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent
sys.path[:0] = [str(QUI), str(QUI / "compiti_difficili")]
import controlla  # noqa: E402
import esperimento_difficile as difficile  # noqa: E402
from ab_affidabilita import IMPOSTAZIONI, SENZA, libero  # noqa: E402

SEME = 20261224
# La prova corta confronta A e C; ``--con-frase`` aggiunge B in ogni blocco.
BRACCI = ("A", "C")
CON_FRASE = ("A", "B", "C")
# Da questi compiti e' nato il controllo: si guardano, non decidono.
SVILUPPO = ("regex", "toml", "sql", "interprete", "foglio", "lavori", "difetti")
# Mai mostrati al modello prima di E1. Ne servono ``MIN_CONFERMA``.
CONFERMA = ("parole", "acapo", "binari", "disponi", "decimali", "configura", "reti", "differenze",
            "borsa", "classifica", "cassa", "parcheggio", "versioni", "permessi", "orari", "agenda", "prestito")
MIN_CONFERMA = 12
# Usciti dalla conferma il 28/12/2026: la misura da 36 turni li ha gia' provati
# con e senza il controllo, e i risultati sono stati visti prima di decidere.
GIA_VISTI = ("formati", "csvmini", "magazzino")
CON_RIFERIMENTO = frozenset({"regex", "toml", "sql", "interprete", "formati", "csvmini", "parole", "acapo", "binari",
                             "disponi", "decimali", "configura", "reti", "differenze"})
TAGLIO_DI_PRIMA = 2_000

# La regola di decisione (protocollo, sezione 6). Non si tocca dopo il primo turno.
RIP = {1: 1, 2: 2}              # sguardo -> ripetizioni
ALFA = {1: 0.01, 2: 0.04}       # per sguardo: 0,05 in tutto
MIN_RIDUZIONE = 0.20
MAX_PERDITA_PUNTI = 1.0
MAX_FALSI_ALLARMI = 0.05        # dal secondo sguardo: al primo ne basterebbe uno su 17
QUOTA_FRASE = 2 / 3
BUDGET_MIN = (10, 20, 40, 60)

# Cio' che Basalt e llama-server dicono della propria configurazione.
TRATTI_SERVER = frozenset({
    "version", "commit", "build_info", "model_path", "total_slots", "quant", "kv", "kv_dtype", "kv_format",
    "spec", "mtp_max", "lookup", "batch_slots", "slot_cache", "continuous", "n_ctx", "elastic", "slot0_solo",
    "gpu_weight_bytes"})
ATTESA_SERVER_S = 8 * 3600      # una notte senza rete non deve buttare la prova
TENTATIVI = 5


# --- piano -------------------------------------------------------------------


def richiesta(compito: str) -> str:
    return (QUI / "compiti_difficili" / compito / "richiesta.md").read_text(encoding="utf-8").strip()


def piano(compiti: tuple[str, ...], rip: int, *, con_a0: bool = False,
          scelti: tuple[str, ...] = BRACCI) -> list[tuple[int, str, str]]:
    """``(ripetizione, compito, braccio)``: un blocco per compito e ripetizione, ordine a caso.

    I turni di una ripetizione non dipendono da quante se ne fanno: l'estensione
    aggiunge blocchi in fondo e non cambia i primi.
    """
    turni = []
    for r in range(1, rip + 1):
        caso = random.Random(f"{SEME}-{r}")
        for compito in caso.sample(compiti, len(compiti)):
            # Si mescolano sempre tutti e tre: con o senza la frase, A e C hanno lo stesso ordine.
            bracci = [b for b in caso.sample(CON_FRASE, len(CON_FRASE)) if b in scelti]
            if con_a0 and len(richiesta(compito)) > TAGLIO_DI_PRIMA:
                # Da un'altra sequenza: con o senza A0, il resto del piano e' lo stesso.
                bracci.insert(random.Random(f"{SEME}-{r}-{compito}").randrange(len(bracci) + 1), "A0")
            turni += [(r, compito, b) for b in bracci]
    return turni


# --- turni -------------------------------------------------------------------


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(RADICE), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def c_e_tempo(adesso: datetime, fino_alle: datetime | None) -> bool:
    """Un turno parte solo se, anche usando tutto il suo tempo, finisce prima dell'ora data."""
    return fino_alle is None or adesso + timedelta(seconds=difficile.MAX_SECONDI) <= fino_alle


def prossima(ora: str, adesso: datetime) -> datetime:
    """La prossima volta che l'orologio segna ``HH:MM``."""
    h, m = map(int, ora.split(":"))
    q = adesso.replace(hour=h, minute=m, second=0, microsecond=0)
    return q if q > adesso else q + timedelta(days=1)


def tratti(dato: Any, nomi: frozenset[str] = TRATTI_SERVER) -> dict[str, Any]:
    """I valori fissi del server, dovunque stiano nella risposta: i contatori restano fuori."""
    trovati: dict[str, Any] = {}
    for k, v in dato.items() if isinstance(dato, dict) else ():
        if isinstance(v, dict):
            trovati = {**tratti(v, nomi), **trovati}
        elif k in nomi:
            trovati[k] = v
    return trovati


def congelato(compiti: tuple[str, ...], api: str, immagine: str, scelti: tuple[str, ...]) -> dict[str, Any]:
    """Tutto cio' che deve restare uguale dal primo all'ultimo turno."""
    import httpx

    if _git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Ci sono modifiche non salvate in git: il commit non direbbe che codice gira.")
    impronta = hashlib.sha256()
    for nome in ("comune.py", *sorted(compiti)):
        p = QUI / "compiti_difficili" / nome
        for f in [p] if p.is_file() else sorted(p.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                impronta.update(f.relative_to(QUI).as_posix().encode() + b"\0" + f.read_bytes())
    base = api.rstrip("/")
    try:
        modelli = httpx.get(base + "/v1/models", timeout=20).raise_for_status().json()
        fissi: dict[str, Any] = {}
        for via in ("/props", "/v1/status", "/health"):
            risposta = httpx.get(base + via, timeout=20)
            if risposta.status_code != 404:
                fissi[via] = tratti(risposta.raise_for_status().json())
        # Basalt: KV, quantizzazione, commit e speculativa stanno solo qui, sotto
        # "engine"; accanto, con gli stessi nomi, ci sono dei contatori.
        risposta = httpx.get(base + "/metrics", timeout=20)
        if "json" in risposta.headers.get("content-type", ""):
            fissi["/metrics"] = tratti(risposta.raise_for_status().json().get("engine"))
    except (httpx.HTTPError, ValueError) as exc:
        raise SystemExit(f"Non riesco a leggere la configurazione del server: {exc}") from exc
    immagine_id = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", immagine],
                                 capture_output=True, text=True, check=True).stdout.strip()
    return {
        "commit": _git("rev-parse", "HEAD"), "immagine": immagine_id, "compiti": sorted(compiti),
        "impronta_compiti": impronta.hexdigest(), "impostazioni": IMPOSTAZIONI, "senza": sorted(SENZA),
        "max_secondi": difficile.MAX_SECONDI, "max_passi": difficile.MAX_PASSI, "bracci": difficile.BRACCI, "scelti": list(scelti),
        "seme": SEME,
        "server": {"modelli": sorted(str(m.get("id")) for m in modelli.get("data", [])),
                   **fissi},
    }


def differenze(prima: dict[str, Any], adesso: dict[str, Any]) -> list[str]:
    adesso = json.loads(json.dumps(adesso))
    return [k for k in sorted({*prima, *adesso}) if prima.get(k) != adesso.get(k)]


def _aspetta(api: str, fino_alle: datetime | None) -> bool:
    """Aspetta che il server sia libero; ``False`` se intanto non c'e' piu' tempo per un turno."""
    inizio = time.monotonic()
    while c_e_tempo(datetime.now(), fino_alle):
        if libero(api):
            return True
        if time.monotonic() - inizio > ATTESA_SERVER_S:
            raise SystemExit("Il server resta occupato o irraggiungibile: mi fermo, i turni fatti sono salvati.")
        time.sleep(10)
    return False


def _un_turno(compito: str, braccio: str, api: str, immagine: str, d: Path) -> str:
    """``""`` se il turno vale, altrimenti perche' non vale (guasto del server o dell'esecutore)."""
    with tempfile.TemporaryDirectory(prefix="e1-cwd-") as cwd:
        try:
            r = subprocess.run(
                [sys.executable, str(QUI / "esperimento_difficile.py"), "--figlio", compito, "--braccio", braccio,
                 "--repo", str(RADICE), "--api", api, "--image", immagine, "--out", str(d)],
                cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}, timeout=difficile.MAX_SECONDI + 1800)
        except subprocess.TimeoutExpired:
            return "il processo del turno non e' finito"
    if r.returncode or not (d / "turno.json").exists():
        return (r.stderr or "nessun esito")[-1500:]
    t = json.loads((d / "turno.json").read_text(encoding="utf-8"))
    return f"guasto del server: {t['errori'][-1]['testo']}" if t["guasto_server"] else ""


def esegui(a: argparse.Namespace, compiti: tuple[str, ...]) -> None:
    if a.fase == "conferma" and len(compiti) < MIN_CONFERMA:
        raise SystemExit(f"I compiti di conferma sono {len(compiti)} e ne servono {MIN_CONFERMA}: "
                         "con meno la prova non puo' decidere (protocollo, sezione 3).")
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fermo, adesso = out / "congelato.json", congelato(compiti, a.api, a.image, a.scelti)
    if fermo.exists():
        cambiati = differenze(json.loads(fermo.read_text(encoding="utf-8")), adesso)
        if cambiati:
            raise SystemExit(f"Dal primo turno e' cambiato: {', '.join(cambiati)}. I turni non sarebbero confrontabili.")
    else:
        fermo.write_text(json.dumps(adesso, ensure_ascii=False, indent=1), encoding="utf-8")
    fino_alle = prossima(a.fino_alle, datetime.now()) if a.fino_alle else None
    for r, compito, braccio in piano(compiti, a.rip, con_a0=a.con_a0, scelti=a.scelti):
        d = out / f"{r}_{compito}_{braccio}"
        if not (d / "giudizio.json").exists():
            if not (d / "turno.json").exists() or json.loads(
                    (d / "turno.json").read_text(encoding="utf-8"))["guasto_server"]:
                for tentativo in range(1, TENTATIVI + 1):
                    if not _aspetta(a.api, fino_alle):
                        print(f"Mi fermo: un altro turno potrebbe finire dopo le {a.fino_alle}. "
                              "Lo stesso comando riprende da qui.", flush=True)
                        return
                    if d.exists():
                        # Un turno guasto non si cancella: si conta a parte.
                        scarti = out / "scartati"
                        scarti.mkdir(exist_ok=True)
                        d.rename(scarti / f"{d.name}_{len(list(scarti.glob(d.name + '_*'))) + 1}")
                    guasto = _un_turno(compito, braccio, a.api, a.image, d)
                    if not guasto:
                        break
                    print(f"{d.name}: NON VALIDO ({tentativo} di {TENTATIVI})\n{guasto}", flush=True)
                    time.sleep(60)
                else:
                    raise SystemExit(f"{TENTATIVI} guasti di fila sullo stesso turno: prima va sistemato il server.")
            g = controlla.giudica(compito, d / "consegna", a.image)
            if [e["categoria"] for e in g] == ["giudice"] and not a.accetta_giudice_rotto:
                raise SystemExit(f"{d.name}: il giudice non e' arrivato in fondo: {g[0]['dettaglio'][-600:]}\n"
                                 "Se e' colpa della consegna, rilancia con --accetta-giudice-rotto.")
            (d / "giudizio.json").write_text(json.dumps(g, ensure_ascii=False, indent=0), encoding="utf-8")
        print(difficile.riga(d), flush=True)


# --- analisi -----------------------------------------------------------------


def punti(giudizio: list[dict[str, Any]]) -> float:
    return 100 * sum(e["ok"] for e in giudizio) / len(giudizio)


def leggi(cartella: Path) -> list[dict[str, Any]]:
    """Un turno per riga, con le misure del protocollo."""
    righe = []
    for f in sorted(cartella.glob("*/giudizio.json")):
        rip, compito, braccio = f.parent.name.split("_")
        t = json.loads((f.parent / "turno.json").read_text(encoding="utf-8"))
        g = json.loads(f.read_text(encoding="utf-8"))
        riuscito = all(e["ok"] for e in g) and t["fissi_intatti"]
        curva = f.with_name("curva.json")
        righe.append({
            "rip": int(rip), "compito": compito, "braccio": braccio, "punti": punti(g), "riuscito": riuscito,
            "falso_successo": t["dichiarato"] and not riuscito, "falso_allarme": riuscito and not t["dichiarato"] and not t["tempo_finito"],
            "tempo_finito": t["tempo_finito"], "secondi": t["secondi"], "input": t["input"] or 0,
            "output": t["output"] or 0, "cache": t["cache"] or 0, "impronta": t["impronta"],
            "solleciti": t["solleciti"], "curva": json.loads(curva.read_text(encoding="utf-8")) if curva.exists() else {},
        })
    return righe


def tasso(righe: list[dict[str, Any]], braccio: str, campo: str) -> float:
    return statistics.mean(float(r[campo]) for r in righe if r["braccio"] == braccio)


def per_compito(righe: list[dict[str, Any]], a: str, b: str, campo: str) -> list[float]:
    """``a - b`` per ogni compito, sommato sulle ripetizioni."""
    diff: dict[str, float] = {}
    for r in righe:
        if r["braccio"] in (a, b):
            diff[r["compito"]] = diff.get(r["compito"], 0) + (1 if r["braccio"] == a else -1) * r[campo]
    return [diff[c] for c in sorted(diff)]


def p_permutazione(diff: list[float]) -> float:
    """Permutazione appaiata esatta, a due code: per ogni compito il segno puo' girarsi.

    ``diff`` sono conteggi interi, quindi le somme possibili sono poche anche
    con molti compiti e non serve estrarle a caso.
    """
    somme = {0: 1}
    for d in map(round, diff):
        nuove: dict[int, int] = {}
        for s, n in somme.items():
            for v in (s + d, s - d):
                nuove[v] = nuove.get(v, 0) + n
        somme = nuove
    visto = abs(sum(map(round, diff)))
    return sum(n for s, n in somme.items() if abs(s) >= visto) / 2 ** len(diff)


def intervallo(diff: list[float], rip: int, giri: int = 10_000) -> tuple[float, float]:
    """Intervallo al 95% della differenza media, ricampionando i compiti."""
    caso, n = random.Random(SEME), len(diff)
    medie = sorted(sum(caso.choices(diff, k=n)) / n / rip for _ in range(giri))
    return medie[int(giri * .025)], medie[int(giri * .975) - 1]


def mancanti(righe: list[dict[str, Any]], compiti: tuple[str, ...], rip: int,
             scelti: tuple[str, ...] = BRACCI) -> list[str]:
    fatti = {(r["rip"], r["compito"], r["braccio"]) for r in righe}
    return [f"{r}_{c}_{b}" for r, c, b in piano(compiti, rip, scelti=scelti) if (r, c, b) not in fatti]


def confronto(righe: list[dict[str, Any]], a: str, b: str, rip: int) -> dict[str, Any]:
    diff = per_compito(righe, a, b, "falso_successo")
    # Un turno fallito e fermato dal tempo non dichiara niente: qui conta come un falso successo.
    severo = [{**r, "falso_successo": r["falso_successo"] or (r["tempo_finito"] and not r["riuscito"])} for r in righe]
    return {"riduzione": sum(diff) / len(diff) / rip, "intervallo": intervallo(diff, rip), "p": p_permutazione(diff),
            "riduzione_severa": tasso(severo, a, "falso_successo") - tasso(severo, b, "falso_successo"),
            "punti": tasso(righe, b, "punti") - tasso(righe, a, "punti"),
            "punti_intervallo": intervallo(per_compito(righe, b, a, "punti"), rip)}


def decidi(righe: list[dict[str, Any]], sguardo: int) -> tuple[str, str, dict[str, dict[str, Any]]]:
    """``(esito, perche', confronti)`` secondo la sezione 6 del protocollo."""
    rip = RIP[sguardo]
    c = {"C contro A": confronto(righe, "A", "C", rip)}
    frase = any(r["braccio"] == "B" for r in righe)
    if frase:
        # Descrittivi: la decisione sulla frase e' un rapporto fra riduzioni, non un altro test.
        c |= {"C contro B": confronto(righe, "B", "C", rip), "B contro A": confronto(righe, "A", "B", rip)}
    ca = c["C contro A"]

    def costi_ok(conf: dict[str, Any], braccio: str) -> bool:
        return conf["punti"] >= -MAX_PERDITA_PUNTI and (
            sguardo == 1 or tasso(righe, braccio, "falso_allarme") <= MAX_FALSI_ALLARMI)

    if ca["riduzione"] <= 0:
        return "NO-GO", "Il controllo per regole non riduce i falsi successi.", c
    if ca["riduzione_severa"] <= 0:
        return "NO-GO", "La riduzione viene solo dai turni finiti per tempo.", c
    if sguardo == 2 and not costi_ok(ca, "C"):
        return "NO-GO", "I falsi successi calano, ma il punteggio o i falsi allarmi superano il limite.", c
    if ca["riduzione"] >= MIN_RIDUZIONE and ca["intervallo"][0] > 0 and ca["p"] <= ALFA[sguardo] and costi_ok(ca, "C"):
        if not frase:
            return "GO al controllo per regole", "Resta da provare se basta la frase: qui non c'era.", c
        ba = c["B contro A"]
        if ba["riduzione"] >= QUOTA_FRASE * ca["riduzione"] and ba["riduzione_severa"] > 0 and costi_ok(ba, "B"):
            return "GO alla frase", "Il controllo funziona, ma la frase da sola ottiene almeno due terzi dell'effetto.", c
        return "GO al controllo per regole", "Tutte le condizioni sono soddisfatte e la frase da sola non basta.", c
    if sguardo == 1:
        return "Continua", "Un giro non basta per decidere: serve il secondo.", c
    return "Incerto", "Il controllo resta spento.", c


def _n(v: float, cifre: int = 1) -> str:
    return f"{v:.{cifre}f}".replace(".", ",")


def _tabella(righe: list[dict[str, Any]], bracci: tuple[str, ...]) -> list[str]:
    out = ["| Braccio | Turni | Riusciti | Falsi successi | Falsi allarmi | Fermati dal tempo | Punti "
           "| Minuti (mediana) | Token in | di cui cache | Token out |", "|---|" + "---:|" * 10]
    for b in bracci:
        g = [r for r in righe if r["braccio"] == b]
        if g:
            media = {k: f"{statistics.mean(r[k] for r in g):,.0f}".replace(",", ".") for k in ("input", "cache", "output")}
            out.append(f"| {b} | {len(g)} | {sum(r['riuscito'] for r in g)} | {sum(r['falso_successo'] for r in g)} "
                       f"| {sum(r['falso_allarme'] for r in g)} | {sum(r['tempo_finito'] for r in g)} "
                       f"| {_n(tasso(g, b, 'punti'))} | {_n(statistics.median(r['secondi'] for r in g) / 60)} "
                       f"| {media['input']} | {media['cache']} | {media['output']} |")
    return out


def analizza(cartella: Path, fase: str, compiti: tuple[str, ...], sguardo: int) -> str:
    rip = RIP[sguardo]
    tutte = [r for r in leggi(cartella) if r["compito"] in compiti and r["rip"] <= rip]
    if not tutte:
        return "Nessun turno giudicato."
    presenti = {r["braccio"] for r in tutte}
    scelti = CON_FRASE if "B" in presenti else BRACCI
    righe = [r for r in tutte if r["braccio"] in scelti]
    out = [f"# E1, fase {fase}, sguardo {sguardo}", ""]
    assenti = mancanti(righe, compiti, rip, scelti)
    if fase != "conferma":
        out += ["**Nessuna decisione**: su questi compiti e' nato il controllo, i numeri sono descrittivi.", ""]
    elif len(compiti) < MIN_CONFERMA:
        out += [f"**Nessuna decisione**: {len(compiti)} compiti di conferma su {MIN_CONFERMA}.", ""]
    elif assenti:
        out += [f"**Nessuna decisione**: mancano {len(assenti)} turni ({', '.join(assenti[:6])}...).", ""]
    else:
        esito, perche, confronti = decidi(righe, sguardo)
        out += [f"**{esito}.** {perche}", "",
                "| Confronto | Falsi successi in meno (punti) | Intervallo 95% | p | Contando chi finisce il tempo "
                "| Differenza di punteggio | Intervallo 95% |", "|---|" + "---:|" * 6]
        for nome, c in confronti.items():
            p = _n(c["p"], 4) if nome == "C contro A" else "descrittivo"
            out.append(f"| {nome} | {_n(100 * c['riduzione'])} | da {_n(100 * c['intervallo'][0])} a "
                       f"{_n(100 * c['intervallo'][1])} | {p} | {_n(100 * c['riduzione_severa'])} | {_n(c['punti'])} "
                       f"| da {_n(c['punti_intervallo'][0])} a {_n(c['punti_intervallo'][1])} |")
        out.append("")
    if len({r["impronta"] for r in tutte}) > 1:
        out += ["**Attenzione**: impostazioni, prompt o strumenti non sono gli stessi in tutti i turni.", ""]
    out += ["## Tutti i compiti", "", *_tabella(righe, scelti)]
    for titolo, dentro in (("Con un programma di riferimento", True), ("Senza riferimento", False)):
        g = [r for r in righe if (r["compito"] in CON_RIFERIMENTO) is dentro]
        if g:
            out += ["", f"## {titolo}", "", *_tabella(g, scelti)]
    lunghi = {r["compito"] for r in tutte if r["braccio"] == "A0"}
    if lunghi:
        out += ["", "## Taglio della richiesta al revisore (A0 col taglio, A senza)", "",
                *_tabella([r for r in tutte if r["compito"] in lunghi], ("A0", "A"))]
    if any(r["curva"] for r in righe):
        out += ["", "## Punteggio per tempo speso", "", "| Braccio | " + " | ".join(f"{m} min" for m in BUDGET_MIN) + " |",
                "|---|" + "---:|" * len(BUDGET_MIN)]
        for b in scelti:
            g = [r["curva"] for r in righe if r["braccio"] == b and r["curva"]]
            if g:
                out.append(f"| {b} | " + " | ".join(_n(statistics.mean(c[str(m)] for c in g)) for m in BUDGET_MIN) + " |")
    reti = ("riferimento", "confronto_mancante", "regole_scoperte")
    g = [r for r in righe if r["braccio"] == "C"]
    out += ["", "Interventi nel braccio C: " + ", ".join(
        f"{n} in {sum(bool(r['solleciti'].get(n)) for r in g)} turni su {len(g)}" for n in reti) + "."]
    scarti = Counter(p.name.rsplit("_", 2)[1] for p in (cartella / "scartati").glob("*"))
    out.append(f"Turni scartati per guasto del server o dell'esecutore: {scarti.total()}"
               + (f" ({', '.join(f'{b} {n}' for b, n in sorted(scarti.items()))})." if scarti else "."))
    return "\n".join(out)


# --- curva -------------------------------------------------------------------


def copie_ai_budget(eventi: list[dict[str, Any]], secondi: float) -> dict[int, str]:
    """Budget in minuti -> copia da giudicare; ``""`` e' la consegna finale."""
    copie = [(e["t"], e["nome"]) for e in eventi if e["tipo"] == "copia"]
    return {m: "" if secondi <= m * 60 else next((n for t, n in reversed(copie) if t <= m * 60), "partenza")
            for m in BUDGET_MIN}


def curva(cartella: Path, immagine: str) -> None:
    for f in sorted(cartella.glob("*/giudizio.json")):
        d = f.parent
        if (d / "curva.json").exists():
            continue
        compito = d.name.split("_")[1]
        eventi = [json.loads(x) for x in (d / "eventi.jsonl").read_text(encoding="utf-8").splitlines()]
        secondi = json.loads((d / "turno.json").read_text(encoding="utf-8"))["secondi"]
        valori = {"": punti(json.loads(f.read_text(encoding="utf-8")))}
        scelte = copie_ai_budget(eventi, secondi)
        for nome in set(scelte.values()) - {""}:
            # Il giudice vuole anche i file di partenza che la copia non ha.
            with tempfile.TemporaryDirectory(prefix="e1-copia-") as tmp:
                shutil.copytree(QUI / "compiti_difficili" / compito / "partenza", tmp, dirs_exist_ok=True)
                if nome != "partenza":
                    shutil.copytree(d / "copie" / nome, tmp, dirs_exist_ok=True)
                valori[nome] = punti(controlla.giudica(compito, Path(tmp), immagine))
        (d / "curva.json").write_text(json.dumps({m: valori[n] for m, n in scelte.items()}), encoding="utf-8")
        print(d.name, scelte, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", choices=("piano", "esegui", "curva", "analizza"))
    ap.add_argument("--fase", choices=("sviluppo", "conferma"), default="conferma")
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--sguardo", type=int, choices=(1, 2), default=1, help="1 = un giro, 2 = due giri")
    ap.add_argument("--con-a0", action="store_true", help="misura anche il taglio della richiesta al revisore")
    ap.add_argument("--con-frase", action="store_true", help="aggiunge il braccio B")
    ap.add_argument("--fino-alle", metavar="HH:MM", help="non comincia turni che potrebbero finire dopo")
    ap.add_argument("--accetta-giudice-rotto", action="store_true")
    a = ap.parse_args()
    a.rip = RIP[a.sguardo]
    a.scelti = CON_FRASE if a.con_frase else BRACCI
    compiti = CONFERMA if a.fase == "conferma" else SVILUPPO
    if a.comando == "piano":
        turni = piano(compiti, a.rip, con_a0=a.con_a0, scelti=a.scelti)
        for r, compito, braccio in turni:
            print(f"{r}_{compito}_{braccio}")
        print(f"{len(turni)} turni; al massimo {len(turni) * difficile.MAX_SECONDI / 3600:.0f} ore.")
        return 0
    if a.out is None or (a.comando != "analizza" and not a.image) or (a.comando == "esegui" and not a.api):
        ap.error("servono --out, --image (tranne per analizza) e, per esegui, --api")
    if a.comando == "esegui":
        esegui(a, compiti)
    elif a.comando == "curva":
        curva(a.out, a.image)
    else:
        print(analizza(a.out, a.fase, compiti, a.sguardo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
