"""Replay offline delle sole sonde segnalate, su sorgente storico già corretto."""

import argparse
import json
import tempfile
from pathlib import Path

from benchmark_patch import AppState, _pytest, populate, sources
from controprove_patch import reconstruct


def riferimento(case, probes, image, patch=None, dataset=None):
    """Un esito per funzione segnalata, senza contare due volte i ricontrolli."""
    if not probes:
        return {}
    files = (
        (dataset.sources if dataset else sources)(case, fixed=True)
        if patch is None
        else reconstruct(patch, case=case, dataset=dataset)
    )
    test = "test_bug.py"
    files[test] += ("\n\n" + "\n\n".join(probes.values()) + "\n").encode()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        populate(root, files)
        outcomes = _pytest(root, test, image, 20)
    keys = {f"{test}::{k}" for k in probes}
    assert keys <= outcomes.keys()
    if patch is None:
        assert all(v == "passed" for k, v in outcomes.items() if k not in keys)
    return {k: outcomes[k] for k in sorted(keys)}


def validate(folder, dataset=None):
    image = AppState().settings["docker_image"]
    results = {}
    final = {}
    for run in sorted(folder.glob("*_*_[FG].json")):
        data = json.loads(run.read_text(encoding="utf-8"))
        probes = {}
        for call in data["trace"]:
            report = call.get("controprova", {})
            if report.get("stato") == "controesempio":
                probes.update(report["funzioni"])
        if not probes:
            continue
        _, case, _ = run.stem.split("_")
        results[run.stem] = riferimento(case, probes, image, dataset=dataset)
        final[run.stem] = riferimento(
            case, probes, image, patch=run.with_suffix(".diff"), dataset=dataset
        )
    (folder / "validazione_sonde.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (folder / "sonde_finali.json").write_text(json.dumps(final, indent=2), encoding="utf-8")
    print(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    validate(parser.parse_args().folder)
