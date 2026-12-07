"""Il guard-rail di ``run_command`` senza sandbox, e il nome della chiave che
lo spegne (review del 07/12/2026)."""

from __future__ import annotations

import json

import pytest

from core import settings as settings_mod
from core.config import DEFAULTS
from core.tools import motivo_del_blocco

# Liberi prima della review, sulla macchina dell'utente (Windows).
DA_BLOCCARE = [
    "rmdir /s /q ..",
    "rd /s /q C:\\Users",
    "RD /Q /S build",
    'cmd /c "rd /s /q .."',
    'powershell -c "ri .. -r -fo"',
    "Remove-Item ..\\progetto -Recurse -Force",
    "rm ..\\progetto -Recurse",
    "find .. -delete",
    "find . -name '*.pyc' -delete",
    "git clean -fdx",
    "git clean --force -d",
    "python -c \"import shutil; shutil.rmtree('..')\"",
]

# La lezione dei "tredici casi": una guardia che scatta sul lavoro ordinario
# insegna a premere si' senza leggere.
DA_LASCIARE = [
    "pytest -q",
    "python -m pytest tests -x",
    "ruff check core",
    "git status",
    "git clean -n",
    "find . -name '*.py'",
    "rd build",
    "rmdir vuota",
    "del file.txt",
    "rm requirements.txt",
    "dir /s *.py",
    "python script.py --run -r 3",
]


@pytest.mark.parametrize("comando", DA_BLOCCARE)
def test_le_cancellazioni_ricorsive_di_windows_e_dintorni_si_fermano(comando):
    assert motivo_del_blocco(comando, sandbox="host", workdir="/work") is not None, comando


@pytest.mark.parametrize("comando", DA_LASCIARE)
def test_il_lavoro_ordinario_resta_libero(comando):
    assert motivo_del_blocco(comando, sandbox="host", workdir="/work") is None, comando


def test_la_chiave_che_spegne_il_filtro_dice_cosa_fa():
    assert "consenti_comandi_distruttivi" in DEFAULTS
    assert "confirm_commands" not in DEFAULTS


def test_il_nome_vecchio_si_legge_ancora(tmp_path):
    """Un ``agent_settings.json`` scritto prima della rinomina vale lo stesso."""
    file = tmp_path / "agent_settings.json"
    file.write_text(json.dumps({"confirm_commands": True}), encoding="utf-8")
    letto = settings_mod.load_settings(file)
    assert letto["consenti_comandi_distruttivi"] is True
    assert "confirm_commands" not in letto


def test_un_file_importato_non_spegne_il_filtro():
    for chiave in ("confirm_commands", "consenti_comandi_distruttivi"):
        applicabili, ignorate = settings_mod.da_importare({chiave: True})
        assert "consenti_comandi_distruttivi" not in applicabili
        assert any(v["chiave"] == "consenti_comandi_distruttivi" for v in ignorate)
