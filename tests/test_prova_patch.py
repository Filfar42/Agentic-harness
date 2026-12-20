"""Il confronto non concede permessi e non certifica il workspace originale."""

import json
from pathlib import Path

import pytest

from core import sandbox
from core.strumenti import esperimento
from core.tools import ToolContext, dispatch


@pytest.fixture
def scenario(tmp_path):
    (tmp_path / "logic.py").write_text("a=0\nb=0\nc=0\n", encoding="utf-8")
    (tmp_path / "test_logic.py").write_text(
        "from logic import a,b,c\ndef test_interaction(): assert (a and b) or c\n"
        "def test_compat(): assert not c\n", encoding="utf-8")
    (tmp_path / ".env").write_text("privato", encoding="utf-8")
    edits = [{"filepath": "logic.py", "old_string": f"{k}=0", "new_string": f"{k}=1"}
             for k in "abc"]
    return ToolContext(workspace=str(tmp_path)), {"test": "test_logic.py", "edits": edits}


def run(scenario):
    ctx, args = scenario
    return json.loads(dispatch(ctx, "prova_patch", args))


def test_cambio_del_test_invalida_la_conferma(scenario, monkeypatch):
    ctx, args = scenario
    args["edits"] = args["edits"][:1]

    def cambia(root, *_):
        (ctx.base / "test_logic.py").write_text("def test_b(): pass", encoding="utf-8")
        return {"test_a": "passed" if "a=1" in (root / "logic.py").read_text() else "failed"}

    monkeypatch.setattr(esperimento, "_pytest", cambia)
    report = run(scenario)
    assert "modificati" in report["error"]
    assert not report["applicata"] and not report.get("minima_confermata")


def test_interazione_e_regressione(scenario, monkeypatch):
    ctx, _ = scenario
    calls = []

    def isolated(args, timeout):
        assert timeout <= 35 and "--rm" in args and "--read-only" in args
        assert args[args.index("--network") + 1] == "none"
        volume = args[args.index("--volume") + 1]
        assert volume.endswith(":/input:ro")
        root = Path(volume.removesuffix(":/input:ro"))
        assert root != ctx.base and not (root / ".env").exists()
        text = (root / "logic.py").read_text(encoding="utf-8")
        ids = tuple(i for i, k in enumerate("abc", 1) if f"{k}=1" in text)
        calls.append(ids)
        outcome = {
            "interaction": "passed" if 3 in ids or ids == (1, 2) else "failed",
            "compat": "failed" if 3 in ids else "passed",
        }
        return sandbox.CommandResult(int("failed" in outcome.values()),
                                     "\nHARNESS_RESULTS=" + json.dumps(outcome), "")

    monkeypatch.setattr(sandbox, "_run_docker", isolated)
    report = run(scenario)
    assert report["minima_confermata"] == [1, 2]
    assert report["prove"][2]["regressioni"] == 1
    assert calls == [(), (1,), (2,), (3,), (1, 2), (1, 3), (2, 3), (), (1, 2)]
    assert not report["applicata"] and not ctx.touched_files and not ctx.known_files
    assert (ctx.base / "logic.py").read_text(encoding="utf-8") == "a=0\nb=0\nc=0\n"


@pytest.mark.parametrize("case", ["flaky", "missing", "skip", "green", "stop", "steer", "docker"])
def test_nessuna_promozione(scenario, monkeypatch, case):
    ctx, args = scenario
    args["edits"] = args["edits"][:1]
    calls = []

    def result(*_):
        calls.append(1)
        if case == "docker":
            raise sandbox.SandboxError("offline")
        if len(calls) == 1 and case != "green":
            return {"a": "failed"}
        if case == "missing":
            return {"b": "passed"}
        return {"a": "skipped" if case == "skip" else "passed"}

    ctx.ferma_attesa = lambda: case == "stop" and bool(calls)
    ctx.correzioni_in_attesa = lambda: case == "steer" and bool(calls)
    monkeypatch.setattr(esperimento, "_pytest", result)
    report = run(scenario)
    assert not report.get("minima_confermata")
    if case == "skip":
        assert report["prove"][0]["regressioni"] == 1
    else:
        assert report["error"]
    if case in ("stop", "steer", "green"):
        assert len(calls) == 1


@pytest.mark.parametrize("case", ["host", "readonly", "permissions", "test", "limit", "outside"])
def test_confini(scenario, monkeypatch, case):
    ctx, args = scenario
    monkeypatch.setattr(esperimento, "_pytest", lambda *_: pytest.fail("Docker inatteso"))
    if case == "host":
        ctx.sandbox = "host"
    elif case == "readonly":
        ctx.readonly_request = True
    elif case == "permissions":
        ctx.tool_consentiti = frozenset({"prova_patch"})
    elif case == "limit":
        args["edits"] *= 2
    else:
        args["edits"][0]["filepath"] = "test_logic.py" if case == "test" else "../outside.py"
    assert run(scenario)["error"]
