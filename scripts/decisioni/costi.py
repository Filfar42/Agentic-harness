"""Fase I, seconda parte: lettura del prompt contro scrittura, schemi dei tool, chiusura.

    python scripts/decisioni/costi.py --sessioni chat_sessions --dati dati_decisioni --json F
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from banco import auc
from profila import bootstrap, carica, per_turno

LEGGERO_TOKEN = 200


def telemetria(cartella: Path) -> list[dict[str, Any]]:
    chiamate = []
    for f in sorted(cartella.glob("*.telemetry.json")):
        for i, t in enumerate(json.loads(f.read_text(encoding="utf-8")).get("turn_telemetry") or []):
            for c in t.get("calls") or []:
                m = c["model"]
                chiamate.append({**c["usage"], "scopo": c["purpose"], "muro_ms": c["wall_time_ms"],
                                 "schemi": c.get("schema_tokens_estimated") or 0,
                                 "modello": m if len(m) < 30 else "gguf-ollama", "turno": (f.name, i)})
    return chiamate


def prefill(chiamate: list[dict[str, Any]], modello: str) -> dict[str, Any]:
    c = [x for x in chiamate if x["modello"] == modello and x.get("prompt_eval_ms") is not None
         and x.get("eval_ms") is not None]
    if not c:
        return {}
    tot = sum(x["muro_ms"] for x in c)
    main = [x for x in c if x["scopo"] == "main"]
    leggeri = [x for x in main if (x.get("completion_tokens") or 0) < LEGGERO_TOKEN]
    gruppi: dict[Any, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for x in c:
        gruppi[x["turno"]][1] += x["muro_ms"]
    for x in leggeri:
        gruppi[x["turno"]][0] += x["muro_ms"]
    pt = sum(x.get("prompt_tokens") or 0 for x in main)

    def q(v: float) -> float:
        return round(v / tot, 4)
    return {
        "chiamate": len(c), "ore": round(tot / 3.6e6, 2),
        "quota_per_scopo": {s: q(sum(x["muro_ms"] for x in c if x["scopo"] == s))
                            for s in sorted({x["scopo"] for x in c})},
        "main_prefill": q(sum(x["prompt_eval_ms"] for x in main)),
        "main_scrittura": q(sum(x["eval_ms"] for x in main)),
        "token_prompt_dalla_cache": round(sum(x.get("cached_tokens") or 0 for x in main) / max(1, pt), 3),
        "schemi_token_mediana": statistics.median(x["schemi"] for x in main),
        "prompt_token_mediana": statistics.median(x.get("prompt_tokens") or 0 for x in main),
        "passi_leggeri": {
            "definizione": f"meno di {LEGGERO_TOKEN} token generati",
            "quota_passi": round(len(leggeri) / len(main), 3),
            "quota_tempo": q(sum(x["muro_ms"] for x in leggeri)),
            "ic95": [round(v, 4) for v in bootstrap([(a, b) for a, b in gruppi.values()])],
            "di_cui_prefill": q(sum(x["prompt_eval_ms"] for x in leggeri)),
            "di_cui_scrittura": q(sum(x["eval_ms"] for x in leggeri))},
    }


def chiusura(dati: Path) -> dict[str, Any]:
    turni, passi = carica(dati, "tutto")
    prove = [t for t in turni if t["fonte"] == "prova"]
    g = per_turno(passi)
    quote, righe = [], []
    for t in prove:
        p = g[(t["corsa"], 0)]
        tot = sum(x["gen_s"] or 0 for x in p)
        primo = next((i for i, x in enumerate(p) if any(
            c["categoria"] == "verifica" and c["ok"] for c in x["chiamate"])), None)
        dopo = sum(x["gen_s"] or 0 for x in p[primo + 1:]) if primo is not None else 0.0
        quote.append(dopo / tot if tot else 0.0)
        righe.append({"fam": t["famiglia"], "ok": t["successo"], "punteggio": t["punteggio"],
                      "verde": t["stato"] == "verde", "finito": bool(t["dichiarato"]),
                      "passi": len(p), "secondi": t["secondi"] or 0,
                      "verifiche": sum(c["categoria"] == "verifica" for x in p for c in x["chiamate"])})

    def dentro(chiave: str) -> dict[str, Any]:
        """AUC solo fra corse dello stesso compito: fuori misurerebbe la difficolta' del compito."""
        vinte = coppie = 0.0
        for a in righe:
            for b in righe:
                if a["fam"] == b["fam"] and a["ok"] and not b["ok"]:
                    coppie += 1
                    vinte += 1 if a[chiave] > b[chiave] else .5 if a[chiave] == b[chiave] else 0
        return {"fra_compiti": auc([float(r[chiave]) for r in righe], [bool(r["ok"]) for r in righe]),
                "dentro_il_compito": vinte / coppie if coppie else None, "coppie": int(coppie)}
    verdi = [r for r in righe if r["verde"] and r["finito"]]
    return {
        "corse_giudicate": len(righe), "riuscite": sum(bool(r["ok"]) for r in righe),
        "dichiarate_verdi": len(verdi), "dichiarate_verdi_ma_sbagliate": sum(not r["ok"] for r in verdi),
        "quota_tempo_dopo_il_primo_verde_mediana": statistics.median(quote),
        "auc": {k: dentro(k) for k in ("verde", "finito", "passi", "secondi", "verifiche")}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessioni", type=Path, required=True)
    ap.add_argument("--dati", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    c = telemetria(a.sessioni)
    _, passi = carica(a.dati, "tutto")
    turni = per_turno(passi)
    usati: dict[str, int] = defaultdict(int)
    for p in turni.values():
        for n in {x["tool"] for q in p for x in q["chiamate"]}:
            usati[n] += 1
    fuori = {"inferenza": {m: prefill(c, m) for m in sorted({x["modello"] for x in c})},
             "turni_che_usano_il_tool": dict(sorted(usati.items(), key=lambda t: -t[1])),
             "turni": len(turni), "chiusura": chiusura(a.dati)}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
