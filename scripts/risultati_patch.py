"""Ricalcola misure e confronti dai file prodotti da benchmark_patch.py."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def record(path, control):
    raw = load(path)
    rep, case, arm = raw["id"].split("_")
    expected = control[f"{case}_True"]
    assert path.with_suffix(".diff").is_file()
    assert raw["missing"] == 0
    if "verified_model" in raw:
        config = load(path.parent / "config.json")
        assert raw["model"] == config["alias"] and raw["verified_model"] == config["file"]
    else:
        assert raw["model"] == "qwen4"
    assert ("prova_patch" in raw["enabled"]) == (arm != "A")
    tests = raw["checks"]
    public = [t for t in expected if t.startswith("test_bug.")]
    private = [t for t in expected if t.startswith("test_extra.")]
    assert len(private) == 5
    ok = {t for t, v in tests.items() if v == "passed"}
    calls = raw["trace"]
    events = raw.get("controprove", [])
    probes = [t["controprova"] for t in calls if "controprova" in t]
    tool = [t for t in calls if t["tool"] == "prova_patch"]
    confirmed = False
    for t in tool:
        try:
            confirmed |= bool(json.loads(t["report"]).get("minima_confermata"))
        except json.JSONDecodeError:
            continue
    return {
        "id": raw["id"],
        "arm": arm,
        "case": case,
        "rep": int(rep),
        "seconds": raw["elapsed"],
        "steps": raw["steps"],
        "calls": raw["calls"],
        "input": raw["input"],
        "output": raw["output"],
        "tokens": raw["input"] + raw["output"],
        "passed": len(set(expected) & ok),
        "tests": len(expected),
        "hidden_passed": len(set(private) & ok),
        "public_green": int(set(public) <= ok),
        "solved": int(set(expected) == ok and raw["intact"]),
        "reason": raw["reason"],
        "intact": int(raw["intact"]),
        "lines": raw["changed_lines"],
        "tool_calls": len(calls),
        "plan": sum(t["tool"] == "manage_plan" for t in calls),
        "used": int(bool(tool)),
        "attempts": len(tool),
        "confirmed": int(confirmed),
        "experiment_s": round(sum(t["seconds"] for t in tool), 3),
        "read_ms": raw["reads"]["wall_ms"],
        "auto": int(bool(events)),
        "alerts": int(any(e["stato"] == "controesempio" for e in events)),
        "generated_tests": sum(p.get("sonde", 0) for p in probes if p["motivo"] != "ricontrollo"),
        "rechecks": sum(e["motivo"] == "ricontrollo" for e in events),
        "auto_s": round(sum(e["secondi"] for e in events), 3),
    }


def aggregate(group):
    counts = [
        "passed",
        "tests",
        "hidden_passed",
        "public_green",
        "solved",
        "intact",
        "used",
        "attempts",
        "confirmed",
        "plan",
        "calls",
        "auto",
        "alerts",
        "generated_tests",
        "rechecks",
    ]
    metrics = ["seconds", "steps", "input", "output", "tokens", "lines", "experiment_s", "auto_s"]
    summary = {"n": len(group)}
    for k in counts:
        summary[k] = sum(r[k] for r in group)
    for k in metrics:
        series = [r[k] for r in group]
        summary[k] = {
            "mean": round(mean(series), 3),
            "median": round(median(series), 3),
            "total": round(sum(series), 3),
        }
    summary["read_pct"] = round(
        sum(r["read_ms"] for r in group) / summary["seconds"]["total"] / 10, 4
    )
    return summary


def report(folder):
    control = load(folder / "controlli.json")
    rows = [record(f, control) for f in sorted(folder.glob("*_*_[ABCDEFG].json"))]
    if (folder / "sonde_finali.json").exists():
        reference = load(folder / "validazione_sonde.json")
        delivery = load(folder / "sonde_finali.json")
        for row in rows:
            checks = reference.get(row["id"], {})
            final = delivery.get(row["id"], {})
            assert checks.keys() == final.keys()
            row["false_positives"] = sum(x == "failed" for x in checks.values())
            row["confirmed_probes"] = sum(x == "passed" for x in checks.values())
            row["fixed_probes"] = sum(
                x == "passed" and final[k] == "passed" for k, x in checks.items()
            )
    with (folder / "turni.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    summary = {}
    for arm in sorted({r["arm"] for r in rows}):
        group = [r for r in rows if r["arm"] == arm]
        item = aggregate(group)
        item["cases"] = {
            case: aggregate([r for r in group if r["case"] == case])
            for case in sorted({r["case"] for r in group})
        }
        summary[arm] = item
        print(
            arm,
            "n",
            item["n"],
            "used",
            item["used"],
            "confirmed",
            item["confirmed"],
            "solved",
            item["solved"],
            "passed",
            item["passed"],
            "hidden",
            item["hidden_passed"],
            "public",
            item["public_green"],
            "plan",
            item["plan"],
            "read%",
            item["read_pct"],
        )
        for k in ["seconds", "steps", "input", "output", "tokens", "experiment_s"]:
            print(k, item[k])
    (folder / "aggregati.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def confronto(folder):
    """Conta segnalazioni uniche, senza attribuire esiti alle astensioni."""
    references = load(folder / "validazione_sonde.json")
    paired = list(load(folder / "coppie.json").values())
    main = []
    for path in sorted(folder.glob("*_*_[FG].json")):
        run = load(path)
        probes = [c["controprova"] for c in run["trace"] if "controprova" in c]
        checks = references.get(run["id"], {})
        assert bool(checks) == any(e["stato"] == "controesempio" for e in run["controprove"])
        main.append(
            {
                "arm": run["id"][-1],
                "patch": run["id"],
                "reference": checks,
                "report": probes[0] if probes else {"stato": "inattivo"},
            }
        )
    data = {}
    for label, rows in (("turni", main), ("patch", paired)):
        data[label] = {}
        for arm in "FG":
            group = [r for r in rows if r["arm"] == arm]
            failures = [list(r["reference"].values()) for r in group]
            data[label][arm] = {
                "n": len(group),
                "valutabili": sum(
                    r["report"]["stato"] in ("superata", "controesempio") for r in group
                ),
                "sonde": sum(r["report"].get("sonde", 0) for r in group),
                "segnalazioni": sum(map(len, failures)),
                "falsi_positivi": sum(v.count("failed") for v in failures),
                "confermate": sum(v.count("passed") for v in failures),
                "casi_con_falsi_positivi": sum("failed" in v for v in failures),
                "casi_con_segnalazioni_confermate": sum("passed" in v for v in failures),
            }
            if label == "patch":
                positive = [r for r in group if r["hidden_failed"]]
                negative = [r for r in group if not r["hidden_failed"]]
                data[label][arm].update(
                    difettose=len(positive),
                    difettose_intercettate=sum(
                        "passed" in r["reference"].values() for r in positive
                    ),
                    verdi=len(negative),
                    verdi_con_falso_allarme=sum(
                        "failed" in r["reference"].values() for r in negative
                    ),
                    astensioni=sum(
                        r["report"]["stato"] == "nessuna proprietà applicabile" for r in group
                    ),
                )
    assert sorted(r["patch"] for r in paired if r["arm"] == "F") == sorted(
        r["patch"] for r in paired if r["arm"] == "G"
    )
    (folder / "confronto.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    report(folder)
    if (folder / "coppie.json").exists() and (folder / "validazione_sonde.json").exists():
        confronto(folder)
