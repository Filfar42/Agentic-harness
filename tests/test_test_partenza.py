"""Test nuovi provati sul codice di partenza (``core/ciclo/test_partenza.py``)."""

from __future__ import annotations

from pathlib import Path

from core import agent as agent_mod
from core.backend import StreamEvent
from core.ciclo import test_partenza as tp
from core.config import GenParams
from core.tools import TOOLS_SCHEMA, ToolContext


def _scrivi(radice: Path, file: dict[str, str]) -> None:
    for rel, testo in file.items():
        percorso = radice / rel
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(testo, encoding="utf-8")


def test_trova_le_funzioni_nuove_e_cambiate(tmp_path):
    prima, dopo = tmp_path / "prima", tmp_path / "dopo"
    _scrivi(prima, {
        "app.py": "def f(): return 1\n",
        "tests/test_app.py": "def test_vecchio():\n    assert 1\n\ndef test_cambia():\n    assert 1\n",
    })
    _scrivi(dopo, {
        "app.py": "def f(): return 2\n",
        "tests/test_app.py": (
            "def test_vecchio():\n    assert 1\n\ndef test_cambia():\n    assert 2\n\n"
            "class TestNuova:\n    def test_metodo(self):\n        assert 1\n"
        ),
        "tests/test_altro.py": "def test_tutto_nuovo():\n    assert 1\n",
        "tests/conftest.py": "X = 1\n",
    })
    nodi, file_test = tp.funzioni_nuove(prima, dopo)
    assert nodi == [
        "tests/test_altro.py::test_tutto_nuovo",
        "tests/test_app.py::test_cambia",
        "tests/test_app.py::TestNuova::test_metodo",
    ]
    # Il codice non si copia: resta quello di partenza. Il conftest si'.
    assert set(file_test) == {"tests/test_app.py", "tests/test_altro.py", "tests/conftest.py"}


def test_solo_le_funzioni_tutte_verdi_sul_vecchio_vengono_riportate():
    esiti = {
        "t.py::test_verde": "passed",
        "t.py::test_rosso": "failed",
        "t.py::test_param[1]": "passed",
        "t.py::test_param[2]": "failed",
        "t.py::test_param_verde[1]": "passed",
        "t.py::test_param_verde[2]": "passed",
    }
    nodi = ["t.py::test_verde", "t.py::test_rosso", "t.py::test_param",
            "t.py::test_param_verde", "t.py::test_non_raccolto"]
    assert tp.passano_sul_vecchio(esiti, nodi) == ["t.py::test_verde", "t.py::test_param_verde"]


def test_la_copia_di_prova_ha_il_codice_vecchio_e_i_test_nuovi(tmp_path, monkeypatch):
    base = tmp_path / "ws"
    _scrivi(base, {"app.py": "VALORE = 1\n", "tests/test_app.py": "def test_x():\n    assert 1\n"})
    partenza = tp.Partenza()
    assert partenza.fotografa(base)
    _scrivi(base, {
        "app.py": "VALORE = 2\n",
        "tests/test_app.py": "def test_x():\n    assert 1\n\ndef test_y():\n    assert 2\n",
    })
    visto: dict = {}

    def finto(radice, nodi, image):
        visto["app"] = (radice / "app.py").read_text(encoding="utf-8")
        visto["test"] = (radice / "tests/test_app.py").read_text(encoding="utf-8")
        visto["nodi"] = nodi
        return {"tests/test_app.py::test_y": "passed"}

    monkeypatch.setattr(tp, "_esegui", finto)
    assert partenza.controlla(base, "img") == ["tests/test_app.py::test_y"]
    assert visto["app"] == "VALORE = 1\n"
    assert "test_y" in visto["test"]
    assert visto["nodi"] == ["tests/test_app.py::test_y"]
    partenza.chiudi()
    assert partenza.radice is None


class _ScriveUnTest:
    """Scrive un test nuovo, chiude il piano, poi riassume."""

    def __init__(self) -> None:
        self.passo = 0
        self.richieste: list[list[dict]] = []

    def stream(self, messages, tools, params):
        self.passo += 1
        self.richieste.append(messages)
        if self.passo == 1:
            yield StreamEvent("tool_call", tool_call={
                "id": "w1", "name": "write_file", "arguments":
                '{"filepath": "tests/test_nuovo.py", "content": "def test_nuovo():\\n    assert True\\n"}'})
        else:
            yield StreamEvent("content", text="fatto")
        yield StreamEvent("usage", usage={"done_reason": "stop"})


def test_ai_controlli_di_chiusura_il_modello_sa_quali_test_non_provano_niente(tmp_path, monkeypatch):
    (tmp_path / "tests").mkdir()
    monkeypatch.setattr(tp, "_esegui",
                        lambda radice, nodi, image: dict.fromkeys(nodi, "passed"))
    ctx = ToolContext(workspace=str(tmp_path), sandbox="docker")
    monkeypatch.setattr(agent_mod._Turno, "_pronto_per_chiudere", lambda self, step: True)
    be = _ScriveUnTest()
    schema = [t for t in TOOLS_SCHEMA if t["function"]["name"] == "write_file"]
    ui = [{"role": "user", "content": "scrivi un test"}]
    list(agent_mod.run_turn(
        backend=be, params=GenParams(model="f", num_ctx=32_768, max_tokens=2_000),
        tools_schema=schema, tool_ctx=ctx, ui_messages=ui, system_prompt="S",
        env_header="E", max_steps=4, require_summary=False, require_plan=False,
        compact_history=False, test_sul_codice_di_partenza=True,
    ))
    note = [m["content"] for m in ui if m.get("rete") == "controlli_chiusura"]
    assert note and "tests/test_nuovo.py::test_nuovo" in note[0]
    assert "<test_sul_codice_di_partenza>" in note[0]
