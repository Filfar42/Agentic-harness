"""Sonde post hoc su read_file. Nessun codice prodotto da Qwen gira sull'host."""

import argparse
import json
import subprocess
import tempfile
from itertools import combinations
from pathlib import Path

from benchmark_patch import AppState, _pytest, populate, sources
from bug_storici import CASES

PROBES = r"""
def call(step, start, text, with_args=True):
    end = start + len(text.split("\n")) - 1
    args = {"filepath":"a.py"}
    if with_args:
        args.update(start_line=start, end_line=end)
    return step.registra_passo(1, [Chiamata("read_file", args, True,
        {"filepath":"a.py","range":f"{start}-{end}","content":text})])

def test_prima_senza_argomenti():
    assert call(Avanzamento(), 7, "abc", False)

def test_ultima_riga_intero_file():
    a = Avanzamento()
    assert a.registra_passo(1, [Chiamata("read_file", {"filepath":"a.py"}, True,
        {"filepath":"a.py","range":"intero file","content":"abc\ndef"})])
    assert not read(a, 2, 2, "def")

def test_riga_identica_altrove():
    a = Avanzamento()
    assert read(a, 1, 1, "abc")
    assert call(a, 7, "abc", False)

def test_riga_vuota_con_posizione():
    a = Avanzamento()
    assert read(a, 1, 1, "abc")
    assert call(a, 2, "", True)

def test_stesso_intervallo():
    a = Avanzamento()
    assert read(a, 1, 1, "abc")
    assert not read(a, 2, 1, "abc")
    assert a.diagnosi is not None

def test_ripristino_testo_gia_visto():
    a = Avanzamento()
    assert read(a, 1, 1, "abc")
    assert read(a, 2, 1, "xyz")
    assert not read(a, 3, 1, "abc")

def test_entrambi_i_file_in_batch():
    a = Avanzamento()
    files = [{"filepath":path,"start_line":1,"end_line":2} for path in ["a.py","b.py"]]
    result = [{"filepath":f["filepath"],"range":"1-2","content":"a\nb"} for f in files]
    assert a.registra_passo(1, [Chiamata("read_files", {"files":files}, True, {"files":result})])
    assert not read(a, 2, 2, "b", "b.py")
"""


def reconstruct(patch, fixed=False, case="riletture", dataset=None):
    mod = (dataset.CASES if dataset else CASES)[case][1]
    files = (dataset.sources if dataset else sources)(case, fixed)
    if patch and patch.stat().st_size:
        # git apply lavora solo su una copia temporanea, limitata al modulo valutato.
        with tempfile.TemporaryDirectory() as temp:
            populate(Path(temp), files)
            subprocess.run(
                ["git", "apply", "--include=" + mod, "--whitespace=nowarn", "-"],
                cwd=temp,
                input=patch.read_text(encoding="utf-8").encode(),
                check=True,
            )
            files[mod] = (Path(temp) / mod).read_bytes()
    return files


def evaluate(patch, image, fixed=False):
    files = reconstruct(patch, fixed)
    with tempfile.TemporaryDirectory() as tmp:
        populate(Path(tmp), {**files, "test_bug.py": (CASES["riletture"][4] + PROBES).encode()})
        return _pytest(Path(tmp), "test_bug.py", image, 25)


def distinguish(folder, table):
    """Selezione esatta su sette sonde, senza usare gli esiti riservati o il riferimento."""
    public = {
        test
        for test in json.loads((folder / "controlli.json").read_text())["riletture_False"]
        if test.startswith("test_bug.")
    }
    candidates = [
        key
        for key, checks in table.items()
        if key[0].isdigit() and all(checks.get(t) == "passed" for t in public)
    ]
    probes = sorted(set(table["riferimento"]) - public)
    pairs = list(combinations(candidates, 2))
    splits = {
        test: {(a, b) for a, b in pairs if table[a].get(test) != table[b].get(test)}
        for test in probes
    }
    discernible = set().union(*splits.values())
    smallest = next(
        subset
        for n in range(len(probes) + 1)
        for subset in combinations(probes, n)
        if set().union(*(splits[t] for t in subset)) == discernible
    )
    return {
        "candidates": candidates,
        "pairs": len(pairs),
        "discernible": len(discernible),
        "splits": {t: len(v) for t, v in splits.items()},
        "minimal_subset": smallest,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    image = AppState().settings["docker_image"]
    table = {
        "originale": evaluate(None, image),
        "riferimento": evaluate(None, image, True),
    }
    assert set(table["riferimento"].values()) == {"passed"}, table
    for patch in sorted(folder.glob("*_riletture_*.diff")):
        table[patch.stem] = evaluate(patch, image)
    for name, result in table.items():
        print(name, [k for k, v in result.items() if v != "passed"])
    (folder / "controprove.json").write_text(json.dumps(table, indent=2), encoding="utf-8")
    selection = distinguish(folder, table)
    print(selection)
    (folder / "disaccordo.json").write_text(json.dumps(selection, indent=2), encoding="utf-8")
