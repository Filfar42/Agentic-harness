"""Riuso del prompt: cosa lo rompe fra un passo e l'altro e quanto varrebbe ciascun rimedio.

    python scripts/decisioni/prefisso.py --sessioni chat_sessions [--modello glimmer] [--json F]

Ricostruisce la cronologia che l'harness avrebbe spedito a ogni passo e la
confronta con quella del passo prima. La coda (piano, note, verifiche) non e'
salvata: la sua lunghezza e' la differenza fra i token veri della telemetria e
la cronologia ricostruita. Non chiama nessun server.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from analisi_sessioni import carica
from profila import bootstrap

from core.ciclo.messaggi import build_api_messages
from core.config import budgets_for
from core.textutils import estimate_messages_tokens

TESTA = 7900
GRIGLIA = 4096
FINESTRA, TETTO = 131072, 98304
# Le due sessioni del 20/12 con la coda persistente accesa: si riportano a parte.
CODA_PERSISTENTE = ("20261220_135541", "20261220_141349")


def _comune(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


def passi_del_modello(cartella: Path, modello: str) -> list[list[dict[str, Any]]]:
    """Per turno, i passi con: token veri, cronologia ricostruita, prefisso intatto.

    Chiamata e messaggio si abbinano per orario: i conteggi non tornano sempre,
    perche' una chiamata caduta non lascia un messaggio.
    """
    budgets = budgets_for(FINESTRA, TETTO)
    fuori = []
    for s in carica(cartella):
        if s["id"].startswith(CODA_PERSISTENTE):
            continue
        messaggi = s["messaggi"]
        fine = [(m["ts"], i) for i, m in enumerate(messaggi) if m.get("role") == "assistant" and m.get("ts")]
        for t in (s["telemetria"] or {}).get("turn_telemetry") or []:
            righe: list[dict[str, Any]] = []
            precedente = None
            for c in t.get("calls") or []:
                u = c["usage"]
                if c["purpose"] != "main" or modello not in c["model"] or not u.get("prompt_tokens") \
                        or u.get("prompt_eval_ms") is None:
                    continue
                quando = datetime.fromisoformat(c["started_at"]).timestamp() + c["wall_time_ms"] / 1000
                scarto, i = min(((abs(ts - quando), i) for ts, i in fine), default=(99.0, -1))
                if scarto > 3:
                    precedente = None
                    continue
                api = build_api_messages(messaggi[:i], system_prompt="", env_header=None,
                                         budgets=budgets, nota_comunicazione=False)[1:]
                n = _comune(precedente, api) if precedente is not None else 0
                righe.append({
                    "prompt": u["prompt_tokens"], "cache": u.get("cached_tokens") or 0,
                    "ms": u["prompt_eval_ms"], "muro": c["wall_time_ms"], "storia": estimate_messages_tokens(api),
                    "comune": estimate_messages_tokens(api[:n]), "livello": c["config"].get("think"),
                    "intatto": precedente is not None and n == len(precedente)})
                precedente = api
            if len(righe) >= 10:
                fuori.append(righe)
    return fuori


def scenari(turni: list[list[dict[str, Any]]], ms_token: float) -> dict[str, Any]:
    def costo(nome: str, r: dict[str, Any], p: dict[str, Any] | None) -> float:
        scala = min(1.0, max(0.0, (r["prompt"] - TESTA)) / max(1, r["storia"]))
        coda = max(0.0, r["prompt"] - TESTA - r["storia"] * scala)
        if p is None:
            return r["prompt"] - r["cache"]
        comune = TESTA + r["comune"] * scala
        if nome == "oggi":
            return r["prompt"] - r["cache"]
        if nome == "punto_ma_livello_variabile":
            # Il livello sta nel prompt di sistema: se cambia, si rilegge tutto.
            if r["livello"] != p["livello"]:
                return float(r["prompt"])
            base = comune if r["intatto"] else TESTA
        elif nome == "punto_davanti_alla_coda":
            base = comune if r["intatto"] else TESTA
        elif nome == "griglia_4096_ultimi_quattro":
            g = comune // GRIGLIA * GRIGLIA
            base = g if g >= p["prompt"] - 4 * GRIGLIA else TESTA
        elif nome == "tutti_e_due":
            g = comune // GRIGLIA * GRIGLIA
            base = comune if r["intatto"] else g if g >= p["prompt"] - 4 * GRIGLIA else TESTA
        else:
            base = comune
        return max(0.0, r["storia"] * scala + coda + TESTA - max(TESTA, base))

    fuori = {}
    for nome in ("oggi", "punto_ma_livello_variabile", "punto_davanti_alla_coda", "griglia_4096_ultimi_quattro", "tutti_e_due", "perfetto"):
        coppie = []
        for t in turni:
            letti = [costo(nome, r, t[i - 1] if i else None) for i, r in enumerate(t)]
            muro = sum(r["muro"] for r in t)
            coppie.append((sum(r["ms"] for r in t) - sum(letti) * ms_token, muro))
        fuori[nome] = {"tempo_risparmiato": round(sum(a for a, _ in coppie) / sum(b for _, b in coppie), 3),
                       "ic95": [round(x, 3) for x in bootstrap(coppie)]}
    return fuori


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessioni", type=Path, required=True)
    ap.add_argument("--modello", default="glimmer")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    turni = passi_del_modello(a.sessioni, a.modello)
    r = [x for t in turni for x in t]
    dopo = [x for t in turni for x in t[1:]]
    ms = sum(x["ms"] for x in r) / sum(x["prompt"] - x["cache"] for x in r)
    code = [max(0, x["prompt"] - TESTA - x["storia"]) for x in r]
    fuori = {"turni": len(turni), "passi": len(r), "ore": round(sum(x["muro"] for x in r) / 3.6e6, 2),
             "ms_per_token_letto": round(ms, 3),
             "passi_dopo_il_primo_con_cronologia_intatta": round(sum(x["intatto"] for x in dopo) / len(dopo), 3),
             "coda_stimata_token_mediana": statistics.median(code),
             "cache_oggi": Counter("vuota" if not x["cache"] else "solo testa" if x["cache"] < 9000 else "oltre"
                                   for x in dopo),
             "cache_vuota_quando_cambia_il_livello": round(sum(
                 a["livello"] != b["livello"] for t in turni for a, b in pairwise(t) if not b["cache"])
                 / max(1, sum(not x["cache"] for x in dopo)), 3),
             "scenari": scenari(turni, ms)}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
