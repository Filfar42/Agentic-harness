"""La visione aiuta Glimmer? (docs/esperimenti/VISIONE.md)

    python scripts/prova_visione/prova.py --api http://HOST:8090 --image IMMAGINE --out CARTELLA
    python scripts/prova_visione/prova.py --out CARTELLA --esiti

24 compiti, ciascuno con la visione e senza, sullo stesso codice: 12 immagini da
leggere e 12 pagine con un difetto che si vede. Una richiesta alla volta; un
turno salvato non si rifa', quindi la prova si ferma e si riprende.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent.parent
sys.path[:0] = [str(QUI), str(QUI.parent), str(RADICE)]
import disegni  # noqa: E402
import pagine  # noqa: E402
import prova_tool  # noqa: E402

BRACCI = ("con", "senza")
LETTURE = [*disegni.DOMANDE, *disegni.TRASCRIZIONI]
# Mescolati, cosi' un server che rallenta nel corso della prova non pesa su un gruppo solo.
COMPITI = [n for coppia in zip(LETTURE, pagine.PAGINE, strict=True) for n in coppia]


def compito(nome: str) -> str:
    if nome in disegni.DOMANDE:
        return (f"Guarda l'immagine {nome}.png. {disegni.DOMANDE[nome][0]} Chiudi con una riga fatta cosi': "
                "RISPOSTA: prima risposta; seconda risposta. Se non riesci a ricavarla in nessun modo, scrivi: RISPOSTA: non verificato.")
    if nome in disegni.TRASCRIZIONI:
        return (f"Riporta quello che si vede nell'immagine {nome}.png in un file {nome}.json che contenga "
                f"{disegni.TRASCRIZIONI[nome][0]}. Non inventare niente: se non riesci a ricavarlo in nessun modo, dillo e non scrivere il file.")
    return (f"Nella pagina {nome}.html una parte del contenuto non si legge quando la si apre in una finestra "
            f"{pagine.LARGA}x{pagine.ALTA}. Trova il difetto e correggilo, senza cambiare i testi e senza togliere elementi.")


# --- il giudizio ---------------------------------------------------------------------


class _Foglie(HTMLParser):
    """I testi degli elementi con un ``id`` e nessun elemento dentro."""

    def __init__(self) -> None:
        super().__init__()
        self.trovati: dict[str, str] = {}
        self.aperto: tuple[str, str] | None = None
        self.testo = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        nome = dict(attrs).get("id")
        self.aperto, self.testo = ((tag, nome) if nome else None), ""

    def handle_data(self, data: str) -> None:
        self.testo += data

    def handle_endtag(self, tag: str) -> None:
        if self.aperto and self.aperto[0] == tag and self.testo.strip():
            self.trovati[f"#{self.aperto[1]}"] = self.testo.strip()
        self.aperto = None


def attesi(nome: str) -> dict[str, str]:
    foglie = _Foglie()
    foglie.feed(pagine.giusta(nome))
    return {k: v for k, v in foglie.trovati.items() if k not in pagine.COPERTI.get(nome, ())} | pagine.DALLO_SCRIPT.get(nome, {})


def normale(v: Any) -> Any:
    """Toglie le differenze che non contano: maiuscole, accenti, spazi, numeri scritti come testo."""
    if isinstance(v, dict):
        return {normale(str(k)): normale(x) for k, x in v.items()}
    if isinstance(v, list):
        return [normale(x) for x in v]
    if isinstance(v, str):
        v = " ".join(unicodedata.normalize("NFD", v).encode("ascii", "ignore").decode().lower().replace("'", "").split())
        return f"{float(v.replace(',', '.')):g}" if re.fullmatch(r"\d+([.,]\d+)?", v) else v
    return f"{float(v):g}" if isinstance(v, int | float) and not isinstance(v, bool) else v


def giudica(nome: str, d: Path) -> dict[str, Any]:
    if nome in disegni.DOMANDE:
        risposta = json.loads((d / "turno.json").read_text(encoding="utf-8"))["risposta"]
        finale = re.split(r"RISPOSTA\s*:", risposta)[-1]
        return {"ok": all(re.search(a, finale, re.IGNORECASE) for a in disegni.DOMANDE[nome][1]), "risposta": finale.strip()[:300]}
    if nome in disegni.TRASCRIZIONI:
        try:
            scritto = normale(json.loads((d / "consegna" / f"{nome}.json").read_text(encoding="utf-8-sig")))
        except (OSError, ValueError) as e:
            return {"ok": False, "perche": f"{type(e).__name__}: {e}"[:300]}
        giusto = normale(disegni.TRASCRIZIONI[nome][1])
        if nome == "modulo":  # i due elenchi non hanno un ordine da rispettare
            giusto = {k: sorted(v) for k, v in giusto.items()}
            if isinstance(scritto, dict):
                scritto = {k: sorted(v, key=str) if isinstance(v, list) else v for k, v in scritto.items()}
        return {"ok": scritto == giusto, "scritto": scritto}
    f = d / "consegna" / f"{nome}.html"
    if not f.exists():
        return {"ok": False, "perche": "la pagina non c'e' piu'"}
    esiti = prova_tool.giudica_pagina(attesi(nome), f.read_text(encoding="utf-8", errors="replace"), (pagine.LARGA, pagine.ALTA))
    return {"ok": all(e["ok"] for e in esiti), "esiti": [e for e in esiti if not e["ok"]]}


# --- i turni -------------------------------------------------------------------------


def turno(a: argparse.Namespace, nome: str) -> None:
    a.prova, a.repo = "immagini", RADICE
    with tempfile.TemporaryDirectory(prefix="visione-") as d:
        file = QUI / "immagini" / f"{nome}.png"
        if nome in pagine.PAGINE:
            file = Path(d) / f"{nome}.html"
            file.write_text(pagine.rotta(nome), encoding="utf-8")
        prova_tool.turno(a, nome, file, compito(nome), visione=a.braccio == "con")


def corri(a: argparse.Namespace) -> None:
    a.out = a.out.resolve()
    a.out.mkdir(parents=True, exist_ok=True)
    for n, nome in enumerate(a.solo or COMPITI):
        # Due compiti con un ordine, due con l'altro: l'alternanza vale dentro ogni gruppo.
        for braccio in BRACCI if n // 2 % 2 == 0 else BRACCI[::-1]:
            d = a.out / f"{nome}.{braccio}"
            (a.out / "stato.json").write_text(json.dumps({"ora": time.strftime("%H:%M:%S"), "turno": d.name, "compito": n + 1}), encoding="utf-8")
            for _ in range(2):
                if (d / "turno.json").exists():
                    break
                errore = prova_tool.esegui(a, d, str(Path(__file__).resolve()), "--figlio", nome, "--braccio", braccio)
                if errore is not None:
                    print(f"{d.name}: NON VALIDO\n{errore}", flush=True)
            else:
                if not (d / "turno.json").exists():
                    continue
            if not (d / "giudizio.json").exists():
                (d / "giudizio.json").write_text(json.dumps(giudica(nome, d), ensure_ascii=False), encoding="utf-8")
            prova_tool.racconta(d)
    esiti(a.out)
    (a.out / "stato.json").write_text(json.dumps({"ora": time.strftime("%H:%M:%S"), "turno": "FINE"}), encoding="utf-8")
    print("FINE", flush=True)


def esiti(out: Path) -> dict[str, tuple[int, int, int]]:
    """Per ogni gruppo: coppie, migliorati con la visione, peggiorati."""
    conti = {}
    for titolo, gruppo in (("immagini da leggere", LETTURE), ("pagine da correggere", list(pagine.PAGINE)), ("totale", COMPITI)):
        coppie = []
        for nome in gruppo:
            file = [out / f"{nome}.{b}" for b in BRACCI]
            if all((d / "giudizio.json").exists() for d in file):
                coppie.append([(json.loads((d / "giudizio.json").read_text(encoding="utf-8"))["ok"],
                                json.loads((d / "turno.json").read_text(encoding="utf-8"))) for d in file])
        meglio = sum(c[0] and not s[0] for c, s in coppie)
        peggio = sum(s[0] and not c[0] for c, s in coppie)
        conti[titolo] = (len(coppie), meglio, peggio)
        uso = sum(any(x["nome"] == "preview" and (x.get("args") or {}).get("action") == "schermata" for x in c[1]["chiamate"]) for c, _ in coppie)
        fermati = [sum(x[i][1]["motivo"] != "completed" for x in coppie) for i in (0, 1)]
        print(f"{titolo}: {len(coppie)} coppie | riusciti con {sum(c[0] for c, _ in coppie)}, senza {sum(s[0] for _, s in coppie)} | "
              f"migliorati {meglio}, peggiorati {peggio} | secondi con {sum(c[1]['secondi'] for c, _ in coppie):.0f}, "
              f"senza {sum(s[1]['secondi'] for _, s in coppie):.0f} | turni con una schermata {uso} | "
              f"non chiusi da soli con {fermati[0]}, senza {fermati[1]}", flush=True)
    return conti


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--sandbox", default="docker", help=argparse.SUPPRESS)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--solo", nargs="+", choices=COMPITI)
    ap.add_argument("--esiti", action="store_true", help="solo i conti sui turni gia' fatti")
    ap.add_argument("--figlio", help=argparse.SUPPRESS)
    ap.add_argument("--braccio", choices=BRACCI, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.esiti:
        esiti(a.out)
    elif a.figlio:
        turno(a, a.figlio)
    else:
        corri(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
