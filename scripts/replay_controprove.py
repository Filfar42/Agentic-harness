"""Replay a posteriori della selezione sui diff conclusivi. Non ricostruisce i turni."""

import argparse
import json
from pathlib import Path

from benchmark_patch import CASES
from core.ciclo.controprove import Controprove


def replay(folder):
    table = {}
    for patch in sorted(folder.glob("*_*_[ABCDEF].diff")):
        _, case, _ = patch.stem.split("_")
        lines = patch.read_text(encoding="utf-8").splitlines()[2:]
        policy = Controprove()
        policy.modifica(
            "edit_file",
            {
                "filepath": CASES[case][1],
                "new_string": "\n".join(line[1:] for line in lines if line.startswith("+")),
            },
        )
        table[patch.stem] = {"reason": policy.motivo(), "added": len(policy.additions)}
    for arm in sorted({k[-1] for k in table}):
        rows = [v for k, v in table.items() if k.endswith(arm)]
        print(arm, len(rows), sum(bool(r["reason"]) for r in rows))
    (folder / "replay_selezione.json").write_text(json.dumps(table, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    replay(parser.parse_args().folder)
