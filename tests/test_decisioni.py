"""Lo strato decisionale: si astiene quando non sa, non ferma mai il turno, spento non esiste."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import agent
from core.backend import StreamEvent
from core.config import DEFAULTS, GenParams
from core.decisioni import turno as dt
from core.decisioni.strato import Cascata, Decisore, Registro
from core.tools import TOOLS_SCHEMA, ToolContext

SI, NO = {"si": .95, "no": .05}, {"si": .1, "no": .9}


def _cascata(*fn: Any, **k: Any) -> Cascata:
    return Cascata("prova", ("si", "no"), [Decisore(f"d{i}", f, **k) for i, f in enumerate(fn)])


def _lancia(_c):
    raise RuntimeError("giu'")


# --- il contratto -----------------------------------------------------------


def test_vince_il_primo_sicuro_e_gli_altri_non_partono():
    chiamati = []
    d = _cascata(lambda c: SI, lambda c: chiamati.append(1)).decidi({})
    assert (d.scelta, d.fonte, chiamati) == ("si", "d0", [])


@pytest.mark.parametrize("guasto", [
    _lancia,
    lambda c: "si",                          # malformata
    lambda c: {},
    lambda c: {"cancella_tutto": 1.0},       # classe inventata
    lambda c: {"si": float("nan")},
    lambda c: {"si": 7},
    lambda c: {"si": True},
    lambda c: {"si": .9, "no": .9},
    lambda c: {"si": .5, "no": .5},          # indeciso
    lambda c: None,
])
def test_un_decisore_che_non_va_passa_la_mano(guasto):
    assert _cascata(guasto).decidi({}).astenuta
    d = _cascata(guasto, lambda c: NO).decidi({})
    assert d.scelta == "no" and d.scartati


def test_chi_non_risponde_in_tempo_non_blocca():
    inizio = time.perf_counter()
    d = _cascata(lambda c: time.sleep(5) or SI, tempo_massimo_s=.05).decidi({})
    assert d.astenuta and time.perf_counter() - inizio < 1


def test_dopo_tre_guasti_si_spegne():
    volte = []
    c = _cascata(lambda _: volte.append(1) or _lancia(_))
    for _ in range(10):
        assert c.decidi({}).astenuta
    assert len(volte) == 3


# --- verifica automatica: cosa si puo' rilanciare ---------------------------


@pytest.mark.parametrize("comando", [
    "pytest -q", "python -m pytest -q test_m.py", "cd /work && python3 -m pytest", "ruff check .",
    "python -m py_compile m.py", "mypy core",
])
def test_ripetibile(comando):
    assert dt.ripetibile(comando)


@pytest.mark.parametrize("comando", [
    "pytest -q; rm -rf build", "pytest | tee log", "pytest > esito.txt", "pytest && git push", "ruff check --fix .",
    "ruff format .", "black .", "python deploy.py", "curl http://x", "pytest $(cat a)", "cd .. && pytest",
    "cd /etc && pytest", "npm test", "make test", "pytest\nrm a", "", "'",
])
def test_non_ripetibile(comando):
    assert not dt.ripetibile(comando)


# --- strumenti del turno ----------------------------------------------------


def _s(*nomi: str) -> list[dict[str, Any]]:
    return [{"type": "function", "function": {"name": n}} for n in nomi]


def _nomi(s: list[dict[str, Any]]) -> list[str]:
    return [t["function"]["name"] for t in s]


def test_restano_essenziali_richiamati_usati_e_sconosciuti():
    schema = _s("run_command", "sculta", "wiki_search", "manage_notes", "tool_nuovo")
    prima = [{"role": "assistant", "tool_calls": [{"function": {"name": "manage_notes"}}]}]
    assert _nomi(dt.strumenti_del_turno(schema, "correggi il bug", prima)) == [
        "run_command", "manage_notes", "tool_nuovo"]
    assert "sculta" in _nomi(dt.strumenti_del_turno(schema, "fai un STL"))


# --- dentro il turno --------------------------------------------------------


class Backend:
    api_style = "openai"

    def __init__(self, passi: list[list[StreamEvent]]) -> None:
        self.passi, self.visti = list(passi), []

    def stream(self, messages, params, tools=None, **_: Any):
        self.visti.append(json.loads(json.dumps(messages)))
        yield from self.passi.pop(0)
        yield StreamEvent("done")


def _call(nome: str, args: dict[str, Any], ident: str) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": nome, "arguments": json.dumps(args)})


def _modulo(corpo: str, ident: str) -> StreamEvent:
    return _call("write_file", {"filepath": "m.py", "content": corpo}, ident)


TEST = "from m import f\n\n\ndef test_f():\n    assert f(1) == 2\n"


def _gira(tmp_path: Path, passi: list[list[StreamEvent]], decisioni: Any):
    b = Backend(passi)
    messaggi = [{"role": "user", "content": "correggi m.py"}]
    eventi = list(agent.run_turn(
        backend=b, params=GenParams(model="fake"), tools_schema=TOOLS_SCHEMA,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"), ui_messages=messaggi,
        system_prompt="SYS", env_header=None, max_steps=8, require_plan=False, compact_history=False,
        auto_preview=False, estratto_pensiero=False, libreria_attiva=False, profilo="capace",
        decisioni=decisioni))
    return eventi, messaggi, b


def _passi(ultima: str) -> list[list[StreamEvent]]:
    return [
        [_modulo("def f(x):\n    return x + 1\n", "1"),
         _call("write_file", {"filepath": "test_m.py", "content": TEST}, "2")],
        [_call("run_command", {"command": f'"{Path(sys.executable).as_posix()}" -m pytest -q test_m.py'}, "3")],
        [_modulo(ultima, "4")],
        [StreamEvent("content", text="Fatto.")], [StreamEvent("content", text="Resta rosso.")],
        [StreamEvent("content", text="Resta rosso.")], [StreamEvent("content", text="Resta rosso.")],
    ]


def _note(messaggi: list[dict[str, Any]]) -> list[str]:
    return [m["content"] for m in messaggi if m.get("rete") == "verifica_automatica"]


def test_dopo_la_modifica_la_verifica_riparte_da_sola(tmp_path):
    d = dt.DecisioniTurno(verifica_automatica=True)
    eventi, messaggi, b = _gira(tmp_path, _passi("def f(x):\n    return 1 + x\n"), d)
    (nota,) = _note(messaggi)
    assert "passa" in nota and any("rilanciato" in str(m.get("content")) for m in b.visti[3])
    assert eventi[-1].usage["nudges"]["verifica_automatica"] == 1


def test_un_rosso_automatico_non_lascia_chiudere_in_verde(tmp_path):
    """La guardia contro i falsi successi: il verde di prima non copre la modifica dopo."""
    d = dt.DecisioniTurno(verifica_automatica=True)
    eventi, messaggi, _ = _gira(tmp_path, _passi("def f(x):\n    return x + 2\n"), d)
    assert "fallisce" in _note(messaggi)[0]
    assert eventi[-1].qualita["stato"] == "rossa"


def test_spento_non_rilancia_niente(tmp_path):
    _, messaggi, _ = _gira(tmp_path, _passi("def f(x):\n    return 1 + x\n"), None)
    assert not _note(messaggi)


def test_l_ombra_registra_e_non_cambia_il_turno(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    file = tmp_path / "ombra.jsonl"
    finale = "def f(x):\n    return 1 + x\n"
    _, _, con = _gira(a, _passi(finale), dt.DecisioniTurno(ombra=True, registro=Registro(file)))
    _, _, senza = _gira(b, _passi(finale), None)
    assert len(con.visti) == len(senza.visti)
    assert [len(v) for v in con.visti] == [len(v) for v in senza.visti]
    righe = [json.loads(r) for r in file.read_text(encoding="utf-8").splitlines()]
    assert [r["fatta"] for r in righe] == ["scrivi", "verifica", "scrivi", "chiudi"]
    assert "return" not in file.read_text(encoding="utf-8")


def test_di_serie_e_tutto_spento():
    assert not any(DEFAULTS[k] for k in ("decisioni_ombra", "verifica_automatica", "strumenti_essenziali"))
    assert dt.dalle_impostazioni(DEFAULTS) is None
