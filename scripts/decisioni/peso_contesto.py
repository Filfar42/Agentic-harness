"""Quanto prompt occupano le letture vecchie che non serviranno piu', e quanto prefill varrebbe toglierle.

    python scripts/decisioni/peso_contesto.py dati_decisioni [--parte P] [--json F]

Stima dai caratteri accumulati nel turno. Ignora compattazioni e potature gia'
attive, quindi la quota vera nel prompt di oggi e' **minore**: e' un tetto.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from banco import ETA, _nomi
from profila import SOLA_LETTURA, bootstrap, carica, per_turno

TESTA_CHAR = 7900 * 4          # prompt di sistema e schemi, dalla cache osservata
TETTO_CHAR = 98304 * 4         # oltre, l'harness compatta
QUOTA_PREFILL = 0.532          # costi.json: prefill del modello principale sul tempo totale


def quote(passi: list[dict[str, Any]]) -> tuple[float, float]:
    """(caratteri inutili letti, caratteri di prompt letti) sommati sui passi del turno."""
    inutili_tot = prompt_tot = 0.0
    accumulo = float(TESTA_CHAR)
    vecchie: list[tuple[int, int]] = []        # (passo da cui e' togliibile, caratteri)
    for i, p in enumerate(passi):
        prompt = min(accumulo, TETTO_CHAR)
        prompt_tot += prompt
        inutili_tot += min(sum(n for da, n in vecchie if i >= da), max(0.0, prompt - TESTA_CHAR))
        for c in p["chiamate"]:
            accumulo += c["esito_chars"]
            nomi = set(_nomi(c))
            if c["categoria"] in SOLA_LETTURA and nomi and c["ok"]:
                serve = any(nomi & set(_nomi(d)) for q in passi[i + 1 + ETA:] for d in q["chiamate"]
                            if d["categoria"] in SOLA_LETTURA)
                if not serve:
                    vecchie.append((i + 1 + ETA, c["esito_chars"]))
        accumulo += p["args_chars"] + p["risposta_chars"]
    return inutili_tot, prompt_tot


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--parte", choices=("sviluppo", "holdout", "tutto"), default="sviluppo")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    coppie = [quote(p) for p in per_turno(carica(a.dati, a.parte)[1]).values()]
    q = sum(x for x, _ in coppie) / sum(y for _, y in coppie)
    ic = bootstrap(coppie)
    fuori = {"parte": a.parte, "quota_del_prompt_in_letture_che_non_servono_piu": round(q, 4),
             "ic95": [round(v, 4) for v in ic],
             "tetto_sul_tempo_totale": round(q * QUOTA_PREFILL, 4),
             "tetto_ic95": [round(v * QUOTA_PREFILL, 4) for v in ic]}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
