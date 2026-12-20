"""Confronto sulle stesse patch archiviate. Esegue i generatori senza il filtro adattivo."""

import argparse
import json
import tempfile
import time
from pathlib import Path

from benchmark_patch import CASES, AppState, populate, tools
from controprove_patch import reconstruct
from valida_sonde import riferimento

from core.ciclo.controprove import Controprove
from core.telemetry import TrackedBackend


def replay(state, patch, arm, dataset=None):
    raw = json.loads(patch.with_suffix(".json").read_text(encoding="utf-8"))
    assert raw["intact"] and all(
        v == "passed" for k, v in raw["checks"].items() if k.startswith("test_bug.")
    )
    _, case, _ = patch.stem.split("_")
    _, module, _, issue, _, _ = (dataset.CASES if dataset else CASES)[case]
    task = (
        f"{issue} Correggi solo {module}. Hai un caso riproducibile in test_bug.py. "
        "Verifica con pytest. Non modificare i test."
    )
    image = state.settings["docker_image"]
    backend = TrackedBackend(state.backend())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        populate(root, reconstruct(patch, case=case, dataset=dataset))
        ctx = tools.ToolContext(
            workspace=tmp,
            sandbox="docker",
            docker_image=image,
            sandbox_network=False,
            proprieta_automatiche=arm == "G",
        )
        check = Controprove()
        check.fragments.append(patch.read_text(encoding="utf-8"))
        started = time.monotonic()
        try:
            report = check._prova(
                root,
                "test_bug.py",
                {},
                ctx,
                backend,
                state.gen_params(),
                task,
                lambda: time.monotonic() - started > 25,
            )
        except (ValueError, SyntaxError):
            report = {"stato": "inconcludente"}
        elapsed = round(time.monotonic() - started, 3)
    usage = backend.collector.totals()
    assert usage["usage_missing_calls"] == 0
    assert usage["calls"] == int(arm == "F")
    verdicts = riferimento(case, report.get("funzioni", {}), image, dataset=dataset)
    return {
        "patch": patch.stem,
        "arm": arm,
        "seconds": elapsed,
        "tokens": usage["usage_total_tokens"] if usage["calls"] else 0,
        "hidden_failed": [k for k, v in raw["checks"].items() if v != "passed"],
        "report": report,
        "reference": verdicts,
    }


def compare(folder, out, baseline=None):
    state = AppState()
    state.memories = []
    state.settings.update(sandbox="docker", progetti=[], profilo_agente="capace")
    results = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    if baseline:
        # A parità di corpus, congela il controllo stocastico mentre si cambia G.
        saved = json.loads(baseline.read_text(encoding="utf-8"))
        for path in folder.glob("*_*_[EF].diff"):
            key = path.stem + "_F"
            assert saved[key]["patch"] == path.stem and saved[key]["arm"] == "F"
            results.setdefault(key, saved[key])
    for i, patch in enumerate(sorted(folder.glob("*_*_[EF].diff"))):
        for arm in "FG" if i % 2 == 0 else "GF":
            key = patch.stem + "_" + arm
            if key not in results:
                result = replay(state, patch, arm)
                results[key] = result
                out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                print(key, result["report"]["stato"], result["reference"], flush=True)
    for arm in "FG":
        runs = [r for r in results.values() if r["arm"] == arm]
        print(
            arm,
            len(runs),
            "patches",
            sum(bool(r["reference"]) for r in runs),
            "alerts",
            sum(v == "failed" for r in runs for v in r["reference"].values()),
            "FP",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    compare(args.folder, args.out, args.baseline)
