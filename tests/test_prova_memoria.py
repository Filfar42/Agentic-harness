"""I compiti della prova su skill e memoria (docs/esperimenti/SKILL_E_MEMORIA.md).

Che i giudici promuovano ``riferimento.py`` e boccino ``ingenua.py`` solo sulle
regole dette nella prima chat si controlla a mano, perche' vuole Docker.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "compiti_difficili")]
import prova_memoria as prova


@pytest.mark.parametrize("compito", prova.COMPITI)
def test_i_file_di_un_compito(compito):
    d = SCRIPTS / "compiti_memoria" / compito
    assert {p.name for p in (d / "partenza").iterdir() if p.is_file()} == {f"{compito}.py", "test_base.py"}
    assert (d / "prima.md").read_text(encoding="utf-8").startswith(f"Completa `{compito}.py`")
    assert (d / "richiesta.md").read_text(encoding="utf-8").startswith(f"Aggiungi a `{compito}.py`")
    for f in ("giudice.py", "riferimento.py", "ingenua.py"):
        compile((d / f).read_text(encoding="utf-8"), f, "exec")


@pytest.mark.parametrize("compito", prova.COMPITI)
def test_l_elenco_nomina_la_procedura_senza_dirne_le_regole(compito):
    skill = prova.skill_di(compito)
    blocco = prova.blocco_elenco(skill)
    assert f"{prova.CARTELLA_SKILL}/{skill.nome}.md" in blocco
    assert not [r for r in skill.corpo.splitlines() if r.startswith("- ") and r[2:] in blocco]
