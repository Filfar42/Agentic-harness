"""Quando un verde non e' un verde (revisione avversariale del 22/12/2026).

Ogni test tiene fermo un difetto riprodotto da ``scripts/redteam_falsi_successi.py``,
che gira gli stessi scenari con la sandbox vera e un verificatore esterno. Qui
bastano il registro, le funzioni di shell e turni brevi sull'host.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from core import agent, esito_shell, sandbox
from core import lavoratore as lavoratore_mod
from core import revisore as revisore_mod
from core.agent import AgentError, StepStarted, TurnFinished
from core.backend import StreamEvent
from core.ciclo.profilo import misura_il_progetto
from core.ciclo import segnali
from core.ciclo.segnali import nomi_chiamate_nel_testo
from core.ciclo.specifica import Specifica
from core.config import GenParams
from core.tools import LAVORATORE_TOOLS, SCRIPT_TOOLS, TOOLS_SCHEMA, ToolContext, dispatch
from core.verifiche import RegistroVerifiche

PYTEST = f"{sys.executable} -m pytest -q"


def busta(comando: str, code: int, **altro: Any) -> str:
    return json.dumps({"command": comando, "returncode": code, **altro})


def registro(*esiti: tuple[str, int], capace: bool = True) -> RegistroVerifiche:
    r = RegistroVerifiche(misura_il_progetto if capace else None)
    for comando, codice in esiti:
        r.record("run_command", busta(comando, codice))
    return r


# --- l'exit code e' quello della verifica? ----------------------------------


@pytest.mark.parametrize("comando,atteso", [
    ("pytest -q", True),
    ("cd /work && python -m pytest -q", True),
    ("pytest -q 2>&1 | tail -5", True),              # pipefail della sandbox
    ("ruff check . && pytest -q", True),
    ("ls; pytest -q", True),
    ("pytest -q;", True),
    ("cat > t.py <<'EOF'\nit's; pytest | x\nEOF\npytest -q", True),
    ("ls | tail; echo fatto", True),                 # nessuna verifica
    ("pytest -q; echo fine", False),
    ("pytest -q | tail -5; echo fine", False),
    ("pytest -q || true", False),
    ("pytest -q\necho fine", False),
    ("ruff check . | tail -3", False),               # pipefail solo per pytest
    ("python -m unittest 2>&1 | tail -3", False),
    ("pytest a; pytest b", False),
    ("bash -c 'pytest -q; true'", False),
    ("! pytest -q", False),
    ("if pytest -q; then echo ok; fi", False),
])
def test_esito_attribuibile(comando, atteso):
    assert esito_shell.esito_attribuibile(comando) is atteso


def test_uno_zero_non_attribuibile_non_e_un_verde():
    r = registro(("pytest -q | tail -5; echo fine", 0))
    assert r.stato() == "non_verificato"


def test_gli_esiti_dei_runner_contano_uno_per_uno():
    r = registro()
    r.record("run_command", busta("pytest a; ruff check .", 0, verifiche=[
        {"comando": "pytest a", "returncode": 1, "cartella": "/work"},
        {"comando": "ruff check .", "returncode": 0, "cartella": "/work"}]))
    assert [v.comando for v in r.pendenti] == ["pytest a"]
    # Il rilancio pulito spegne il rosso: la riga composta non resta appesa.
    r.record("run_command", busta("python -m pytest a", 0))
    assert r.stato() == "verde"


def test_stessa_verifica_in_due_cartelle_un_rosso_basta():
    r = registro()
    r.record("run_command", busta("cd a && pytest; cd ../b && pytest", 0, verifiche=[
        {"comando": "pytest", "returncode": 1, "cartella": "/work/a"},
        {"comando": "pytest", "returncode": 0, "cartella": "/work/b"}]))
    assert r.stato() == "rossa"


def test_una_sonda_accanto_a_un_verde_non_lascia_rossi():
    r = registro()
    r.record("run_command", busta("pytest -q; python -c 'import pytest; assert 0'", 1, verifiche=[
        {"comando": "pytest -q", "returncode": 0, "cartella": "/work"}]))
    assert r.stato() == "verde"


@pytest.mark.parametrize("comando,atteso", [
    ("pytest -q && python -c 'assert 0'", True),
    ("pytest -q && python - <<'EOF'\nassert 0\nEOF", True),
    ("pytest -q", False),
    ("ruff check . && pytest -q", False),
    ("python -c 'assert 0'", False),
])
def test_sonda_accanto(comando, atteso):
    assert esito_shell.sonda_accanto(comando) is atteso


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Git/bin/bash.exe"
    return str(git) if git.is_file() else None


@pytest.mark.skipif(_bash() is None, reason="serve bash")
@pytest.mark.parametrize("riga,uscita,attesi", [
    ("python finto.py 3 | tail -1; echo fine", 0, [3]),
    ("python finto.py 1 || true", 0, [1]),
    ("set -e; python finto.py 4; echo mai", 4, [4]),
    ("python finto.py 0 && python finto.py 2", 2, [0, 2]),
])
def test_le_funzioni_annotano_senza_cambiare_la_riga(tmp_path, riga, uscita, attesi):
    (tmp_path / "finto.py").write_text("import sys\nsys.exit(int(sys.argv[1]))\n", encoding="utf-8")
    proc = subprocess.run([_bash(), "-c", esito_shell.preludio("note.txt") + riga],
                          cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert proc.returncode == uscita, proc.stderr
    note = (tmp_path / "note.txt").read_text(encoding="utf-8")
    pulito, esiti = esito_shell.separa("avviso\n\n" + esito_shell.MARCATORE + note)
    assert pulito == "avviso\n"
    assert [e["returncode"] for e in esiti] == attesi
    assert esiti[0]["comando"].startswith("python finto.py")


def test_la_sandbox_restituisce_gli_esiti_e_pulisce_lo_stderr(tmp_path, monkeypatch):
    visti: list[list[str]] = []

    def docker(args, **_: Any):
        visti.append(args)
        return subprocess.CompletedProcess(
            args, 0, "coda\n", "x\n\n" + esito_shell.MARCATORE + "1\x1f/work\x1fpytest\x1f-k\x1fa b\x1e")

    monkeypatch.setattr(sandbox, "ensure_container", lambda *_a, **_k: "c")
    monkeypatch.setattr(sandbox, "_run_docker", docker)
    esito = sandbox.run("pytest -k 'a b' | tail; echo x", tmp_path)
    assert esito.stderr == "x\n"
    assert esito.verifiche == [{"comando": "pytest -k 'a b'", "returncode": 1, "cartella": "/work"}]
    assert "__hv" in visti[0][-1]
    sandbox.run("pytest -q", tmp_path)
    assert "__hv" not in visti[1][-1], "una riga semplice resta com'era"


# --- cosa misura il progetto -------------------------------------------------


@pytest.mark.parametrize("comando", [
    "pytest --version", "python -m pytest --collect-only -q", "pip install pytest",
    "uv pip install pytest", "npm install", "python -c \"print('ok')\"", "rm test_x.py",
    "python - <<'EOF'\nprint(1)\nEOF",
])
def test_questi_zeri_non_sono_verdi(comando):
    for capace in (True, False):
        assert registro((comando, 0), capace=capace).stato() == "non_verificato"


@pytest.mark.parametrize("comando", [
    "python test_api.py", "./scripts/check.sh", "pip install -e . && pytest -q",
    "python -c \"import m; assert m.f() == 1\"", "python controlla_tutto.py",
])
def test_questi_restano_verifiche_nel_guidato(comando):
    assert registro((comando, 0), capace=False).stato() == "verde"


def test_una_sonda_che_nomina_pytest_non_e_un_rosso():
    assert registro(("python -c \"import pytest; assert 0\"", 1)).stato() == "non_verificato"


# --- il verde vale per il codice di adesso ----------------------------------


def test_un_verde_scade_quando_cambia_il_codice(tmp_path):
    sorgente = tmp_path / "m.py"
    sorgente.write_text("x = 1\n", encoding="utf-8")
    r = registro()
    r.base = tmp_path
    r.record("run_command", busta("pytest -q", 0))
    (tmp_path / "README.md").write_text("ciao", encoding="utf-8")
    r.rinfresca()
    assert r.stato() == "verde", "un documento non cambia l'esito dei test"

    sorgente.write_text("x = 2\n", encoding="utf-8")
    r.rinfresca()
    assert r.stato() == "non_verificato"
    assert r.da_rilanciare[0].cambiati == ["m.py"]
    r.record("run_command", busta("ruff check .", 0))
    r.rinfresca()
    assert r.stato() == "non_verificato", "un lint non sostituisce i test"

    r.record("run_command", busta("pytest tests/test_m.py", 0))
    r.rinfresca()
    assert r.stato() == "verde"


def test_tornare_al_codice_di_prima_ridà_il_verde(tmp_path):
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    r = registro()
    r.base = tmp_path
    r.record("run_command", busta("pytest -q", 0))
    for testo, stato in (("x = 2\n", "non_verificato"), ("x = 1\n", "verde")):
        (tmp_path / "m.py").write_text(testo, encoding="utf-8")
        r.rinfresca()
        assert r.stato() == stato


def test_un_timeout_toglie_il_verde_ma_non_il_rosso():
    scaduto = json.dumps({"error": "Comando interrotto dopo 5s (timeout).", "scaduto": "pytest -q"})
    r = registro(("pytest -q", 0))
    r.record("run_command", scaduto)
    assert r.stato() == "non_verificato" and "timeout" in r.da_rilanciare[0].motivo
    r = registro(("pytest -q", 1))
    r.record("run_command", scaduto)
    assert r.stato() == "rossa"


def test_un_rosso_archiviato_non_diventa_verde_col_lint():
    r = registro(("pytest -q", 1), ("ruff check .", 0))
    r.giustifica("pytest", "non riguarda questo punto")
    assert r.stato() == "giustificata"
    r = registro(("pytest tests/test_a.py", 1))
    r.giustifica(None, "ambiente")
    r.record("run_command", busta("pytest -q", 0))
    assert r.stato() == "verde", "la suite intera verde lo comprende"


# --- i test dell'utente -----------------------------------------------------


def _progetto(tmp_path: Path) -> Path:
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert f(1) == 2\n", encoding="utf-8")
    return tmp_path


def test_indebolire_un_test_mentre_e_rosso_si_vede(tmp_path):
    s = Specifica(_progetto(tmp_path))
    assert s.controlla(True, set()) == []
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert f(1) == 3\n", encoding="utf-8")
    assert "test_a.py" in s.controlla(False, set())[0]
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert f(1) == 2\n", encoding="utf-8")
    assert s.controlla(False, set()) == [], "ripristinato"


def test_spostare_aggiungere_o_cambiare_prima_del_rosso_va_bene(tmp_path):
    s = Specifica(_progetto(tmp_path))
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert f(1) == 9\n", encoding="utf-8")
    s.controlla(True, set())
    (tmp_path / "tests").mkdir()
    (tmp_path / "test_a.py").replace(tmp_path / "tests" / "test_a.py")
    (tmp_path / "tests" / "test_b.py").write_text("def test_b():\n    assert 1\n", encoding="utf-8")
    assert s.controlla(False, set()) == []


def test_i_test_dell_agente_li_puo_cambiare(tmp_path):
    s = Specifica(tmp_path)
    _progetto(tmp_path)
    s.controlla(True, set())
    (tmp_path / "test_a.py").unlink()
    assert s.controlla(False, set()) == []


# --- script -------------------------------------------------------------------


@pytest.mark.parametrize("codice,stato", [
    ("run({cmd!r})", "verde"),
    ("run({cmd!r}); write('m.py', 'x = 2')", "non_verificato"),
    ("write('test_r.py', 'def test_r():\\n    assert 0'); run({cmd!r})", "rossa"),
])
def test_le_verifiche_dentro_script_entrano_nel_registro(tmp_path, codice, stato):
    (tmp_path / "test_v.py").write_text("def test_v():\n    assert 1\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")
    comando = f'"{sys.executable}" -m pytest -q'
    risultato = dispatch(ctx, "script", {"code": codice.format(cmd=comando)})
    r = registro()
    r.record("script", risultato)
    assert r.stato() == stato, risultato


# --- turni ----------------------------------------------------------------------


class Copione:
    def __init__(self, passi: list[list[StreamEvent]]) -> None:
        self.passi = iter(passi)

    def stream(self, _messaggi: Any, tools: Any, _params: Any, **_: Any):
        if not tools:
            yield StreamEvent("content", text=revisore_mod.NON_CONCLUSA)
            return
        yield from next(self.passi, [StreamEvent("content", text="Fatto.")])


def _call(nome: str, ident: str, **args: Any) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": nome, "arguments": json.dumps(args)})


def _gira(tmp_path: Path, passi, **opzioni: Any):
    messaggi = [{"role": "user", "content": "correggi m.py"}]
    eventi = list(agent.run_turn(
        backend=Copione(passi), params=GenParams(model="finto"),
        tools_schema=[*TOOLS_SCHEMA, *SCRIPT_TOOLS, *LAVORATORE_TOOLS],
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"), ui_messages=messaggi,
        system_prompt="SYS", env_header=None, max_steps=16, require_plan=False, compact_history=False,
        auto_preview=False, estratto_pensiero=False, libreria_attiva=False,
        **{"profilo": "capace", **opzioni}))
    return eventi, messaggi


def _verde() -> list[list[StreamEvent]]:
    return [[_call("write_file", "w1", filepath="m.py", content="def f():\n    return 1\n"),
             _call("write_file", "w2", filepath="test_m.py",
                   content="from m import f\n\n\ndef test_f():\n    assert f() == 1\n")],
            [_call("run_command", "r1", command=PYTEST)]]


def test_modifica_dopo_il_verde_un_sollecito_e_poi_non_verificato(tmp_path):
    passi = [*_verde(), [_call("edit_file", "e1", filepath="m.py", old_string="return 1",
                               new_string="return 2")]]
    eventi, messaggi = _gira(tmp_path, passi)
    assert [m["rete"] for m in messaggi if m.get("rete")] == ["superata"]
    assert eventi[-1].reason == "completed"
    assert eventi[-1].qualita["stato"] == "non_verificato"
    assert eventi[-1].qualita["codice_cambiato"] is True


def test_risposta_tagliata_si_riprende_una_volta(tmp_path):
    tagliata = [StreamEvent("content", text="Restano due punti: 1."),
                StreamEvent("usage", usage={"done_reason": "length"})]
    eventi, messaggi = _gira(tmp_path, [tagliata, [StreamEvent("content", text="Ecco tutto.")]])
    assert messaggi[-1]["content"] == "Ecco tutto."
    eventi, _ = _gira(tmp_path, [tagliata] * 5)
    assert any(isinstance(e, agent.AvvisoHarness) and "incompleta" in e.message for e in eventi)


def test_chiamata_xml_nel_testo():
    testo = '<ns:function_calls><ns:invoke name="write_file"></ns:invoke></ns:function_calls>'
    assert nomi_chiamate_nel_testo(testo) == ["write_file"]
    assert nomi_chiamate_nel_testo('<invoke name="altro">') == []


_APERTA = '<ns:function_calls>\n<ns:invoke name="run_command">\n<ns:parameter name="command">python3 - << 1\n'


def test_chiamata_tagliata_non_e_una_chiamata_scritta_come_testo():
    giro = _APERTA + "(1234567,'05,d')," * 3000
    assert segnali.chiamata_tagliata(giro) == "run_command"
    assert segnali.pezzo_ripetuto(giro)
    assert segnali.chiamata_tagliata('<ns:invoke name="run_command"></ns:invoke>') == ""
    assert segnali.chiamata_tagliata("Fatto.") == segnali.pezzo_ripetuto("Fatto.") == ""
    # Un file lungo e vario e' tagliato, ma non gira a vuoto.
    lungo = _APERTA + "\n".join(f"riga_{i} = {i * i}" for i in range(2000))
    assert segnali.chiamata_tagliata(lungo) and not segnali.pezzo_ripetuto(lungo)


def test_le_chiamate_tagliate_si_riprendono_e_non_riempiono_la_cronologia(tmp_path):
    tagliata = [StreamEvent("content", text=_APERTA + "(1234567,'05,d')," * 3000),
                StreamEvent("usage", usage={"done_reason": "length"})]
    buona = [StreamEvent("tool_call", tool_call={
        "id": "c1", "name": "list_files", "arguments": "{}"})]
    fine = [StreamEvent("content", text="Ecco l'elenco.")]
    # Cinque in tutto, ma mai piu' di quattro di fila.
    eventi, messaggi = _gira(tmp_path, [tagliata] * 3 + [buona] + [tagliata] * 2 + [fine])
    assert eventi[-1].reason == "completed"
    note = [m["content"] for m in messaggi if m.get("rete") == "tagliata"]
    assert len(note) == 5 and all("run_command" in n and "giro" in n for n in note)
    assert max(len(m.get("content") or "") for m in messaggi) < 2_000


def test_cinque_chiamate_tagliate_di_fila_chiudono_con_la_causa_vera(tmp_path):
    tagliata = [StreamEvent("content", text=_APERTA + "x = 1\n" * 3000)]
    eventi, messaggi = _gira(tmp_path, [tagliata] * 8)
    assert eventi[-1].reason == "error"
    assert "limite di token" in messaggi[-1]["content"]


# --- sotto-turni ------------------------------------------------------------------


class _Backend:
    def scope(self, _nome: str):
        return self


def _revisore(tmp_path: Path, run_turn: Any) -> dict[str, Any]:
    return revisore_mod.esegui(
        "compito", backend=_Backend(), params=GenParams(model="finto"), tools_schema=TOOLS_SCHEMA,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"), env_header=None, run_turn=run_turn)


def test_un_revisore_caduto_non_approva(tmp_path):
    def cade(**_: Any):
        yield StepStarted(step=1, total=10)
        yield AgentError("connessione chiusa")
        yield TurnFinished(reason="error", steps=1, usage={})

    esito = _revisore(tmp_path, cade)
    assert esito["concluso"] is False and esito["rilievi"] == ""
    assert "connessione" in esito["motivo"]


@pytest.mark.parametrize("fine,motivo", [
    ("max_steps", "10 passi"), ("completed", "prove rosse")])
def test_una_prova_rossa_non_spiegata_si_mostra_ma_non_e_un_rilievo(tmp_path, fine, motivo):
    def esaurito(**kw: Any):
        r = registro(("pytest .analisi/test_limiti.py -q", 1))
        kw["tool_ctx"].verification = r
        kw["ui_messages"].append({
            "role": "tool", "name": "run_command", "args": {"command": "pytest .analisi/test_limiti.py -q"},
            "content": busta("pytest .analisi/test_limiti.py -q", 1, stdout="ZeroDivisionError")})
        yield StepStarted(step=1, total=10)
        if fine == "completed":
            kw["ui_messages"].append({"role": "assistant", "content": revisore_mod.NESSUN_RILIEVO})
        yield TurnFinished(reason=fine, steps=10, usage={})

    esito = _revisore(tmp_path, esaurito)
    assert esito["concluso"] is False and motivo in esito["motivo"]
    assert esito["rilievi"] == "" and "ZeroDivisionError" in esito["prove"]


@pytest.mark.parametrize("testo,rilievi", [
    ('<x:invoke name="run_command"><x:parameter name="command">pytest</x:parameter></x:invoke>', ""),
    ("- m.py:1 -- vuoto -- solleva -- pytest -q", "- m.py:1 -- vuoto -- solleva -- pytest -q"),
])
def test_una_chiamata_scritta_non_e_un_rilievo(tmp_path, monkeypatch, testo, rilievi):
    from core import inference

    visti: list[Any] = []

    def servizio(_backend: Any, api: Any, *_a: Any, **_k: Any) -> str:
        visti.append(api)
        return testo

    monkeypatch.setattr(inference, "service_text", servizio)

    def esaurito(**kw: Any):
        kw["ui_messages"].append({"role": "assistant", "content": "provo ancora"})
        yield StepStarted(step=1, total=10)
        yield TurnFinished(reason="max_steps", steps=10, usage={})

    esito = revisore_mod.esegui(
        "compito", backend=_Backend(), params=GenParams(model="finto"), tools_schema=TOOLS_SCHEMA,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"), env_header=None,
        run_turn=esaurito, build_messages=agent.build_api_messages)
    assert "esito della revisione" in visti[0][-1]["content"]
    assert esito["rilievi"] == rilievi and esito["concluso"] is bool(rilievi)


def test_la_revisione_non_conclusa_si_vede_nel_turno(tmp_path, monkeypatch):
    monkeypatch.setattr(revisore_mod, "esegui", lambda *_a, **_k: {
        "rilievi": "", "passi": 10, "concluso": False, "motivo": "ha usato tutti i 10 passi",
        "prove": "`pytest .analisi/test_x.py` (exit 1)"})
    eventi, messaggi = _gira(tmp_path, _verde(), revisore=True)
    assert not any(m.get("rete") == "revisione" for m in messaggi), "non riapre il lavoro"
    scheda = next(e for e in eventi if isinstance(e, agent.ToolFinished) and e.name == "revisore")
    assert scheda.ok is False and revisore_mod.NON_CONCLUSA in scheda.result
    assert "test_x.py" in scheda.result, "la prova resta visibile"
    assert eventi[-1].reason == "completed", "non blocca l'autore"
    assert eventi[-1].qualita["revisione"] == "non_conclusa"


def test_un_lavoratore_caduto_lo_dice_al_padre(tmp_path):
    def cade(**kw: Any):
        kw["tool_ctx"].verification = registro(("pytest -q", 0))
        yield StepStarted(step=1, total=15)
        yield AgentError("connessione chiusa")
        yield TurnFinished(reason="error", steps=1, usage={})

    esito = lavoratore_mod.esegui(
        "compito", ("m.py",), "", backend=_Backend(), params=GenParams(model="finto"),
        tools_schema=TOOLS_SCHEMA, tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
        env_header=None, run_turn=cade, profilo="capace")
    assert "connessione" in esito["interrotto"] and "incompleto" in esito["nota"]
