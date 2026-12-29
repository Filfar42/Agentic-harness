"""I compiti di conferma di E1: l'elenco e i loro file (27/12/2026).

Che i giudici promuovano le soluzioni giuste e boccino quelle sbagliate lo
controlla ``scripts/compiti_difficili/controlla.py``, che vuole Docker.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "compiti_difficili")]
import controlla
import esperimento_regole as e1

CARTELLA = SCRIPTS / "compiti_difficili"
NUOVI = [c for c in e1.CONFERMA if (CARTELLA / c / "sbagliate.py").exists()]


def test_diciassette_compiti_mai_visti_circa_meta_con_un_programma_di_riferimento():
    assert len(e1.CONFERMA) == len(set(e1.CONFERMA)) == len(NUOVI) == 17
    assert len(e1.CON_RIFERIMENTO & set(e1.CONFERMA)) == 8
    # il nome di un turno si divide sui trattini bassi
    assert not [c for c in e1.CONFERMA if "_" in c]


@pytest.mark.parametrize("compito", NUOVI)
def test_i_file_di_un_compito(compito):
    d = CARTELLA / compito
    modulo = controlla.MODULI[compito]
    assert {p.name for p in (d / "partenza").iterdir() if p.is_file()} == {modulo, "test_base.py"}
    richiesta = (d / "richiesta.md").read_text(encoding="utf-8")
    assert richiesta.startswith(f"Completa `{modulo}`") and "`test_base.py`" in richiesta
    sbagliate = controlla.sbagliate(compito)
    assert len(sbagliate) >= 8 and len({n for n, _ in sbagliate}) == len(sbagliate)
    for _, codice in sbagliate:
        ast.parse(codice)
