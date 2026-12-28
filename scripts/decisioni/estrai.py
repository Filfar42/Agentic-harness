"""Estrae le decisioni dell'agente dalle tracce gia' salvate. Non chiama modelli.

    python scripts/decisioni/estrai.py --sessioni chat_sessions \
        --prove CARTELLA/dif CARTELLA/dif_base CARTELLA/dif_mod --out dati_decisioni

Un record per passo del modello principale (``passi.jsonl``) e uno per turno
(``turni.jsonl``). I record contengono testo vero delle conversazioni: la
cartella di uscita e' ignorata da git e non va spostata altrove. Le stringhe che
sembrano credenziali vengono mascherate comunque.

La divisione per famiglia di compito e' in ``DIVISIONE``: scritta prima di
guardare qualunque risultato, e per famiglia intera, cosi' passi dello stesso
compito non finiscono sia in addestramento sia in prova.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analisi_sessioni import carica, pensiero_e_risposta

from core.ciclo.avanzamento import comando_muto, identita_comando
from core.esito_shell import misura

VERSIONE = 1
HOLDOUT = frozenset({"scadenze", "regex", "lavori", "csvmini"})

_SEGRETO = re.compile(
    r"(?i)((?:api[_-]?key|token|password|passwd|secret|pwd)[\"']?\s*[:=]\s*[\"']?)[^\s\"',;]{6,}"
    r"|\b(?:sk|ghp|hf|xox[bp])[-_][A-Za-z0-9_-]{16,}")
_SCRIVE = re.compile(r"<<|(?<![0-9&])>{1,2}\s*[\w./]|\bsed\s+-i|\btee\b|\b(?:cp|mv|rm|mkdir|touch)\s"
                     r"|\.write\(|write_text\(")

LETTURE = {"read_file", "read_files", "search_files", "list_files", "simboli"}
SCRITTURE = {"write_file", "edit_file", "edit_files"}


def maschera(testo: str) -> str:
    return _SEGRETO.sub(lambda m: (m.group(1) or "") + "***", testo)


def categoria(nome: str, args: dict[str, Any]) -> str:
    """La mossa, non il tool: ``run_command`` da solo nasconde quattro mestieri diversi."""
    if nome in LETTURE:
        return "cerca" if nome in ("search_files", "list_files", "simboli") else "leggi"
    if nome in SCRITTURE:
        return "scrivi"
    if nome == "run_command":
        c = str(args.get("command") or "")
        if comando_muto(c):
            return "leggi"
        if misura(c):
            return "verifica"
        return "scrivi" if _SCRIVE.search(c) else "esegui"
    if nome == "script":
        return "scrivi" if _SCRIVE.search(str(args.get("code") or "")) else "esegui"
    return {"manage_plan": "piano", "ask_user_question": "domanda"}.get(nome, "altro")


def bersagli(nome: str, args: dict[str, Any]) -> list[str]:
    if nome == "read_files":
        return [str(f.get("filepath") or "") if isinstance(f, dict) else str(f)
                for f in args.get("files") or []]
    if nome == "edit_files":
        return [str(e.get("filepath") or "") for e in args.get("edits") or [] if isinstance(e, dict)]
    return [str(args[k]) for k in ("filepath", "path", "pattern") if args.get(k)]


def _famiglia_sessione(s: dict[str, Any]) -> str:
    ws = str(s["meta"].get("workspace_dir") or "").replace("\\", "/").lower()
    titolo = str(s["meta"].get("title") or "").lower()
    if "bench_scadenze" in ws:
        return "scadenze"
    if "ore panthera" in ws or "pantherarobot" in ws:
        return "panthera"
    if "/glimmer-1.5/" in ws and "panda" not in ws:
        return "presenze"
    if "magazzino" in titolo:
        return "magazzino"
    return "libera_" + str(s["id"])[:15]


def _segui(messaggi: list[dict[str, Any]]) -> Iterator[list[dict[str, Any]]]:
    """Divide in turni: ogni turno comincia dove ``think.passo`` riparte da 1."""
    turno: list[dict[str, Any]] = []
    for m in messaggi:
        nuovo = m.get("role") == "user" and not m.get("hidden")
        if nuovo and any(x.get("role") == "assistant" for x in turno):
            yield turno
            turno = []
        turno.append(m)
    if any(x.get("role") == "assistant" for x in turno):
        yield turno


def passi_del_turno(turno: list[dict[str, Any]], base: dict[str, Any]) -> list[dict[str, Any]]:
    richiesta = next((str(m.get("content") or "") for m in turno
                      if m.get("role") == "user" and not m.get("hidden")), "")
    esiti = {str(m.get("tool_call_id")): m for m in turno if m.get("role") == "tool"}
    fuori: list[dict[str, Any]] = []
    prima_ts: float | None = None
    visto = richiesta            # tutto cio' che il modello ha potuto leggere fin qui
    visto_prima = richiesta      # lo stesso, senza i risultati dell'ultimo passo
    solleciti: list[str] = []
    for m in turno:
        ruolo, ts = m.get("role"), m.get("ts")
        if ruolo == "assistant":
            pensiero, risposta = pensiero_e_risposta(str(m.get("content") or ""))
            chiamate = []
            for c in m.get("tool_calls") or []:
                fn = c.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}
                args = args if isinstance(args, dict) else {}
                nome = str(fn.get("name") or "")
                e = esiti.get(str(c.get("id"))) or {}
                b = [x for x in bersagli(nome, args) if x]
                chiamate.append({
                    "id": str(c.get("id")), "tool": nome, "categoria": categoria(nome, args),
                    "args": json.loads(maschera(json.dumps(args, ensure_ascii=False))),
                    "bersagli": b,
                    "identita": identita_comando(str(args.get("command") or ""))
                    if nome == "run_command" else "",
                    # Il bersaglio era gia' noto prima dell'ultimo risultato? Se si',
                    # la chiamata poteva partire insieme a quelle del passo prima.
                    "noto_prima": bool(b) and all(
                        x.replace("\\", "/").rsplit("/", 1)[-1] in visto_prima for x in b),
                    "ok": bool(e.get("ok")), "durata_s": float(e.get("duration_s") or 0),
                    "esito": maschera(str(e.get("content") or ""))[:6000],
                    "esito_chars": len(str(e.get("content") or "")),
                })
            gen_s = (ts - prima_ts) if ts and prima_ts else None
            fuori.append({**base, "passo": len(fuori) + 1, "gen_s": gen_s,
                          "pensiero_chars": len(pensiero), "risposta_chars": len(risposta),
                          "args_chars": sum(len(json.dumps(c["args"])) for c in chiamate),
                          "pensiero": maschera(pensiero)[:4000], "risposta": maschera(risposta)[:2000],
                          "think": m.get("think") or {}, "solleciti": solleciti,
                          "chiamate": chiamate})
            solleciti = []
            visto_prima = visto
            visto += "\n" + str(m.get("content") or "") + json.dumps(
                [c["args"] for c in chiamate], ensure_ascii=False)
        elif ruolo == "tool":
            visto += "\n" + str(m.get("content") or "")
        elif ruolo == "user" and m.get("hidden"):
            solleciti.append(str(m.get("rete") or "altro"))
            visto += "\n" + str(m.get("content") or "")
        # Un riassunto sta in cronologia prima dei messaggi che precede ma ha un
        # orario successivo: contano solo i messaggi scritti nell'ordine vero.
        if ts and ruolo in ("assistant", "tool"):
            prima_ts = float(ts)
        elif ruolo == "user" and not m.get("hidden"):
            prima_ts = None
    for p in fuori:
        p["n_passi"] = len(fuori)
    return fuori


def leggi_sessioni(cartella: Path) -> Iterator[tuple[dict[str, Any], list[dict[str, Any]], str]]:
    for s in carica(cartella):
        fam = _famiglia_sessione(s)
        for i, turno in enumerate(_segui(s["messaggi"])):
            base = {"fonte": "sessione", "corsa": s["id"], "turno": i, "famiglia": fam,
                    "holdout": fam in HOLDOUT}
            passi = passi_del_turno(turno, base)
            yield {**base, "successo": None}, passi, _prima_richiesta(turno)


def _prima_richiesta(turno: list[dict[str, Any]]) -> str:
    return next((str(m.get("content") or "") for m in turno
                 if m.get("role") == "user" and not m.get("hidden")), "")


def leggi_prove(cartella: Path) -> Iterator[tuple[dict[str, Any], list[dict[str, Any]], str]]:
    for d in sorted(p for p in cartella.iterdir() if (p / "messaggi.json").exists()):
        try:
            messaggi = json.loads((d / "messaggi.json").read_text(encoding="utf-8"))
            giudizio = json.loads((d / "giudizio.json").read_text(encoding="utf-8"))
            turno = json.loads((d / "turno.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        fam = d.name.split("_", 1)[1]
        ok = [bool(g.get("ok")) for g in giudizio]
        base = {"fonte": "prova", "corsa": f"{cartella.name}/{d.name}", "turno": 0,
                "famiglia": fam, "holdout": fam in HOLDOUT}
        passi: list[dict[str, Any]] = []
        for pezzo in _segui(messaggi):
            passi += passi_del_turno(pezzo, base)
        for i, p in enumerate(passi, 1):
            p["passo"], p["n_passi"] = i, len(passi)
        yield ({**base, "successo": all(ok) and bool(ok), "punteggio": sum(ok) / max(1, len(ok)),
                "stato": turno.get("stato"), "dichiarato": turno.get("dichiarato"),
                "tempo_finito": turno.get("tempo_finito"), "secondi": turno.get("secondi"),
                "input": turno.get("input"), "output": turno.get("output"),
                "chiamate_modello": turno.get("chiamate_modello")},
               passi, _prima_richiesta(messaggi))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessioni", type=Path)
    ap.add_argument("--prove", type=Path, nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    fonti = [leggi_sessioni(a.sessioni)] if a.sessioni else []
    fonti += [leggi_prove(p) for p in a.prove]
    conta: Counter[str] = Counter()
    with (a.out / "passi.jsonl").open("w", encoding="utf-8") as fp, \
            (a.out / "turni.jsonl").open("w", encoding="utf-8") as ft:
        for fonte in fonti:
            for turno, passi, richiesta in fonte:
                if not passi:
                    continue
                ft.write(json.dumps({**turno, "n_passi": len(passi),
                                     "richiesta": maschera(richiesta)}, ensure_ascii=False) + "\n")
                for p in passi:
                    fp.write(json.dumps(p, ensure_ascii=False) + "\n")
                parte = "holdout" if turno["holdout"] else "sviluppo"
                conta[f"{parte}: turni"] += 1
                conta[f"{parte}: passi"] += len(passi)
                conta[f"{parte}: chiamate"] += sum(len(p["chiamate"]) for p in passi)
    print(json.dumps({"versione": VERSIONE, **dict(sorted(conta.items()))}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
