"""Le famiglie che non sono classificazioni pronte: file successivo, argomenti, cache, tetti.

    python scripts/decisioni/famiglie.py dati_decisioni --sessioni chat_sessions [--parte P] [--json F]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from costi import telemetria
from profila import bootstrap, carica, per_turno

Passi = list[dict[str, Any]]


def _nome(p: str) -> str:
    return p.replace("\\", "/").rsplit("/", 1)[-1]


def file_successivo(turni: dict[Any, Passi]) -> dict[str, Any]:
    """Quale file tocchera' il prossimo passo, fra quelli gia' toccati nel turno?

    E' il context routing con i candidati che l'harness conosce. Si misura solo
    dove una scelta c'e' (almeno 3 candidati); i file nuovi contano a parte.
    """
    metodi: dict[str, Callable[..., list[str]]] = {
        "piu_recente": lambda st, _v, _t: sorted(st, key=lambda f: -st[f]),
        "piu_toccato": lambda st, vol, _t: sorted(st, key=lambda f: (-vol[f], -st[f])),
        "nominato_nell_ultimo_esito": lambda st, _v, tes: sorted(st, key=lambda f: (f not in tes, -st[f])),
    }
    presi: dict[str, dict[Any, list[list[bool]]]] = {m: defaultdict(list) for m in metodi}
    nuovi = n = 0
    for k, passi in turni.items():
        stato: dict[str, int] = {}
        volte: Counter[str] = Counter()
        testo = ""
        for i, p in enumerate(passi):
            toccati = [_nome(b) for c in p["chiamate"] if c["categoria"] in ("leggi", "scrivi")
                       for b in c["bersagli"] if "." in _nome(b)]
            if toccati and len(stato) >= 3:
                if toccati[0] in stato:
                    n += 1
                    for m, f in metodi.items():
                        o = f(stato, volte, testo)
                        presi[m][k].append([toccati[0] in o[:q] for q in (1, 2, 3)])
                else:
                    nuovi += 1
            for t in toccati:
                stato[t] = i
                volte[t] += 1
            testo = " ".join(str(c["esito"]) for c in p["chiamate"])
    return {"scelte": n, "file_mai_toccato_prima": nuovi, **{
        m: {f"richiamo@{q + 1}": round(sum(r[q] for g in gr.values() for r in g) / max(1, n), 3) for q in range(3)}
        | {"ic95@1": bootstrap([(sum(r[0] for r in g), len(g)) for g in gr.values()], 1000)}
        for m, gr in presi.items()}}


def argomenti(turni: dict[Any, Passi]) -> dict[str, Any]:
    """Quanta scrittura sta negli argomenti che un modello piccolo potrebbe compilare."""
    generati: Counter[str] = Counter()
    ripetuti = verifiche = 0
    invalidi = chiamate = 0
    for passi in turni.values():
        visti: set[str] = set()
        for p in passi:
            generati["pensiero"] += p["pensiero_chars"]
            generati["risposta"] += p["risposta_chars"]
            chi = "argomenti_di_scrittura" if any(c["categoria"] == "scrivi" for c in p["chiamate"]) \
                else "altri_argomenti"
            generati[chi] += p["args_chars"]
            for c in p["chiamate"]:
                chiamate += 1
                invalidi += "invalid_arguments" in c["esito"] or "invalid_json" in c["esito"]
                if c["categoria"] == "verifica":
                    verifiche += 1
                    ripetuti += c["identita"] in visti
                    visti.add(c["identita"])
    tot = sum(generati.values())
    return {"quota_dei_caratteri_generati": {k: round(v / tot, 4) for k, v in generati.most_common()},
            "argomenti_rifiutati_dallo_schema": invalidi, "chiamate": chiamate,
            "verifiche": verifiche, "verifiche_gia_lanciate_uguali_nel_turno": round(ripetuti / max(1, verifiche), 3)}


def cache(cartella: Path, modello: str = "glimmer") -> dict[str, Any]:
    """Dove si perde il riuso del prompt, e quanto varrebbe averlo tutto."""
    c = [x for x in telemetria(cartella) if modello in x["modello"] and x.get("prompt_tokens")
         and x.get("prompt_eval_ms") is not None and x["scopo"] == "main"]
    muro = sum(x["muro_ms"] for x in c)
    letti = sum(x["prompt_tokens"] - (x.get("cached_tokens") or 0) for x in c)
    ms = sum(x["prompt_eval_ms"] for x in c) / max(1, letti)
    per: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for x in c:
        per[x["turno"]].append(x)
    coppie, risparmio_schemi = [], 0.0
    for g in per.values():
        r = 0.0
        for a, b in pairwise(g):
            nuovi = max(0, b["prompt_tokens"] - a["prompt_tokens"])
            r += max(0.0, b["prompt_tokens"] - (b.get("cached_tokens") or 0) - nuovi) * ms
        coppie.append((r, sum(x["muro_ms"] for x in g)))
        risparmio_schemi += sum(ms for x in g if not x.get("cached_tokens"))
    q = [x.get("cached_tokens") or 0 for x in c]
    return {"chiamate": len(c), "ms_per_token_letto": round(ms, 3),
            "passi_con_cache_vuota": round(sum(v == 0 for v in q) / len(q), 3),
            "passi_con_in_cache_solo_la_testa": round(sum(0 < v < 9000 for v in q) / len(q), 3),
            "tetto_se_si_rileggesse_solo_il_nuovo": round(sum(a for a, _ in coppie) / muro, 3),
            "ic95": bootstrap(coppie),
            "quota_risparmiata_ogni_1000_token_di_schema_tolti": round(1000 * risparmio_schemi / muro, 5)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--sessioni", type=Path, required=True)
    ap.add_argument("--parte", choices=("sviluppo", "holdout", "tutto"), default="sviluppo")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    turni = per_turno(carica(a.dati, a.parte)[1])
    fuori = {"parte": a.parte, "file_successivo": file_successivo(turni), "argomenti": argomenti(turni),
             "cache_glimmer_tutte_le_sessioni": cache(a.sessioni)}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
