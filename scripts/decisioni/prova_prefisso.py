"""Prova dal vivo del riuso del prompt, con testo inventato: tempi e risposte uguali.

    python scripts/decisioni/prova_prefisso.py --api http://SERVER:PORTA --modello glimmer-1.5 \
        --etichetta prima --out esiti_prefisso

Si lancia una volta con il server com'e' e una con la configurazione da provare.
Per ogni lunghezza imita l'harness: stesso inizio, cronologia che cresce, coda
"piano e note" tolta e rimessa in fondo a ogni passo. Poi chiede la stessa
ultima domanda dopo aver occupato lo slot con un prompt diverso, cioe' a freddo:
a temperatura 0 la risposta deve essere la stessa.
Usa il server da solo: se uno slot lavora si ferma senza mandare niente.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

import httpx

PAROLE = ["ordine", "riga", "cliente", "magazzino", "data", "prezzo", "codice", "turno", "lotto", "vista", "filtro", "somma", "indice", "stato"]


def testo(seme: int, token: int) -> str:
    """Righe di registro inventate, circa ``token`` token."""
    r = random.Random(seme)
    return "\n".join(f"{i:05d} {r.choice(PAROLE)} {r.choice(PAROLE)} = {r.randint(0, 99999)}"
                     for i in range(max(1, token // 14)))


def coda(passo: int) -> dict[str, str]:
    punti = "\n".join(f"{'[x]' if i < passo else '[ ]'} {i}. controllare il blocco {i}" for i in range(12))
    return {"role": "user", "content": f"<piano>\n{punti}\n</piano>\nPassi rimasti: {60 - passo}. "
                                       "Rispondi con il valore della prima riga dell'ultimo blocco e spiega in due frasi."}


def chiedi(c: httpx.Client, modello: str, messaggi: list[dict[str, str]], livello: str, massimo: int) -> dict[str, Any]:
    inizio = time.perf_counter()
    r = c.post("/v1/chat/completions", json={
        "model": modello, "messages": messaggi, "temperature": 0, "max_tokens": massimo, "stream": False,
        "chat_template_kwargs": {"reasoning_effort": livello}})
    r.raise_for_status()
    d = r.json()
    u, t = d.get("usage") or {}, d.get("timings") or {}
    m = d["choices"][0]["message"]
    return {"secondi": round(time.perf_counter() - inizio, 3), "prompt": u.get("prompt_tokens"),
            "cache": (u.get("prompt_tokens_details") or {}).get("cached_tokens"), "prefill_ms": t.get("prompt_ms"),
            "testo": (m.get("reasoning_content") or "") + (m.get("content") or "")}


def libero(c: httpx.Client) -> bool:
    return not any(s.get("is_processing") for s in c.get("/slots").json())


def prova(c: httpx.Client, modello: str, lunghezza: int, passi: int, livello: str, sfratti: int = 8) -> dict[str, Any]:
    storia = [{"role": "system", "content": "Sei un assistente che legge registri.\n" + testo(1, 7000)},
              {"role": "user", "content": "Primo blocco:\n" + testo(lunghezza, lunghezza)}]
    righe = []
    for i in range(passi):
        if i:
            storia += [{"role": "assistant", "content": f"Letto il blocco {i}."},
                       {"role": "user", "content": f"Blocco {i}:\n" + testo(lunghezza + i, 1200)}]
        ultimo = i == passi - 1
        righe.append(chiedi(c, modello, [*storia, coda(i)], livello, 300 if ultimo else 8))
    # il server tiene da parte piu' conversazioni: una sola richiesta diversa non basta a svuotarlo
    for k in range(sfratti):
        chiedi(c, modello, [{"role": "user", "content": f"Altro testo {k}:\n" + testo(lunghezza + 900 + k, 9000)}], livello, 1)
    freddo = chiedi(c, modello, [*storia, coda(passi - 1)], livello, 300)
    caldo = righe[-1]
    return {"lunghezza": lunghezza, "passi": righe, "freddo": freddo,
            "freddo_valido": (freddo["cache"] or 0) < 0.3 * (freddo["prompt"] or 1),
            "risposta_uguale": caldo["testo"] == freddo["testo"],
            "prefill_ms_mediano": statistics.median(r["prefill_ms"] or 0 for r in righe[1:]),
            "quota_dalla_cache": round(sum(r["cache"] or 0 for r in righe[1:])
                                       / max(1, sum(r["prompt"] or 0 for r in righe[1:])), 3)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", required=True)
    ap.add_argument("--modello", required=True)
    ap.add_argument("--etichetta", required=True, help="prima, coda, griglia")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lunghezze", type=int, nargs="+", default=[15000, 40000, 80000])
    ap.add_argument("--passi", type=int, default=8)
    ap.add_argument("--livello", default="medium")
    ap.add_argument("--sfratti", type=int, default=8, help="richieste diverse prima della lettura a freddo")
    a = ap.parse_args()
    with httpx.Client(base_url=a.api.rstrip("/"), timeout=600) as c:
        if not libero(c):
            print("Il server sta lavorando per qualcun altro: non mando niente.")
            return 2
        esiti = [prova(c, a.modello, n, a.passi, a.livello, a.sfratti) for n in a.lunghezze]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.etichetta}.json").write_text(json.dumps(esiti, ensure_ascii=False, indent=1), encoding="utf-8")
    for e in esiti:
        print(f"{a.etichetta:8} {e['lunghezza']:6} token: prefill mediano {e['prefill_ms_mediano']:.0f} ms, "
              f"dalla cache {e['quota_dalla_cache']:.0%}, risposta a freddo "
              f"{'uguale' if e['risposta_uguale'] else 'DIVERSA'}"
              f" ({e['freddo']['prefill_ms'] or 0:.0f} ms, cache {e['freddo']['cache']}"
              f"{'' if e['freddo_valido'] else ', NON a freddo: confronto non valido'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
