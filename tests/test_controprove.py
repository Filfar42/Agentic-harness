"""Le sonde non sono strumenti del modello né verifiche ufficiali."""

import json
from types import SimpleNamespace

import pytest

from core import sandbox
from core.ciclo import controprove as cp
from core.config import GenParams
from core.tools import ToolContext, _esegui_comando
from core.verifiche import RegistroVerifiche, invoca_pytest

COMMAND = "cd /work && python -m pytest test_a.py -q 2>&1 | tail -20"
GREEN = json.dumps({"command": COMMAND, "returncode": 0, "esito": "ok"})
RED = json.dumps({"command": COMMAND, "returncode": 1, "esito": "FALLITO"})
PROBE = "def test_sonda_limite():\n    assert f(0) == 1"


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    tests = tmp_path / "test_a.py"
    tests.write_text("def test_a(): assert f(1) == 1\n", encoding="utf-8")
    ctx = ToolContext(workspace=str(tmp_path), sandbox="docker", proprieta_automatiche=False,
                     controprove_automatiche=True)
    policy = cp.Controprove()
    generated = []
    executions = []

    def generate(_, messages, params, should_stop):
        assert not should_stop()
        assert params.max_tokens <= 800
        generated.append(messages)
        return PROBE

    def execute(root, test, image, timeout, assertions):
        assert root != tmp_path and timeout <= 8
        assert PROBE in (root / test).read_text(encoding="utf-8")
        executions.append(test)
        key = test + "::test_sonda_limite"
        if len(executions) < 3:
            assertions[key] = "assert 0 == 1"
            return {key: "failed", "test_a.py::test_a": "passed"}
        return {key: "passed", "test_a.py::test_a": "passed"}

    monkeypatch.setattr(cp, "service_text", generate)
    monkeypatch.setattr(cp, "_pytest", execute)
    backend = SimpleNamespace(scope=lambda _: None)

    def check(result=GREEN, request="Verifica con pytest.", stop=False):
        return policy.completa(result, ctx, backend, GenParams(), request, lambda: stop)

    policy.modifica("edit_file", {"filepath": "a.py", "new_string": "return 1"})
    return ctx, policy, generated, executions, check


def test_reazione_automatica_e_ricontrollo(scenario):
    ctx, policy, gen, runs, check = scenario
    assert check() == GREEN and not gen
    assert check(RED) == RED and not gen
    result = json.loads(check())
    assert result["returncode"] == 0 and result["esito"] == "ok"
    assert result["controprova"]["funzioni"] == {"test_sonda_limite": PROBE}
    assert len(runs) == 2 and len(gen) == 1
    assert check() == GREEN
    assert not list(ctx.base.glob("*sonda*"))
    assert PROBE not in (ctx.base / "test_a.py").read_text()
    policy.modifica("edit_files", {"edits": [{"filepath": "a.py", "new_string": "return 2"}]})
    assert json.loads(check())["controprova"]["stato"] == "superata"
    assert check() == GREEN and len(runs) == 3 and len(gen) == 1


def test_ultimo_tentativo_senza_iniziativa(scenario):
    _, policy, gen, _, check = scenario
    policy.modifica("edit_file", {"filepath": "a.py", "new_string": "if a and b or c: pass"})
    assert check(None, "Non eseguire pytest.") is None
    assert check(None)["stato"] == "controesempio"
    assert len(gen) == 1 and check(None) is None


@pytest.mark.parametrize(
    "attr,value",
    [
        ("sandbox", "host"),
        ("perimetro", ("*.py",)),
        ("readonly_request", True),
        ("filtro_comandi", bool),
        ("tool_consentiti", frozenset({"run_command"})),
        ("controprove_automatiche", False),
        ("correzioni_in_attesa", lambda: True),
    ],
)
def test_confini(scenario, attr, value):
    ctx, policy, gen, runs, check = scenario
    policy.failure = True
    assert check(stop=True) == GREEN
    setattr(ctx, attr, value)
    assert check() == GREEN and not runs and not gen


