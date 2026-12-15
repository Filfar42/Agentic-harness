"""Diagnostica dopo le scritture: gli errori che un linter vede subito.

Il 15/12/2026, nei log di Qwen4, il ciclo tipico dopo un ``edit_file`` era:
scrivo, lancio i test, leggo un ``NameError`` nel traceback, riapro il file.
Un nome non definito o un import mancante si vedono senza eseguire niente.
Qui, dopo ogni scrittura riuscita di un ``.py``, gira ``ruff`` con le sole
regole che segnalano difetti certi (sintassi, nomi non definiti, confronti
rotti), e il risultato va accanto all'esito del tool. Niente stile: un
avviso di stile su ogni scrittura e' rumore che il modello imparerebbe a
ignorare, insieme a quelli veri.

Se ``ruff`` non c'e' la diagnostica tace: la guardia di sintassi
(``core/sintassi.py``) resta comunque.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

# E9: sintassi. F63/F7: confronti e istruzioni fuori posto. F82: nomi non
# definiti. Le regole ``--select E9,F63,F7,F82`` sono quelle che flake8
# raccomanda per bloccare una CI: un falso positivo qui e' rarissimo.
REGOLE = "E9,F63,F7,F82"
MAX_RIGHE = 12
TIMEOUT_S = 10


def _comando_ruff() -> list[str] | None:
    exe = shutil.which("ruff")
    if exe:
        return [exe]
    if importlib.util.find_spec("ruff") is not None:
        return [sys.executable, "-m", "ruff"]
    return None


def disponibile() -> bool:
    return _comando_ruff() is not None


def controlla(base: str | Path, relativi: list[str]) -> list[str]:
    """Le righe ``file:riga:col: CODICE messaggio`` per i ``.py`` indicati."""
    file = [r for r in relativi if r.endswith(".py")]
    cmd = _comando_ruff()
    if not file or cmd is None:
        return []
    try:
        proc = subprocess.run(
            [*cmd, "check", "--no-cache", "--isolated", "--select", REGOLE,
             "--output-format", "concise", "--quiet", *file],
            cwd=str(base), capture_output=True, text=True, timeout=TIMEOUT_S,
            encoding="utf-8", errors="replace", check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    righe = [r.strip() for r in (proc.stdout or "").splitlines()
             if r.strip() and ":" in r and not r.startswith("Found ")]
    if len(righe) > MAX_RIGHE:
        righe = [*righe[:MAX_RIGHE], f"... e altre {len(righe) - MAX_RIGHE}"]
    return righe
