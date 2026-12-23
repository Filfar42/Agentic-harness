"""Rigiudica ogni copia intermedia di un turno: mostra quando un errore nasce o sparisce.

    python scripts/compiti_difficili/storia.py IMMAGINE CARTELLA_TURNO [COPIA...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import controlla  # noqa: E402

immagine, turno, scelte = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
compito = turno.name.split("_", 1)[1]
for copia in sorted((turno / "copie").iterdir()):
    if scelte and copia.name not in scelte:
        continue
    casi = controlla.giudica(compito, copia, immagine)
    falliti = [f"{c['categoria']} {c['nome'][:45]}" for c in casi if not c["ok"]]
    print(copia.name, f"{len(casi) - len(falliti)}/{len(casi)}", falliti[:12], flush=True)
