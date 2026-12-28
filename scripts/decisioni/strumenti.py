"""Schema dei tool ristretto per turno: quanto costa ogni tool e quanti ne perderebbe la regola.

    python scripts/decisioni/strumenti.py dati_decisioni [--parte sviluppo|holdout|tutto] [--json F]

Un tool perso e' un tool che il modello ha usato davvero e che la regola gli
avrebbe tolto: e' l'errore che puo' costare il compito, quindi si elenca.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from profila import carica, per_turno

from core.decisioni.turno import ESSENZIALI, strumenti_del_turno
from core.strumenti import schemi
from core.textutils import estimate_tokens


def schema_di_oggi() -> list[dict]:
    """Quello che vede glimmer con le impostazioni di serie del profilo capace, piu' web e sculta."""
    gruppi = (schemi.TOOLS_SCHEMA_LEAN, schemi.SCULTA_TOOLS_LEAN, schemi.SCRIPT_TOOLS_LEAN,
              schemi.RICCHI_TOOLS_LEAN, schemi.LAVORATORE_TOOLS_LEAN, schemi.WEB_SEARCH_TOOLS_LEAN)
    return [t for g in gruppi for t in g]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--parte", choices=("sviluppo", "holdout", "tutto"), default="sviluppo")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    turni, passi = carica(a.dati, a.parte)
    richieste = {(t["corsa"], t["turno"]): t["richiesta"] for t in turni}
    schema = schema_di_oggi()
    peso = {t["function"]["name"]: estimate_tokens(json.dumps(t, ensure_ascii=False)) for t in schema}
    tenuti_tok, usati_tot, persi, turni_colpiti, turni_senza_perdite_fissi = [], 0, {}, 0, 0
    gruppi = per_turno(passi)
    for k, p in gruppi.items():
        usati = {c["tool"] for q in p for c in q["chiamate"]} & set(peso)
        tenuti = {t["function"]["name"] for t in strumenti_del_turno(schema, richieste.get(k, ""))}
        tenuti_tok.append(sum(peso[n] for n in tenuti))
        usati_tot += len(usati)
        manca = usati - tenuti
        turni_colpiti += bool(manca)
        turni_senza_perdite_fissi += usati <= ESSENZIALI
        for n in manca:
            persi[n] = persi.get(n, 0) + 1
    n = len(gruppi)
    fuori = {"parte": a.parte, "turni": n, "token_per_tool": dict(sorted(peso.items(), key=lambda t: -t[1])),
             "token_schema_intero": sum(peso.values()), "token_schema_ristretto_medio": round(sum(tenuti_tok) / n),
             "richiamo_tool": round(1 - sum(persi.values()) / max(1, usati_tot), 4),
             "turni_con_un_tool_perso": turni_colpiti, "persi": persi,
             "turni_coperti_dai_soli_essenziali": round(turni_senza_perdite_fissi / n, 3)}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
