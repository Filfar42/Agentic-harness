"""Git ombra del workspace (``core/ombra.py``) e rete generica del deposito.

Il modulo da solo: un commit solo quando l'albero cambia, esclusioni, storia
separata per conversazione, ripristino annullabile. Poi il server: un commit
per il passo con effetti, la misura del turno nel checkpoint, la nota quando
il workspace e' cambiato fuori dal turno, la rotta di ripristino.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import ombra as ombra_mod
from core.ombra import Ombra

pytestmark = pytest.mark.skipif(not ombra_mod.git_disponibile(), reason="git assente")


@pytest.fixture()
def ws(tmp_path):
    cartella = tmp_path / "ws"
    (cartella / "sub").mkdir(parents=True)
    (cartella / "a.txt").write_text("uno\n", encoding="utf-8")
    (cartella / "sub" / "b.txt").write_text("b\n", encoding="utf-8")
    return cartella


def ombra(ws, sessione="s1"):
    return Ombra(ws, sessione, radice=ws.parent / "ombra")


def test_un_commit_solo_quando_l_albero_cambia(ws):
    o = ombra(ws)
    primo = o.istantanea("inizio")
    assert primo is not None and primo.padre is None
    assert primo.file == 2 and sorted(primo.percorsi) == ["a.txt", "sub/b.txt"]
    assert o.istantanea("di nuovo") is None, "nessun cambiamento, nessun commit"

    (ws / "a.txt").write_text("uno\ndue\n", encoding="utf-8")
    secondo = o.istantanea("passo 1")
    assert secondo.padre == primo.sha
    assert (secondo.file, secondo.aggiunte, secondo.tolte) == (1, 1, 0)
    assert o.punta() == secondo.sha


def test_il_repository_sta_fuori_dal_workspace_e_non_tocca_il_git_dell_utente(ws):
    o = ombra(ws)
    o.istantanea("inizio")
    assert not (ws / ".git").exists()
    assert not o.git_dir.resolve().is_relative_to(ws.resolve())


def test_le_cartelle_dell_harness_e_le_dipendenze_restano_fuori(ws):
    for nome in (".deposito/001-x.txt", ".analisi/p.py", ".memoria/n.md",
                 "node_modules/pkg/i.js", "__pycache__/m.pyc"):
        percorso = ws / nome
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text("x", encoding="utf-8")
    scatto = ombra(ws).istantanea("inizio")
    assert sorted(scatto.percorsi) == ["a.txt", "sub/b.txt"]


def test_i_file_troppo_grossi_non_entrano(ws, monkeypatch):
    monkeypatch.setattr(ombra_mod, "MAX_FILE_MB", 0)
    (ws / "grosso.bin").write_bytes(b"x" * 10)
    scatto = ombra(ws).istantanea("inizio")
    assert "grosso.bin" not in scatto.percorsi


def test_il_ripristino_riporta_i_file_ed_e_annullabile(ws):
    o = ombra(ws)
    inizio = o.istantanea("inizio")
    (ws / "a.txt").write_text("rovinato\n", encoding="utf-8")
    (ws / "sub" / "b.txt").unlink()
    (ws / "nuova" / "c.txt").parent.mkdir()
    (ws / "nuova" / "c.txt").write_text("c\n", encoding="utf-8")
    (ws / ".deposito").mkdir()
    (ws / ".deposito" / "001-x.txt").write_text("resta", encoding="utf-8")
    dopo = o.istantanea("passo 1")

    esito = o.ripristina(inizio.sha)
    assert esito["ripristinati"] == 2 and esito["tolti"] == 1
    assert (ws / "a.txt").read_text(encoding="utf-8") == "uno\n"
    assert (ws / "sub" / "b.txt").exists()
    assert not (ws / "nuova").exists(), "la cartella rimasta vuota se ne va"
    assert (ws / ".deposito" / "001-x.txt").exists(), "gli esclusi non si toccano"

    # Annullare il ripristino: si torna al passo 1. Una modifica fatta nel
    # frattempo viene fotografata prima, quindi non si perde nemmeno lei.
    (ws / "sub" / "b.txt").write_text("a mano\n", encoding="utf-8")
    o.ripristina(dopo.sha)
    assert (ws / "a.txt").read_text(encoding="utf-8") == "rovinato\n"
    assert (ws / "nuova" / "c.txt").exists()
    messaggi = [v["messaggio"] for v in o.elenco()]
    assert messaggi[0].startswith("ripristinato a")
    assert any(m.startswith("prima del ripristino") for m in messaggi)


def test_ogni_conversazione_ha_la_sua_storia(ws):
    a, b = ombra(ws, "s1"), ombra(ws, "s2")
    primo = a.istantanea("inizio")
    assert b.istantanea("inizio") is not None, "indice separato: anche b fotografa"
    assert a.git_dir == b.git_dir, "stesso workspace, stessi oggetti"
    assert not b.appartiene(primo.sha) or b.punta() == primo.sha
    with pytest.raises(ombra_mod.ErroreOmbra):
        b.ripristina("0" * 40)


def test_la_configurazione_dell_utente_non_entra(ws, tmp_path, monkeypatch):
    """Un ``commit.gpgsign`` globale farebbe fallire ogni passo."""
    globale = tmp_path / "gitconfig"
    globale.write_text("[commit]\n\tgpgsign = true\n[core]\n\thooksPath = /nonesiste\n",
                       encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(globale))
    assert ombra(ws).istantanea("inizio") is not None


def test_senza_git_non_succede_niente(ws, monkeypatch):
    monkeypatch.setattr(ombra_mod.shutil, "which", lambda _nome: None)
    assert ombra(ws).istantanea("inizio") is None


# ---------------------------------------------------------------------------
# Rete generica del deposito
# ---------------------------------------------------------------------------


def test_un_risultato_lungo_di_un_tool_qualunque_lascia_un_handle(tmp_path):
    from core.tools import ToolContext, _deposita_risultato_lungo

    ctx = ToolContext(workspace=str(tmp_path))
    lungo = json.dumps({"results": ["r" * 200] * 100, "query": "q"})
    risultato = json.loads(_deposita_risultato_lungo(ctx, "web_search", lungo))
    assert risultato["deposito"].startswith(".deposito/")
    testo = (tmp_path / risultato["deposito"]).read_text(encoding="utf-8")
    assert testo.count("r" * 200) == 100, "il deposito tiene tutto"

    from core.context import compact_result

    compatto = json.loads(compact_result(json.dumps(risultato), full=True, budgets=ctx.budgets))
    assert compatto["deposito"] == risultato["deposito"], "l'handle sopravvive al taglio"


def test_sotto_il_budget_e_per_chi_deposita_da_se_non_cambia_niente(tmp_path):
    from core.tools import ToolContext, _deposita_risultato_lungo

    ctx = ToolContext(workspace=str(tmp_path))
    corto = json.dumps({"results": ["breve"]})
    assert _deposita_risultato_lungo(ctx, "web_search", corto) == corto
    lungo = json.dumps({"content": "x" * 50_000, "filepath": "a.txt"})
    assert _deposita_risultato_lungo(ctx, "read_file", lungo) == lungo
    ctx.deposito_attivo = False
    assert _deposita_risultato_lungo(ctx, "web_search", lungo) == lungo
    assert not (tmp_path / ".deposito").exists()


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------

from tests.test_server import client, current_session, fake_ollama, read_sse, run_and_collect  # noqa: F401
import tests.test_agent_loop as fake


def _script_scrittura():
    return [
        [{"message": {"content": "", "tool_calls": [{"function": {
            "name": "write_file",
            "arguments": {"filepath": "nuovo.py", "content": "print('nuovo')\n"},
        }}]}}],
        [{"message": {"content": "Fatto: creato nuovo.py."}}],
    ]


def test_il_passo_con_effetti_diventa_un_commit_e_si_annulla(client):
    client.server.STATE.settings.update({"require_plan": False, "plan_gate": False})
    originale = fake.SCRIPT
    fake.SCRIPT = _script_scrittura()
    try:
        session_id = current_session(client)
        eventi = run_and_collect(client, session_id, "crea nuovo.py")
    finally:
        fake.SCRIPT = originale
    assert (client.workspace / "nuovo.py").exists()
    scatti = [e for e in eventi if e["type"] == "ombra"]
    assert len(scatti) == 1 and scatti[0]["percorsi"] == ["nuovo.py"]
    assert scatti[0]["padre"], "c'e' lo stato di prima a cui tornare"

    cp = client.server.STATE.session(session_id)["checkpoint"]
    assert cp["ombra"]["file"] == 1 and cp["ombra"]["aggiunte"] == 1

    elenco = client.get(f"/api/sessions/{session_id}/ombra").json()
    assert elenco["disponibile"] and len(elenco["commit"]) == 2

    risposta = client.post(f"/api/sessions/{session_id}/ombra/ripristina",
                           json={"sha": scatti[0]["padre"]})
    assert risposta.status_code == 200, risposta.text
    assert risposta.json()["tolti"] == 1
    assert not (client.workspace / "nuovo.py").exists()
    nota = client.server.STATE.messages(session_id)[-1]
    assert nota["hidden"] and nota["kind"] == "ombra_ripristino"
    assert "nuovo.py" in nota["content"]

    sbagliato = client.post(f"/api/sessions/{session_id}/ombra/ripristina",
                            json={"sha": "0" * 40})
    assert sbagliato.status_code == 400


def test_un_cambiamento_fuori_dal_turno_viene_detto_al_modello(client):
    session_id = current_session(client)
    run_and_collect(client, session_id, "cosa c'e' nel progetto?")
    (client.workspace / "hello.py").write_text("print('cambiato a mano')\n", encoding="utf-8")
    run_and_collect(client, session_id, "e adesso?")
    note = [m for m in client.server.STATE.messages(session_id)
            if m.get("kind") == "workspace_cambiato"]
    assert len(note) == 1 and "hello.py" in note[0]["content"]


def test_spento_non_registra_niente(client):
    client.server.STATE.settings.update({"git_ombra": False})
    session_id = current_session(client)
    run_and_collect(client, session_id, "cosa c'e' nel progetto?")
    assert client.get(f"/api/sessions/{session_id}/ombra").json()["disponibile"] is False
    from core import session as session_mod

    assert not (session_mod.DATA_DIR / ".ombra").exists()
