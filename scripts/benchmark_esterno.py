"""Benchmark E/F/G esterno con backend fissato per l'intera esecuzione."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

import httpx

import benchmark_patch as bp
import bug_esterni as data


def verify():
    protocol = json.loads((data.DATA / "protocol.json").read_text())
    for name, digest in protocol["sha256"].items():
        if hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Regole cambiate: {name}")


def model(state):
    s = state.settings
    url = s["api_base"].rstrip("/").removesuffix("/v1") + "/props"
    headers = {"Authorization": "Bearer " + s["api_key"]} if s.get("api_key") else {}
    r = httpx.get(url, headers=headers, timeout=10)
    r.raise_for_status()
    return Path(r.json()["model_path"].replace("\\", "/")).name


def schedule():
    for rep in [1, 2]:
        for i, case in enumerate(data.CASES):
            order = "EFG"[i % 3 :] + "EFG"[: i % 3]
            for arm in order if rep == 1 else order[::-1]:
                yield rep, case, arm


def controls(out, image):
    results = {}
    for case, (_, module, *_) in data.CASES.items():
        for fixed in (False, True):
            checks = bp.grade(case, data.sources(case, fixed)[module], image, data)
            assert len(checks) == 6 and all(v == "passed" for v in checks.values()) == fixed
            assert checks[next(k for k in checks if k.startswith("test_bug."))] == (
                "passed" if fixed else "failed"
            )
            results[f"{case}_{fixed}"] = checks
    (out / "controlli.json").write_text(json.dumps(results, indent=2))


def start(bits):
    verify()
    state = bp.AppState()
    state.memories = []
    state.settings.update(sandbox="docker", progetti=[], profilo_agente="capace")
    filename = model(state)
    print(filename, flush=True)
    pattern = r"NVFP4|Q4(?:_|[.-])" if bits == 4 else r"FP8|Q8(?:_|[.-])|INT8"
    if not re.search(pattern, filename, re.I) or "qwen" not in filename.lower():
        raise RuntimeError(f"Modello attivo incompatibile con il gruppo {bits} bit: {filename}")
    out = data.DATA / f"q{bits}"
    out.mkdir(exist_ok=True)
    p = state.gen_params()
    meta = {
        "file": filename,
        "alias": p.model,
        "think": p.think,
        "temperature": p.temperature,
        "top_p": p.top_p,
        "max_tokens": min(p.max_tokens, 4096),
        "num_ctx": p.num_ctx,
        "top_k": p.top_k,
        "docker": subprocess.check_output(
            ["docker", "image", "inspect", "--format", "{{.Id}}", state.settings["docker_image"]],
            text=True,
        ).strip(),
        "cases": hashlib.sha256(Path(data.__file__).read_bytes()).hexdigest(),
        "repos": hashlib.sha256((data.DATA / "repos.json").read_bytes()).hexdigest(),
    }
    meta_path = out / "config.json"
    if meta_path.exists() and json.loads(meta_path.read_text()) != meta:
        raise RuntimeError("Configurazione diversa dalla prima esecuzione")
    meta_path.write_text(json.dumps(meta, indent=2))
    if not (out / "controlli.json").exists():
        controls(out, state.settings["docker_image"])
    for rep, case, arm in schedule():
        key = f"{rep}_{case}_{arm}"
        path = out / (key + ".json")
        if (
            path.exists()
            and json.loads(path.read_text(encoding="utf-8")).get("verified_model") == filename
        ):
            continue
        if path.exists():
            raise RuntimeError(f"Turno non certificato: {key}")
        verify()
        if model(state) != filename:
            raise RuntimeError("Cambio di modello prima del turno")
        bp.run(state, case, arm, out, rep, data)
        if model(state) != filename:
            raise RuntimeError(f"Cambio di modello durante {key}")
        row = json.loads(path.read_text(encoding="utf-8"))
        row["verified_model"] = filename
        path.write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
    verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bits", type=int, choices=(4, 8), required=True)
    start(parser.parse_args().bits)