@pytest.mark.parametrize(
    "text",
    [
        "assert False",
        "def test_sonda_a(): pass",
        "def test_sonda_errata(x): assert x",
        "@mark\ndef test_sonda_a(): assert False",
        "def test_sonda_a(): assert True\nprint(1)",
    ],
)
def test_scarti(text):
    assert not cp.funzioni(text)


@pytest.mark.parametrize("failure", ["instabile", "non_assert", "docker"])
def test_sonda_inattendibile(scenario, monkeypatch, failure):
    _, policy, _, _, check = scenario
    policy.failure = True
    calls = []

    def test(*args, assertions):
        calls.append(True)
        if failure == "docker":
            raise sandbox.SandboxError("offline")
        key = "test_a.py::test_sonda_limite"
        if failure == "instabile":
            assertions[key] = "errore"
        return {key: "failed" if len(calls) == 1 else "passed"}

    monkeypatch.setattr(cp, "_pytest", test)
    result = json.loads(check())
    assert result["controprova"]["stato"] in ("instabile", "inconcludente")
    assert result["returncode"] == 0 and not policy.pending


def test_identita_pipeline():
    assert invoca_pytest(COMMAND)
    assert not invoca_pytest('python -c "print(123) # pytest"')
    assert not invoca_pytest("pytest --collect-only")
    tracker = RegistroVerifiche()
    tracker.record("run_command", RED)
    assert tracker.unresolved
    tracker.record("run_command", json.dumps({"command": "pytest -v test_a.py", "returncode": 0}))
    assert not tracker.unresolved
    assert sandbox.pipeline_pytest(COMMAND)
    assert not sandbox.pipeline_pytest("pytest -q || exit 1")
    assert not sandbox.pipeline_pytest('python -c "print(\'pytest | tail\')"')
    assert sandbox.pipeline_pytest("pytest|tail")


def test_host_non_promuove_pipeline(tmp_path, monkeypatch):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host")

    def run(command, **kwargs):
        assert command == "pytest -q 2>&1"
        return SimpleNamespace(returncode=1, stdout="riga\n1 failed\n")

    monkeypatch.setattr("core.tools.run_bounded", run)
    proc = _esegui_comando(ctx, "pytest -q 2>&1 | tail -n 1", 5)
    assert proc.returncode == 1 and proc.stdout == "1 failed\n"
    assert "error" in json.loads(_esegui_comando(ctx, "pytest | tee log", 5))


def test_ancore_non_contano_come_modifiche():
    policy = cp.Controprove()
    common = "if a and b or c:\n    return 0\n"
    policy.modifica(
        "edit_file",
        {
            "filepath": "a.py",
            "old_string": common + "return 1",
            "new_string": common + "# if a and b or c\nreturn 2",
        },
    )
    assert not policy.motivo()
    assert policy.additions == ["return 2"]


def test_ciclo_inietta_controprova_senza_tool_dedicato(scenario, monkeypatch):
    from core import agent
    from core.backend import StreamEvent
    from tests.test_ciclo import _call, _gira

    ctx, _, gen, runs, _ = scenario
    original = agent.dispatch

    def dispatch(ctx, name, args):
        if name == "run_command":
            return GREEN
        return original(ctx, name, args)

    monkeypatch.setattr(agent, "dispatch", dispatch)
    source = ctx.base / "logic.py"
    source.write_text("a = 1\n")
    ctx.known_files.add("logic.py")
    calls = [
        [
            _call(
                "edit_file",
                {
                    "filepath": "logic.py",
                    "old_string": "a = 1",
                    "new_string": "if a and b or c: pass",
                },
                "edit",
            )
        ],
        [_call("run_command", {"command": COMMAND}, "test")],
        [StreamEvent("content", text="Ho valutato il risultato di pytest e la controprova.")],
    ]
    events, _, backend = _gira(
        ctx.base, calls, "Correggi logic.py. Verifica con pytest.", tool_ctx=ctx
    )
    assert len(gen) == 1 and len(runs) == 2
    assert any("test_sonda_limite" in str(m.get("content")) for m in backend.requests[2])
    assert events[-1].telemetry["controprove"][0]["stato"] == "controesempio"
