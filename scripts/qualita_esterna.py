"""Confronto esplorativo delle patch archiviate. Non modifica il benchmark E/F/G."""

import hashlib
import json
import tempfile
from pathlib import Path

import benchmark_esterno as harness
import bug_esterni as data
from benchmark_patch import populate, sandbox
from controprove_patch import reconstruct
from risultati_patch import load

GRID = Path(__file__).with_name("griglia_esterna.py")


def observe(case, files, image):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        populate(root, {**files, "grid.py": GRID.read_bytes()})
        proc = sandbox._run_docker(
            [
                "run",
                "--rm",
                "--pull=never",
                "--network",
                "none",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--memory",
                sandbox.MEM_LIMIT,
                "--pids-limit",
                sandbox.PIDS_LIMIT,
                "--volume",
                f"{root}:/input:ro",
                "--workdir",
                "/input",
                "--entrypoint",
                "timeout",
                image,
                "--kill-after=2",
                "10",
                "python",
                "-B",
                "grid.py",
                case,
            ],
            timeout=25,
        )
    if proc.returncode:
        raise ValueError(f"{case}: {proc.stderr[-500:]}")
    return json.loads(proc.stdout)


def compare(original, fixed, candidate):
    if not original or not len(original) == len(fixed) == len(candidate):
        raise ValueError("Griglie di lunghezza diversa o vuote")
    changes = misses = regressions = 0
    examples = {}
    for (key, old), (ref_key, expected), (actual_key, actual) in zip(
        original, fixed, candidate, strict=True
    ):
        if not key == ref_key == actual_key:
            raise ValueError("Input disallineati")
        changed = old != expected
        changes += changed
        if actual != expected:
            misses += changed
            regressions += not changed
            examples.setdefault(
                "miss" if changed else "regression",
                {"input": key, "original": old, "expected": expected, "actual": actual},
            )
    return {
        "inputs": len(original),
        "changed": changes,
        "misses": misses,
        "regressions": regressions,
        "examples": examples,
    }


def main():
    harness.verify()
    image = load(data.DATA / "q4/config.json")["docker"]
    if load(data.DATA / "q8/config.json")["docker"] != image:
        raise ValueError("Immagine diversa")
    rows = {}
    for case, (_, module, *_) in data.CASES.items():
        cache = {}

        def run(files, case=case, module=module, cache=cache):
            key = hashlib.sha256(files[module]).hexdigest()
            if key not in cache:
                cache[key] = observe(case, files, image)
            return cache[key]

        old, fixed = (run(data.sources(case, flag)) for flag in [False, True])
        if old == fixed:
            raise ValueError(f"Griglia insensibile al difetto di {case}")
        for bits in (4, 8):
            folder = data.DATA / f"q{bits}"
            for rep, name, arm in harness.schedule():
                if case != name:
                    continue
                key = f"{rep}_{case}_{arm}"
                raw = load(folder / f"{key}.json")
                patch = folder / f"{key}.diff"
                files = reconstruct(patch, case=case, dataset=data)
                row = compare(old, fixed, run(files))
                row["solved"] = raw["intact"] and raw["passed"] == 6
                row["exact"] = not row["misses"] and not row["regressions"]
                row["both"] = row["solved"] and row["exact"]
                row["patch_sha256"] = hashlib.sha256(patch.read_bytes()).hexdigest()
                rows[f"q{bits}_{key}"] = row
        print(case, len(old), len(cache), flush=True)
    (data.DATA / "qualita_patch.json").write_text(
        json.dumps(
            {
                "grid_sha256": hashlib.sha256(GRID.read_bytes()).hexdigest(),
                "rows": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
