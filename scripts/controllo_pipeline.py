"""Riproduce il codice di uscita di pytest con e senza filtro dell'output."""

import argparse
import json
import tempfile
from pathlib import Path

from benchmark_patch import AppState, populate, sandbox
from controprove_patch import reconstruct


def compare(folder):
    image = AppState().settings["docker_image"]
    source = folder / "2_riletture_A.diff"
    data = {}
    cmd = "cd /work && python -m pytest -q test_bug.py"
    for suffix in [" 2>&1 | tail -20", ""]:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            populate(ws, reconstruct(source))
            try:
                result = sandbox.run(cmd + suffix, ws, image=image, network=False, timeout_s=25)
                data[cmd + suffix] = {
                    "exit": result.returncode,
                    "last_lines": result.stdout.splitlines()[-3:],
                }
            finally:
                sandbox.stop(ws)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    result = json.dumps(compare(folder), indent=2)
    print(result)
    (folder / "pipeline.json").write_text(result, encoding="utf-8")
