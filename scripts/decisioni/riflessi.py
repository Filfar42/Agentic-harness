"""Simula sulle tracce tre riflessi deterministici, contando anche quando sbagliano.

    python scripts/decisioni/riflessi.py dati_decisioni [--parte sviluppo|holdout|tutto] [--json F]

* ``verifica_automatica``: dopo una scrittura riuscita l'harness rilancia l'ultima
  verifica del turno e ne accoda l'esito;
* ``prelettura``: i file nominati nella richiesta entrano nel primo prompt;
* ``spunta_insieme``: chiudere un punto del piano viaggia con la chiamata dopo.

Replay a secco: dice quante volte il riflesso avrebbe fatto la mossa che il
modello ha poi fatto, non che il turno sarebbe finito prima o meglio.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from profila import bootstrap, carica, per_turno

TETTO_VERIFICA_S = 20.0


def _solo(p: dict[str, Any], categoria: str) -> bool:
    return bool(p["chiamate"]) and {c["categoria"] for c in p["chiamate"]} == {categoria}


def verifica_automatica(turni: dict[Any, list[dict[str, Any]]]) -> dict[str, Any]:
    scatti = verifica = identica = 0
    speso, guadagno = 0.0, 0.0
    coppie, coppie_id = [], []
    for passi in turni.values():
        ultima: tuple[str, float] | None = None
        g = gid = tot = costo = 0.0
        for i, p in enumerate(passi):
            tot += p["gen_s"] or 0
            scritto = any(c["categoria"] == "scrivi" and c["ok"] for c in p["chiamate"])
            for c in p["chiamate"]:
                if c["categoria"] == "verifica" and c["identita"]:
                    ultima = (c["identita"], c["durata_s"])
            if not scritto or ultima is None or i + 1 >= len(passi) or ultima[1] > TETTO_VERIFICA_S:
                continue
            scatti += 1
            costo += ultima[1]
            dopo = passi[i + 1]
            if _solo(dopo, "verifica"):
                verifica += 1
                if all(c["identita"] == ultima[0] for c in dopo["chiamate"]):
                    identica += 1
                    gid += (dopo["gen_s"] or 0) + sum(c["durata_s"] for c in dopo["chiamate"])
                g += (dopo["gen_s"] or 0)
        speso += costo
        guadagno += gid
        coppie.append((g - costo, tot))
        coppie_id.append((gid - costo, tot))

    def netto(c: list[tuple[float, float]]) -> dict[str, Any]:
        return {"quota": sum(a for a, _ in c) / sum(b for _, b in c), "ic95": bootstrap(c)}
    return {"scatti": scatti, "passo_dopo_e_una_verifica": verifica / max(1, scatti),
            "passo_dopo_e_la_stessa_verifica": identica / max(1, scatti),
            "secondi_spesi": speso, "secondi_risparmiati_se_identica": guadagno,
            "netto_se_basta_la_stessa": netto(coppie_id),
            "netto_se_bastasse_qualunque_verifica": netto(coppie)}


def prelettura(turni: dict[Any, list[dict[str, Any]]], richieste: dict[Any, str]) -> dict[str, Any]:
    letti = trovati = passi_tolti = n = 0
    coppie, inutili = [], []
    for k, passi in turni.items():
        richiesta = richieste.get(k, "")
        primi = []
        for p in passi:
            if not p["chiamate"] or not {c["categoria"] for c in p["chiamate"]} <= {"leggi", "cerca"}:
                break
            primi.append(p)
        tot = sum(p["gen_s"] or 0 for p in passi)
        g = 0.0
        if primi:
            n += 1
        for p in primi:
            nomi = [b.replace("\\", "/").rsplit("/", 1)[-1] for c in p["chiamate"]
                    if c["tool"] in ("read_file", "read_files") for b in c["bersagli"]]
            dentro = [x for x in nomi if x and x in richiesta]
            letti += len(nomi)
            trovati += len(dentro)
            if nomi and len(dentro) == len(nomi):
                passi_tolti += 1
                g += p["gen_s"] or 0
        coppie.append((g, tot))
        inutili.append(len(primi))
    return {"turni_che_iniziano_leggendo": n, "file_letti_all_inizio": letti,
            "di_cui_nominati_nella_richiesta": trovati / max(1, letti),
            "passi_iniziali_mediana": statistics.median(inutili), "passi_tolti": passi_tolti,
            "quota": sum(a for a, _ in coppie) / sum(b for _, b in coppie), "ic95": bootstrap(coppie)}


def spunta_insieme(turni: dict[Any, list[dict[str, Any]]]) -> dict[str, Any]:
    """Il passo che spunta soltanto sparisce; il suo pensiero no, quindi si conta a parte."""
    tutti, senza = [], []
    n = m = 0
    for passi in turni.values():
        tot = sum(p["gen_s"] or 0 for p in passi)
        a = b = 0.0
        for p in passi[:-1]:
            if _solo(p, "piano") and all(c["args"].get("action") != "set" for c in p["chiamate"]):
                n += 1
                a += p["gen_s"] or 0
                if p["pensiero_chars"] < 200:
                    m += 1
                    b += p["gen_s"] or 0
        tutti.append((a, tot))
        senza.append((b, tot))
    return {"passi": n, "passi_senza_pensiero": m,
            "quota_massima": sum(a for a, _ in tutti) / sum(b for _, b in tutti),
            "ic95": bootstrap(tutti),
            "quota_prudente": sum(a for a, _ in senza) / sum(b for _, b in senza),
            "ic95_prudente": bootstrap(senza)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dati", type=Path)
    ap.add_argument("--parte", choices=("sviluppo", "holdout", "tutto"), default="sviluppo")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    turni, passi = carica(a.dati, a.parte)
    g = per_turno(passi)
    fuori = {"parte": a.parte, "verifica_automatica": verifica_automatica(g),
             "prelettura": prelettura(g, {(t["corsa"], t["turno"]): t["richiesta"] for t in turni}),
             "spunta_insieme": spunta_insieme(g)}
    testo = json.dumps(fuori, ensure_ascii=False, indent=1)
    if a.json:
        a.json.write_text(testo + "\n", encoding="utf-8")
    print(testo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
