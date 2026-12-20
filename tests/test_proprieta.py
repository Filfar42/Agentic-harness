"""Le aspettative vengono dai test. La generazione non richiede un modello."""

import ast
import json

import pytest

from core.ciclo import controprove as cp
from core.ciclo.proprieta import genera
from core.tools import ToolContext

SOURCE = """
def test_price_net():
    assert price({"net": "abc"}) == cost("abc")
"""
REQUEST = "Applica la stessa formula per net e gross."


def test_stabilita_non_normalizza_i_dati():
    msg = "assert 0x1234 != 0x4567\nwhere <function main.<locals>.read at 0xab012f>"
    assert cp._errore_stabile(msg) == "assert 0x1234 != 0x4567\nwhere <function main.<locals>.read>"


def test_equivalenza_campi_preserva_valore_e_aspettativa():
    assert not genera(SOURCE, "Considera net e gross.")
    generated = genera(SOURCE, REQUEST)
    assert list(generated) == ["test_sonda_campi_price_net"]
    code = next(iter(generated.values()))
    assert "price({'gross': 'abc'}) == cost('abc')" in code
    assert genera(SOURCE, REQUEST) == generated


def test_non_cambia_un_valore_atteso():
    source = "def test_config():\n    assert load() == expected({'net': 'ABC'})\n"
    assert not genera(source, REQUEST + " Case-insensitive.")


def test_rappresentazione_alternativa_non_cambia_helper_globale():
    source = """
def send(lo, hi):
    return check({"id": 2, "left": lo, "right": hi}, {"id": 2, "limits": f"{lo}:{hi}"})

def test_limits():
    assert send(1, 4)
    assert not send(1, 0)
"""
    (probe,) = genera(source, "").values()
    assert "check({'id': 2}, {'id': 2, 'limits': f'{lo}:{hi}'})" in probe
    assert "assert send(1, 4)" in probe
    assert "assert not _sonda_send(1, 0)" in probe
    assert isinstance(ast.parse(probe).body[0].body[0], ast.FunctionDef)
    assert not genera(source.replace('f"{lo}:{hi}"', 'f"{lo}"'), "")


def test_invarianza_e_rifiuto_ripetuto():
    source = """
def test_guard():
    state = load()
    before = state.copy()
    with pytest.raises(ValueError):
        apply(state, "AbC")
    assert state == before
"""
    probes = genera(source, "Case-insensitive. On failure leave state unchanged.")
    assert "apply(state, 'aBc')" in probes["test_sonda_maiuscole_guard"]
    assert probes["test_sonda_rifiuto_guard"].count("assert state == before") == 2


def test_ignora_fixture_decoratori_ed_effetti_globali():
    assert not genera("@decorator\n" + SOURCE.strip(), REQUEST)
    assert not genera(SOURCE.replace("net()", "net(fixture)"), REQUEST)
    assert not genera("raise RuntimeError('mai eseguito')", REQUEST)
    names = genera(
        "".join(SOURCE.replace("test_price_net", f"test_t{i}") for i in range(6)), REQUEST
    )
    assert len(names) == 3


@pytest.mark.parametrize("base", ["passed", "skipped", "failed", "absent"])
def test_automatico_senza_modello_con_controllo_originale(tmp_path, monkeypatch, base):
    test = tmp_path / "test_price.py"
    test.write_text(SOURCE)
    ctx = ToolContext(workspace=str(tmp_path), sandbox="docker", controprove_automatiche=True)
    policy = cp.Controprove()
    policy.modifica("edit_file", {"filepath": "lib.py", "new_string": "if a and b or c: pass"})
    calls = []

    def isolated(root, name, image, timeout, assertions):
        assert root != tmp_path
        assert "test_sonda_campi_price_net" in (root / name).read_text()
        calls.append(name)
        key = name + "::test_sonda_campi_price_net"
        assertions[key] = "assert 2 == 3"
        results = {key: "failed"}
        if base != "absent":
            results[name + "::test_price_net"] = base
        return results

    monkeypatch.setattr(cp, "_pytest", isolated)
    raw = json.dumps({"command": "pytest test_price.py", "returncode": 0, "esito": "ok"})
    result = json.loads(policy.completa(raw, ctx, None, None, REQUEST, lambda: False))
    expected = "controesempio" if base == "passed" else "inconcludente"
    assert result["controprova"]["stato"] == expected
    assert len(calls) == (2 if base == "passed" else 1)
    assert result["returncode"] == 0 and test.read_text() == SOURCE


def test_astensione_non_richiama_il_modello(tmp_path, monkeypatch):
    (tmp_path / "test_price.py").write_text(SOURCE)
    ctx = ToolContext(workspace=str(tmp_path), sandbox="docker", controprove_automatiche=True)
    policy = cp.Controprove()
    policy.modifica("edit_file", {"filepath": "lib.py", "new_string": "if a and b or c: pass"})
    monkeypatch.setattr(cp, "_pytest", lambda *args: pytest.fail("nessuna prova ammessa"))
    raw = json.dumps({"command": "pytest test_price.py", "returncode": 0})
    result = json.loads(policy.completa(raw, ctx, None, None, "Prezzo.", lambda: False))
    assert result["controprova"]["stato"] == "nessuna proprietà applicabile"
    assert "next_step" not in result
