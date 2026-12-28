"""Fase I: dove vanno tempo e token, e quanto varrebbe al massimo delegare ogni decisione.

    python scripts/decisioni/profila.py dati_decisioni [--parte sviluppo|holdout|tutto] [--json F]

Solo lettura delle tracce. I "tetti" sono limiti superiori: suppongono una
decisione sempre giusta e a costo zero, quindi una famiglia con un tetto basso
si puo' scartare senza addestrare niente.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SOLA_LETTURA = {"leggi", "cerca"}


def carica(cartella: Path, parte: str = "sviluppo") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    def righe(nome: str) -> list[dict[str, Any]]:
        with (cartella / nome).open(encoding="utf-8") as f:
            tutte = [json.loads(r) for r in f]
        return [r for r in tutte if parte == "tutto" or r["holdout"] == (parte == "holdout")]
    return righe("turni.jsonl"), righe("passi.jsonl")


def per_turno(passi: list[dict[str, Any]]) -> dict[tuple[str, int], list[dict[str, Any]]]:
    g: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for p in passi:
        g[(p["corsa"], p["turno"])].append(p)
    return g


def bootstrap(gruppi: list[tuple[float, float]], n: int = 2000, seme: int = 7) -> tuple[float, float]:
    """Intervallo al 95% di somma(a)/somma(b), ricampionando i turni interi."""
    r = random.Random(seme)
    v = []
    for _ in range(n):
        s = [gruppi[r.randrange(len(gruppi))] for _ in gruppi]
        b = sum(x[1] for x in s)
        v.append(sum(x[0] for x in s) / b if b else 0.0)
    v.sort()
    return v[int(n * .025)], v[int(n * .975)]


def _norm(c: str) -> str:
    return re.sub(r"\s+", " ", c).strip()


def mosse(turni: dict[tuple[str, int], list[dict[str, Any]]]) -> dict[str, Any]:
    """Per ogni famiglia, i passi del modello che una decisione perfetta toglierebbe."""
    nomi = ("letture_accorpabili", "verifica_ripetuta_identica", "verifica_dopo_scrittura",
            "piano_scritto", "piano_spuntato", "piano_spuntato_senza_pensare", "lettura_ripetuta")
    righe: dict[str, list[tuple[float, float]]] = {n: [] for n in nomi}
    conta: Counter[str] = Counter()
    for passi in turni.values():
        tot = sum(p["gen_s"] or 0 for p in passi)
        tolti: dict[str, float] = dict.fromkeys(nomi, 0.0)
        verifiche: dict[str, str] = {}
        ultima = ""
        for i, p in enumerate(passi):
            c = p["chiamate"]
            if not c:
                continue
            cat = {x["categoria"] for x in c}
            g = p["gen_s"] or 0
            prec = passi[i - 1]["chiamate"] if i else []
            cat_prec = {x["categoria"] for x in prec}
            if cat <= SOLA_LETTURA and prec and cat_prec <= SOLA_LETTURA and all(x["noto_prima"] for x in c):
                tolti["letture_accorpabili"] += g
                conta["letture_accorpabili"] += 1
            if cat == {"piano"}:
                # Scrivere il piano e' pensare; spuntarne un punto e' contabilita'.
                scrive = any(str(x["args"].get("action") or "") == "set" for x in c)
                voci = ["piano_scritto"] if scrive else ["piano_spuntato"]
                if not scrive and p["pensiero_chars"] < 200:
                    voci.append("piano_spuntato_senza_pensare")
                for voce in voci:
                    tolti[voce] += g
                    conta[voce] += 1
            if cat == {"verifica"}:
                conta["passi_solo_verifica"] += 1
                cmd = _norm(str(c[0]["args"].get("command") or ""))
                if "scrivi" in cat_prec:
                    conta["verifica_dopo_scrittura"] += 1
                    tolti["verifica_dopo_scrittura"] += g
                    # Prevedibile per intero solo se e' lo stesso comando dell'ultima volta.
                    if cmd == ultima:
                        conta["verifica_ripetuta_identica"] += 1
                        tolti["verifica_ripetuta_identica"] += g
            for x in c:
                if x["categoria"] == "verifica":
                    ultima = _norm(str(x["args"].get("command") or ""))
                    verifiche[x["identita"]] = ultima
            if cat == {"leggi"} and all(x["tool"] == "read_file" for x in c):
                chiavi = [json.dumps(x["args"], sort_keys=True) for x in c]
                viste = {json.dumps(y["args"], sort_keys=True) for q in passi[:i] for y in q["chiamate"]}
                if all(k in viste for k in chiavi):
                    tolti["lettura_ripetuta"] += g
                    conta["lettura_ripetuta"] += 1
        for n in nomi:
            righe[n].append((tolti[n], tot))
    return {n: {"passi": conta[n], "quota_tempo_modello": sum(a for a, _ in r) / max(1e-9, sum(b for _, b in r)),
                "ic95": bootstrap(r)} for n, r in righe.items()} | {
        "passi_solo_verifica": conta["passi_solo_verifica"]}


def tempi(passi: list[dict[str, Any]]) -> dict[str, Any]:
    g: dict[str, list[float]] = defaultdict(list)
    durata: Counter[str] = Counter()
    for p in passi:
        cat = "+".join(sorted({c["categoria"] for c in p["chiamate"]})) or "nessun tool"
        if p["gen_s"] is not None:
            g[cat].append(p["gen_s"])
        for c in p["chiamate"]:
            durata[c["categoria"]] += c["durata_s"]
    tot = sum(sum(v) for v in g.values())
    return {"tempo_modello_s": round(tot), "tempo_tool_s": round(sum(durata.values())),
            "tool_s_per_categoria": {k: round(v) for k, v in durata.most_common()},
            "per_categoria": {k: {"passi": len(v), "quota_tempo": round(sum(v) / tot, 4),
                                  "p50_s": round(statistics.median(v), 1),
                                  "p95_s": round(sorted(v)[int(len(v) * .95)], 1)}
                              for k, v in sorted(g.items(), key=lambda x: -sum(x[1]))[:14]}}


def concentrazione(passi: list[dict[str, Any]]) -> dict[str, Any]:
    """Quanto del tempo sta nei passi pesanti: quelli non si delegano."""
    v = sorted((p["gen_s"] for p in passi if p["gen_s"] is not None), reverse=True)
    tot = sum(v)
    scritti = [(p["pensiero_chars"], p["risposta_chars"], p["args_chars"]) for p in passi]
    s = [sum(x) for x in zip(*scritti, strict=True)]
    return {"quota_tempo_10pct_passi_piu_lunghi": round(sum(v[:len(v) // 10]) / tot, 3),
            "quota_tempo_meta_piu_corta": round(sum(v[len(v) // 2:]) / tot, 3),
            "testo_generato": {"pensiero": round(s[0] / sum(s), 3), "risposta": round(s[1] / sum(s), 3),
                               "argomenti": round(s[2] / sum(s), 3)}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--parte", choices=("sviluppo", "holdout", "tutto"), default="sviluppo")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    turni, passi = carica(a.dati, a.parte)
    fuori = {"parte": a.parte, "turni": len(turni), "passi": len(passi),
             "chiamate_per_passo": dict(sorted(Counter(min(4, len(p["chiamate"])) for p in passi).items())),
             "tool": dict(Counter(c["tool"] for p in passi for c in p["chiamate"]).most_common()),
             "mosse": dict(Counter(c["categoria"] for p in passi for c in p["chiamate"]).most_common()),
             "tempi": tempi(passi), "concentrazione": concentrazione(passi),
             "tetti": mosse(per_turno(passi))}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
