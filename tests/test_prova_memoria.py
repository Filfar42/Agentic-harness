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


@pytest.mark.parametrize("modo", prova.MODI)
def test_il_modo_tocca_solo_il_turno_e_non_il_revisore(modo, tmp_path, monkeypatch):
    """Fino all'01/01/2027 anche il revisore scriveva la memoria: nell'app non lo fa."""
    from core import agent, progetto
    from core.tools import ToolContext

    visti: list[dict] = []

    def finto(**k):
        visti.append(k)
        if len(visti) == 1:
            yield from agent.run_turn(tool_ctx=k["tool_ctx"], memoria_progetto=False, skills_block="")

    monkeypatch.setattr(agent, "run_turn", finto)
    progetto.applica_operazioni(tmp_path, [{"azione": "aggiungi", "testo": "regola"}], solo_regole=True)
    prima = tmp_path
    lavoro = tmp_path / "lavoro"
    lavoro.mkdir()
    prova.prepara(modo, "spese", prima, registrata=False)
    list(agent.run_turn(tool_ctx=ToolContext(workspace=str(lavoro)), memoria_progetto=False, skills_block=""))
    assert len(visti) == 2
    assert visti[0]["memoria_progetto"] is (modo == "memoria")
    assert bool(visti[0]["skills_block"]) is (modo in ("elenco", "skill"))
    assert visti[1]["memoria_progetto"] is False and visti[1]["skills_block"] == ""
