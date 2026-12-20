"""Guardie del confronto esterno, senza rete, backend o Docker."""

import csv
import importlib
import json
from collections import Counter
from pathlib import Path

import pytest


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("risultati_esterni")


def test_ordine_e_numero_di_repliche(runner):
    order = list(runner.harness.schedule())
    assert len(set(order)) == len(order) == 36
    for case in runner.data.CASES:
        first, second = [[arm for r, k, arm in order if r == rep and k == case] for rep in [1, 2]]
        assert sorted(first) == list("EFG") and first == second[::-1]
    for i in range(3):
        assert Counter(arm for _, _, arm in order[i::3]) == dict.fromkeys("EFG", 4)


def test_modello_sbagliato_blocca_il_gruppo(runner, monkeypatch):
    monkeypatch.setattr(runner.harness, "verify", lambda: None)
    monkeypatch.setattr(runner.harness.bp, "AppState", type("State", (), {"settings": {}}))
    monkeypatch.setattr(runner.harness, "model", lambda state: "Qwen4-35B-A3B-NVFP4.basalt")
    with pytest.raises(RuntimeError, match="incompatibile"):
        runner.harness.start(8)


def test_delta_solo_su_coppie_confrontabili(runner, tmp_path, monkeypatch):
    monkeypatch.setattr(runner.data, "DATA", tmp_path)
    for bits in (4, 8):
        out = tmp_path / f"q{bits}"
        out.mkdir()
        (out / "config.json").write_text(json.dumps({"file": str(bits), "think": "high"}))
        with (out / "turni.csv").open("w", newline="") as file:
            table = csv.writer(file)
            table.writerow(
                [
                    "id",
                    "solved",
                    "hidden_passed",
                    "passed",
                    "false_positives",
                    "seconds",
                    "tokens",
                    "steps",
                ]
            )
            for rep, case, arm in runner.harness.schedule():
                table.writerow(
                    [f"{rep}_{case}_{arm}", int(bits == 8 and arm == "F"), 4, 5, 0, 9, 800, 3]
                )
    runner.comparison()
    changes = json.loads((tmp_path / "q8_vs_q4.json").read_text())
    assert changes["all"]["solved"]["higher"] == 12
    assert len(changes["F"]["new_solutions"]) == 12
    assert not changes["all"]["regressions"]
    assert changes["G"]["solved"]["equal"] == 12
    (tmp_path / "q8" / "config.json").write_text(json.dumps({"think": "low"}))
    with pytest.raises(ValueError, match="non confrontabili"):
        runner.comparison()


def test_sonde_per_funzione_e_copertura_per_patch(runner):
    base = {"patch": "p", "hidden_failed": ["test"], "tokens": 0, "seconds": 0}
    pairs = {
        "p_F": dict(
            base,
            report={"stato": "controesempio"},
            reference={"a": "failed", "b": "failed", "c": "passed"},
        ),
        "p_G": dict(base, report={"stato": "nessuna proprietà applicabile"}, reference={}),
    }
    stats = runner.paired_summary(pairs)
    assert stats["F"]["false_positives"] == 2
    assert stats["F"]["patches_with_fp"] == 1
    assert stats["F"]["hidden_red_with_confirmed_alert"] == 1
    assert stats["G"]["usable"] == stats["G"]["reported"] == 0
    with pytest.raises(KeyError):
        runner.paired_summary({"p_F": pairs["p_F"]})
