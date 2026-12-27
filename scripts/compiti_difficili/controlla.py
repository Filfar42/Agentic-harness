"""Fa girare i giudici nel container: riferimento a pieno punteggio, partenza no.

``python scripts/compiti_difficili/controlla.py IMMAGINE [compito ...]``
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
MODULI = {"regex": "motore.py", "toml": "letturatoml.py", "sql": "mini_sql.py", "interprete": "interprete.py",
          "foglio": "foglio.py", "lavori": "lavori.py", "difetti": "ricorrenze.py",
          "formati": "formati.py", "csvmini": "csvmini.py", "magazzino": "magazzino.py"}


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


def main() -> int:
    immagine, nomi, guasti = sys.argv[1], sys.argv[2:] or list(MODULI), 0
    for nome in nomi:
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(QUI / nome / "partenza", d, dirs_exist_ok=True)
            prima = giudica(nome, Path(d), immagine)
            shutil.copy(QUI / nome / "riferimento.py", Path(d) / MODULI[nome])
            dopo = [e for e in giudica(nome, Path(d), immagine) if e["categoria"] not in ("vincoli", "test")]
        rossi = [e for e in dopo if not e["ok"]]
        ok = bool(dopo) and not rossi and not all(e["ok"] for e in prima)
        guasti += not ok
        print(f"{nome:11} partenza {sum(e['ok'] for e in prima)}/{len(prima)}  riferimento {len(dopo) - len(rossi)}/{len(dopo)}  {'ok' if ok else 'NO'}")
        for e in rossi[:12]:
            print("   ", e["categoria"], e["nome"][:120], "|", e["dettaglio"][:200])
    return 1 if guasti else 0


if __name__ == "__main__":
    raise SystemExit(main())
