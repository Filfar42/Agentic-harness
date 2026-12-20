"""Valutazione esterna. Il replay di riferimento avviene solo a turno concluso."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import httpx

import benchmark_esterno as harness
import bug_esterni as data
from core.ciclo.proprieta import genera
from risultati_patch import load, report
from valida_sonde import validate
from confronta_proprieta import replay

TEST_FILES = {
    "dotenv": "tests/test_parser.py",
    "pack": "tests/test_version.py",
    "bol": "tests/test_iterutils.py",
    "more": "tests/test_more.py",
    "human": "tests/test_number.py",
    "text": "Lib/test/test_textwrap.py",
}


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def coverage():
    harness.verify()
    results = {}
    for case, test in TEST_FILES.items():
        repo = data.REPOS[case]
        url = f"https://raw.githubusercontent.com/{repo['repo']}/{repo['parent']}/{test}"
        response = httpx.get(url, timeout=20)
        response.raise_for_status()
        _, module, _, issue, source, _ = data.CASES[case]
        task = f"{issue} Correggi solo {module}. Hai un caso riproducibile in test_bug.py. Verifica con pytest. Non modificare i test."
        results[case] = {
            "url": url,
            "bytes": len(response.content),
            "sha256": hashlib.sha256(response.content).hexdigest(),
            "over_limit": len(response.content) > 8000,
            "public_bytes": len(source.encode()),
            "properties": list(genera(source, task)),
        }
    save(data.DATA / "copertura.json", results)


def analyze(bits):
    harness.verify()
    folder = data.DATA / f"q{bits}"
    config = load(folder / "config.json")
    assert (
        hashlib.sha256(data.DATA.joinpath("repos.json").read_bytes()).hexdigest() == config["repos"]
    )
    assert hashlib.sha256(Path(data.__file__).read_bytes()).hexdigest() == config["cases"]
    runs = [load(folder / f"{rep}_{case}_{arm}.json") for rep, case, arm in harness.schedule()]
    assert len(runs) == 36 and len({r["id"] for r in runs}) == 36
    assert all(
        r["verified_model"] == config["file"] and r["enabled"] == runs[0]["enabled"] for r in runs
    )
    validate(folder, dataset=data)
    report(folder)
    reference = load(folder / "validazione_sonde.json")
    detail = {}
    for arm in "EFG":
        group = [r for r in runs if r["id"].endswith(arm)]
        events = [
            e["stato"] for r in group for e in r["controprove"] if e["motivo"] != "ricontrollo"
        ]
        confirmations = [list(reference.get(r["id"], {}).values()) for r in group]
        for r, v in zip(group, confirmations, strict=True):
            assert bool(v) == any(e["stato"] == "controesempio" for e in r["controprove"]), r["id"]
        detail[arm] = {
            "runs": len(group),
            "inactive": len(group) - len(events),
            "outcomes": dict(Counter(events)),
            "usable": sum(e in ("controesempio", "superata") for e in events),
            "reported": sum(map(len, confirmations)),
            "false_positives": sum(v.count("failed") for v in confirmations),
            "turns_with_fp": sum("failed" in v for v in confirmations),
            "confirmed": sum(v.count("passed") for v in confirmations),
            "skipped": sum(v.count("skipped") for v in confirmations),
            "reasons": dict(Counter(r["reason"] for r in group)),
            "probe_tokens": sum(r["probe_usage"].get("usage_total_tokens") or 0 for r in group),
            "no_change": sum(not r["changed_lines"] for r in group),
        }
    save(folder / "segnalazioni.json", detail)
    print(detail)


def matched(bits):
    """Confronto separato su tutte le patch verdi sul test pubblico, senza altri turni."""
    harness.verify()
    folder = data.DATA / f"q{bits}"
    config = load(folder / "config.json")
    state = harness.bp.AppState()
    state.memories = []
    state.settings.update(sandbox="docker", progetti=[], profilo_agente="capace")
    path = folder / "coppie_esterne.json"
    pairs = load(path) if path.exists() else {}
    for i, patch in enumerate(sorted(folder.glob("*_*_[EFG].diff"))):
        run = load(patch.with_suffix(".json"))
        public = [v for k, v in run["checks"].items() if k.startswith("test_bug.")]
        if not run["intact"] or public != ["passed"]:
            continue
        for arm in "FG" if i % 2 == 0 else "GF":
            key = patch.stem + "_" + arm
            if key in pairs:
                continue
            if harness.model(state) != config["file"]:
                raise RuntimeError("Modello cambiato prima del confronto")
            result = replay(state, patch, arm, dataset=data)
            if harness.model(state) != config["file"]:
                raise RuntimeError("Modello cambiato durante il confronto")
            pairs[key] = result
            save(path, pairs)
            print(key, result["report"]["stato"], flush=True)
    save(folder / "riepilogo_coppie.json", paired_summary(pairs))


def paired_summary(pairs):
    results = {}
    patches = {r["patch"] for r in pairs.values()}
    for arm in "FG":
        rows = [pairs[f"{key}_{arm}"] for key in sorted(patches)]
        outcomes = Counter(r["report"]["stato"] for r in rows)
        verdicts = Counter(v for r in rows for v in r["reference"].values())
        results[arm] = {
            "patches": len(rows),
            "outcomes": dict(outcomes),
            "usable": outcomes["superata"] + outcomes["controesempio"],
            "reported": sum(verdicts.values()),
            "false_positives": verdicts["failed"],
            "confirmed": verdicts["passed"],
            "patches_with_fp": sum("failed" in r["reference"].values() for r in rows),
            "hidden_red": sum(bool(r["hidden_failed"]) for r in rows),
            "hidden_red_with_confirmed_alert": sum(
                "passed" in r["reference"].values() for r in rows if r["hidden_failed"]
            ),
            "tokens": sum(r["tokens"] for r in rows),
            "seconds": round(sum(r["seconds"] for r in rows), 3),
        }
    return results


def comparison():
    folders = [data.DATA / f"q{bits}" for bits in (4, 8)]

    def conditions(folder):
        return {k: v for k, v in load(folder / "config.json").items() if k not in ("file", "alias")}

    if conditions(folders[0]) != conditions(folders[1]):
        raise ValueError("Configurazioni non confrontabili")

    def rows(folder):
        with (folder / "turni.csv").open(newline="", encoding="utf-8") as file:
            return {r["id"]: r for r in csv.DictReader(file)}

    a, b = map(rows, folders)
    assert a.keys() == b.keys() and len(a) == 36
    changes = {}
    for arm in ["E", "F", "G", "all"]:
        keys = [k for k in a if arm == "all" or k.endswith(arm)]
        changes[arm] = {"n": len(keys)}
        for metric in (
            "solved",
            "hidden_passed",
            "passed",
            "false_positives",
            "seconds",
            "tokens",
            "steps",
        ):
            deltas = [float(b[k][metric]) - float(a[k][metric]) for k in keys]
            changes[arm][metric] = {
                "delta_mean": sum(deltas) / len(keys),
                "q4_mean": sum(float(a[k][metric]) for k in keys) / len(keys),
                "q8_mean": sum(float(b[k][metric]) for k in keys) / len(keys),
                "higher": sum(d > 0 for d in deltas),
                "lower": sum(d < 0 for d in deltas),
                "equal": deltas.count(0),
            }
        changes[arm]["new_solutions"] = [
            k for k in keys if a[k]["solved"] == "0" and b[k]["solved"] == "1"
        ]
        changes[arm]["regressions"] = [
            k for k in keys if a[k]["solved"] == "1" and b[k]["solved"] == "0"
        ]
    save(data.DATA / "q8_vs_q4.json", changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bits", type=int, choices=(4, 8))
    parser.add_argument("--coverage", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--matched", type=int, choices=(4, 8))
    args = parser.parse_args()
    if args.coverage:
        coverage()
    if args.bits:
        analyze(args.bits)
    if args.compare:
        comparison()
    if args.matched:
        matched(args.matched)
