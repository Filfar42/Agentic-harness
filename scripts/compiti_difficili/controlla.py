"""Fa girare i giudici nel container: riferimento a pieno punteggio, partenza no.

Dove ci sono, anche una seconda soluzione corretta (``alternativa.py``, che deve
rispettare pure i divieti) e le soluzioni sbagliate apposta di ``sbagliate.py``,
una regola rotta per volta: il giudice deve bocciarle tutte.

``python scripts/compiti_difficili/controlla.py IMMAGINE [compito ...]``
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
MODULI = {"regex": "motore.py", "toml": "letturatoml.py", "sql": "mini_sql.py", "interprete": "interprete.py",
          "foglio": "foglio.py", "lavori": "lavori.py", "difetti": "ricorrenze.py",
          "formati": "formati.py", "csvmini": "csvmini.py", "magazzino": "magazzino.py",
          **{n: f"{n}.py" for n in (
              "parole", "acapo", "binari", "disponi", "decimali", "configura", "reti", "differenze",
              "borsa", "classifica", "cassa", "parcheggio", "versioni", "permessi", "orari", "agenda", "prestito")}}


def giudica(compito: str, consegna: Path, immagine: str, secondi: int = 1500, seme: int | None = None) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="giudice-") as d:
        shutil.copy(QUI / "comune.py", d)
        for p in (QUI / compito).glob("*.py"):
            shutil.copy(p, d)
        try:
            r = subprocess.run(
                ["docker", "run", "--rm", "--network", "none", "--memory", "4g", "-v", f"{d}:/giudice:ro",
                 "-v", f"{consegna.resolve()}:/consegna:ro", "-w", "/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
                 *(["-e", f"SEME={seme}"] if seme else []),
                 immagine, "python", "/giudice/giudice.py"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=secondi)
        except subprocess.TimeoutExpired:
            return [{"categoria": "giudice", "nome": "fine", "ok": False, "dettaglio": "tempo scaduto", "s": secondi}]
    for riga in reversed(r.stdout.splitlines()):
        if riga.startswith("@@ESITI@@"):
            return json.loads(riga[9:])
    return [{"categoria": "giudice", "nome": "fine", "ok": False, "dettaglio": (r.stderr or r.stdout)[-800:], "s": 0}]


def consegna(compito: str, codice: str, immagine: str, secondi: int = 1500) -> list[dict[str, Any]]:
    """Il giudizio sulla partenza col modulo sostituito da ``codice`` (``""``: la partenza com'e')."""
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(QUI / compito / "partenza", d, dirs_exist_ok=True)
        if codice:
            (Path(d) / MODULI[compito]).write_text(codice, encoding="utf-8")
        return giudica(compito, Path(d), immagine, secondi)


def sbagliate(compito: str) -> list[tuple[str, str]]:
    """``(nome, codice)`` di ogni soluzione sbagliata: una sostituzione su una soluzione corretta."""
    f = QUI / compito / "sbagliate.py"
    if not f.exists():
        return []
    tutte = []
    for nome, base, prima, dopo in ast.literal_eval(f.read_text(encoding="utf-8").split("=", 1)[1].strip()):
        codice = (QUI / compito / f"{base}.py").read_text(encoding="utf-8")
        if codice.count(prima) != 1:
            raise SystemExit(f"{compito}, {nome!r}: il testo da sostituire compare {codice.count(prima)} volte")
        tutte.append((nome, codice.replace(prima, dopo)))
    return tutte


def main() -> int:
    immagine, nomi, guasti = sys.argv[1], sys.argv[2:] or list(MODULI), 0
    for nome in nomi:
        prima = consegna(nome, "", immagine)
        dopo = [e for e in consegna(nome, (QUI / nome / "riferimento.py").read_text(encoding="utf-8"), immagine)
                if e["categoria"] not in ("vincoli", "test")]
        rossi = [e for e in dopo if not e["ok"]]
        ok = bool(dopo) and not rossi and not all(e["ok"] for e in prima)
        testo = f"partenza {sum(e['ok'] for e in prima)}/{len(prima)}  riferimento {len(dopo) - len(rossi)}/{len(dopo)}"
        alternativa = QUI / nome / "alternativa.py"
        if alternativa.exists():
            altra = consegna(nome, alternativa.read_text(encoding="utf-8"), immagine)
            rossi += [e for e in altra if not e["ok"]]
            ok = ok and all(e["ok"] for e in altra)
            testo += f"  alternativa {sum(e['ok'] for e in altra)}/{len(altra)}"
        with ThreadPoolExecutor(3) as insieme:
            errori = list(insieme.map(
                lambda s: (s[0], sum(not e["ok"] for e in consegna(nome, s[1], immagine, 90))), sbagliate(nome)))
        if errori:
            ok = ok and all(n for _, n in errori)
            testo += f"  sbagliate bocciate {sum(n > 0 for _, n in errori)}/{len(errori)}"
        guasti += not ok
        print(f"{nome:11} {testo}  {'ok' if ok else 'NO'}", flush=True)
        for e in rossi[:12]:
            print("   ", e["categoria"], e["nome"][:120], "|", e["dettaglio"][:200])
        for n, quanti in errori:
            print(f"    sbagliata: {n}: {f'{quanti} casi falliti' if quanti else 'PASSA IL GIUDICE'}")
    return 1 if guasti else 0


if __name__ == "__main__":
    raise SystemExit(main())
