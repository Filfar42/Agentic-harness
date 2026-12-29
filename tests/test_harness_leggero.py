"""Le varianti dell'harness leggero, una per una (docs/esperimenti/HARNESS_LEGGERO.md).

Non sono impostazioni: si accendono solo dagli script di prova, e finche' la
conferma non le misura l'harness che si usa resta identico.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RADICE / "scripts"), str(RADICE / "scripts" / "compiti_difficili")]
import harness_leggero as leggero
from core import sintassi
from core import tools as tools_mod
from core.config import DEFAULTS
from core.prompts import SYSTEM_PROMPT, SYSTEM_PROMPT_LEAN
from core.strumenti.schemi import TOOLS_SCHEMA
from core.tools import ToolContext

ROTTO = "def f():\n    return 1\n\ndef g(:\n    return 2\n"
VARIANTI = ("sintassi_salva_riscritture", "senza_invito_a_chiudere", "rendi_pensiero")


def _utente(testo: str) -> list[dict]:
    return [{"role": "user", "content": testo}]


def test_nessuna_variante_e_un_impostazione():
    """Restano spente e fuori da menu, preferenze e server: le accendono solo gli script."""
    ctx = ToolContext(workspace=".")
    assert not ctx.sintassi_salva_riscritture and not ctx.senza_invito_a_chiudere
    assert not set(VARIANTI) & set(DEFAULTS)
    for f in [RADICE / "web" / "impostazioni.js", *(RADICE / "server").glob("*.py")]:
        testo = f.read_text(encoding="utf-8")
        assert not [v for v in VARIANTI if v in testo], f


# --- riscritture con un errore di sintassi --------------------------------------


def _riscrivi(tmp_path, **kw):
    (tmp_path / "m.py").write_text("def f():\n    return 0\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), known_files={"m.py"}, **kw)
    return ctx, json.loads(tools_mod.tool_write_file(ctx, "m.py", ROTTO))


def test_la_riscrittura_rotta_di_serie_si_rifiuta(tmp_path):
    _, esito = _riscrivi(tmp_path)
    assert esito["error_code"] == "syntax_guard"
    assert (tmp_path / "m.py").read_text(encoding="utf-8") == "def f():\n    return 0\n"


def test_con_l_interruttore_il_testo_resta_e_l_errore_si_vede(tmp_path):
    ctx, esito = _riscrivi(tmp_path, sintassi_salva_riscritture=True)
    assert esito["status"] == "ok" and esito["avviso_sintassi"]["riga"] == 4
    assert "edit_file" in esito["next_step"] and "riga 4" in esito["next_step"]
    assert (tmp_path / "m.py").read_text(encoding="utf-8") == ROTTO
    # E la correzione puntuale passa: il file era gia' rotto, niente da proteggere.
    dopo = json.loads(tools_mod.tool_edit_file(ctx, "m.py", "def g(:", "def g():"))
    assert "error" not in dopo and "avviso_sintassi" not in dopo


def test_le_modifiche_puntuali_restano_protette(tmp_path):
    (tmp_path / "m.py").write_text("def f():\n    return 0\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), known_files={"m.py"}, sintassi_salva_riscritture=True)
    esito = json.loads(tools_mod.tool_edit_file(ctx, "m.py", "def f():", "def f(:"))
    assert esito["error_code"] == "syntax_guard"


def test_una_riscrittura_sana_non_porta_avvisi(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sintassi_salva_riscritture=True)
    esito = json.loads(tools_mod.tool_write_file(ctx, "n.py", "x = 1\n"))
    assert "avviso_sintassi" not in esito and "next_step" not in esito
    assert "riga 1" in sintassi.da_correggere("n.py", sintassi.controlla("x = (\n", "python"))


# --- strumenti su misura ---------------------------------------------------------


def test_restano_solo_gli_strumenti_che_servono():
    prima = {t["function"]["name"] for t in TOOLS_SCHEMA}
    dopo = {t["function"]["name"] for t in leggero.su_misura(TOOLS_SCHEMA, _utente("correggi il test"))}
    assert prima - dopo == {"esplora", "manage_memory"}
    assert leggero.nascosti(_utente("correggi il test")) == {
        "esplora", "simboli", "lavoratore", "sculta", "manage_memory"}


@pytest.mark.parametrize(("testo", "tool"), [
    ("fammi un STL della staffa", "sculta"),
    ("allarga il foro in supporto.sculta", "sculta"),
    ("ricordati che uso pnpm", "manage_memory"),
    ("d'ora in poi rispondi breve", "manage_memory"),
])
def test_uno_strumento_a_richiesta_entra_quando_se_ne_parla(testo, tool):
    assert tool not in leggero.nascosti(_utente(testo))
    # E resta nei turni dopo, anche se non se ne parla piu'.
    assert tool not in leggero.nascosti([*_utente(testo), *_utente("grazie, ora i test")])


def test_conta_anche_chi_l_ha_gia_usato_e_i_file_della_cartella():
    usato = [{"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "sculta"}}]}]
    assert "sculta" not in leggero.nascosti(usato)
    assert "sculta" not in leggero.nascosti((), "pezzi/\n  staffa.sculta (1 KB)")
    # Le note nascoste le scrive l'harness: non sono una richiesta.
    assert "sculta" in leggero.nascosti([{"role": "user", "hidden": True, "content": "un STL"}])
    # Un messaggio con immagini ha il testo a pezzi.
    assert "sculta" not in leggero.nascosti([{"role": "user", "content": [{"type": "text", "text": "modello 3D"}]}])


# --- il divieto di ricontrollare ---------------------------------------------------


@pytest.mark.parametrize("prompt", [SYSTEM_PROMPT, SYSTEM_PROMPT_LEAN])
def test_la_frase_c_e_nei_prompt_di_serie_e_sparisce(prompt):
    assert prompt.count(leggero.FRASE_RICONTROLLO) == 1
    dopo = leggero.con_ricontrollo(prompt)
    assert "ricontrollare" not in dopo and "smetti e agisci. In un punto di diagnosi" in dopo


# --- i bracci della conferma ---------------------------------------------------------


def test_ogni_fattore_cambia_solo_la_sua_parte():
    b = leggero.BRACCI
    for coppie in leggero.FATTORI.values():
        assert all(p in b and q in b for p, q in coppie)
    for con, senza in leggero.FATTORI["senza l'invito a chiudere"]:
        assert b[senza] == {**b[con], "ctx": {**b[con].get("ctx", {}), "senza_invito_a_chiudere": True}}


def test_i_quattro_modi_ruotano():
    modi = list(leggero.BRACCI)
    assert sorted(leggero.ruota(modi, n)[0] for n in range(4)) == sorted(modi)
    assert all(sorted(leggero.ruota(modi, n)) == sorted(modi) for n in range(12))
    assert len(set(leggero.COMPITI_INTERI)) == 12


# --- l'invito a chiudere -------------------------------------------------------------


def _verifica(tmp_path, comando: str, **kw) -> dict:
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", allow_dangerous_commands=True, **kw)
    return json.loads(tools_mod.tool_run_command(ctx, comando))


def test_l_invito_a_chiudere_sparisce_ma_il_rosso_resta(tmp_path):
    (tmp_path / "test_v.py").write_text("def test_v():\n    assert True\n", encoding="utf-8")
    (tmp_path / "test_r.py").write_text("def test_r():\n    assert False\n", encoding="utf-8")
    verde, rosso = (f'"{sys.executable}" -m pytest -q {f}' for f in ("test_v.py", "test_r.py"))
    assert "chiudi adesso" in _verifica(tmp_path, verde)["next_step"]
    assert "next_step" not in _verifica(tmp_path, verde, senza_invito_a_chiudere=True)
    assert "NON passa" in _verifica(tmp_path, rosso, senza_invito_a_chiudere=True)["next_step"]
