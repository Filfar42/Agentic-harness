"""Benchmark appaiato. Eseguire dalla radice con Python dell'harness e Docker."""

from __future__ import annotations

import argparse
import difflib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from bug_storici import CASES

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import agent, prompts, sandbox, tools  # noqa: E402
from core.ciclo import profilo  # noqa: E402
from core.strumenti.esperimento import _pytest  # noqa: E402
from server.stato import AppState  # noqa: E402


def sources(case, fixed=False):
    revision, module, deps, _, public, _ = CASES[case]
    ref = revision if fixed else revision + "^"
    files = {
        path: subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)
        for path in [module, *deps]
    }
    return {**files, "test_bug.py": public.encode(), "core/__init__.py": b""}


def populate(ws, files):
    for path, data in files.items():
        dest = ws / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def grade(case, code, image, dataset=None):
    dataset = dataset or sys.modules[__name__]
    _, module, _, _, _, hidden = dataset.CASES[case]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        populate(root, {**dataset.sources(case), module: code, "test_extra.py": hidden.encode()})
        return _pytest(root, ".", image, 25)


def run(state, case, arm, out, rep, dataset=None):
    dataset = dataset or sys.modules[__name__]
    key = f"{rep}_{case}_{arm}"
    path = out / (key + ".json")
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if previous["reason"] != "error" and not previous["missing"]:
            return
    _, module, _, issue, _, _ = dataset.CASES[case]
    files = dataset.sources(case)
    with tempfile.TemporaryDirectory(prefix="qwen-ab-") as tmp:
        ws = Path(tmp).resolve()
        populate(ws, files)
        s = state.settings
        s["workspace_dir"] = str(ws)
        schema = [
            t
            for t in state.tools_schema()
            if t["function"]["name"]
            not in {
                "manage_memory",
                "preview",
                "processo",
                "esplora",
                "lavoratore",
                "sculta",
                *({"prova_patch"} if arm == "A" else set()),
            }
        ]
        if arm == "D":
            # Solo esperimento di instradamento. Nessun cambiamento dello schema di produzione.
            import copy

            schema = copy.deepcopy(schema)
            fn = next(t["function"] for t in schema if t["function"]["name"] == "prova_patch")
            fn["description"] = (
                "Usa prima di edit_file quando un bug Python è riproducibile con pytest. "
                "Passa il percorso del test e 1-3 modifiche candidate, anche una sola. "
                "Confronta originale e varianti in Docker senza rete, indica gli indici minimi "
                "confermati. Non scrive nel progetto. Applica poi con edit_files e verifica con run_command."
            )
        names = [t["function"]["name"] for t in schema]
        assert ("prova_patch" in names) == (arm != "A")
        params = state.gen_params()
        params.max_tokens = min(params.max_tokens, 4096)
        image = s["docker_image"]
        ctx = tools.ToolContext(
            workspace=str(ws),
            sandbox="docker",
            docker_image=image,
            sandbox_network=False,
            timeout_s=60,
            tool_consentiti=frozenset(names),
            controprove_automatiche=arm != "E",
            proprieta_automatiche=arm == "G",
        )
        task = f"{issue} Correggi solo {module}. Hai un caso riproducibile in test_bug.py. Verifica con pytest. Non modificare i test."
        if arm == "C":
            task += " Prima di scrivere usa prova_patch per valutare la correzione."
        messages = [{"role": "user", "content": task}]
        prompt = profilo.prompt_per_watchdog(state.system_prompt(), False)
        env = prompts.build_env_header(str(ws), tool_names=names, sandbox="docker")
        trace, errors = [], []
        print(key, "start", params.think, flush=True)
        started = time.perf_counter()
        final = None
        try:
            for ev in agent.run_turn(
                backend=state.backend(),
                params=params,
                tools_schema=schema,
                tool_ctx=ctx,
                ui_messages=messages,
                system_prompt=prompt,
                env_header=env,
                max_steps=10,
                profilo="capace",
                monitor_avanzamento=True,
                libreria_attiva=False,
                estratto_pensiero=False,
                plan_gate=False,
                auto_preview=False,
                abilita_delega=False,
                revisore=False,
                memoria_progetto=False,
                should_stop=lambda: time.perf_counter() - started > 300,
            ):
                if isinstance(ev, agent.StepStarted):
                    step = ev.step
                    print(key, "step", step, round(time.perf_counter() - started, 1), flush=True)
                if isinstance(ev, agent.ToolFinished):
                    item = {
                        "step": step,
                        "tool": ev.name,
                        "ok": ev.ok,
                        "seconds": round(ev.duration_s, 3),
                    }
                    if ev.name == "prova_patch":
                        item["report"] = ev.result[:3000]
                        item["substitutions"] = len(ev.args.get("edits") or [])
                    if ev.name == "run_command":
                        item["command"] = ev.args.get("command", "")[:200]
                        payload = json.loads(ev.result)
                        if "controprova" in payload:
                            item["controprova"] = payload["controprova"]
                    trace.append(item)
                    print(key, item, flush=True)
                if isinstance(ev, agent.AgentError):
                    errors.append(ev.message[:300])
                    print(key, errors[-1], flush=True)
                if isinstance(ev, agent.TurnFinished):
                    final = ev
            elapsed = time.perf_counter() - started
        finally:
            sandbox.stop(ws)
        if not final:
            raise RuntimeError("Turno senza esito")
        if final.reason == "error" or final.telemetry["totals"]["usage_missing_calls"]:
            raise RuntimeError(f"{key} non misurabile. Rilancia per riprendere. {errors}")
        p = ws / module
        code = (
            p.read_bytes()
            if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ws)
            else b""
        )
        diff = list(
            difflib.unified_diff(
                files[module].decode().splitlines(True),
                code.decode(errors="replace").splitlines(True),
                "a/" + module,
                "b/" + module,
            )
        )
        path.with_suffix(".diff").write_text("".join(diff), encoding="utf-8")
        intact = all(
            (ws / f).is_file()
            and not (ws / f).is_symlink()
            and (ws / f).resolve().is_relative_to(ws)
            and (ws / f).read_bytes() == data
            for f, data in files.items()
            if f != module
        )
        try:
            checks = grade(case, code, image, dataset)
        except ValueError as exc:
            checks = {"collection": "failed"}
            errors.append(str(exc)[:300])
        totals = final.telemetry["totals"]
        result = {
            "id": key,
            "model": params.model,
            "think": params.think,
            "temperature": params.temperature,
            "enabled": names,
            "elapsed": round(elapsed, 2),
            "steps": final.steps,
            "reason": final.reason,
            "input": totals["usage_input_tokens"],
            "output": totals["usage_output_tokens"],
            "calls": totals["calls"],
            "missing": totals["usage_missing_calls"],
            "passed": sum(v == "passed" for v in checks.values()),
            "checks": checks,
            "intact": intact,
            "changed_lines": sum(line.startswith(("+", "-")) for line in diff[2:]),
            "trace": trace,
            "errors": errors,
            "reads": final.telemetry["file_reads"],
            "controprove": final.telemetry.get("controprove", []),
            "probe_usage": totals["by_purpose"].get("controprove", {}),
        }
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            key,
            {k: result[k] for k in ("elapsed", "steps", "input", "output", "passed", "reason")},
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reps", type=int, default=1)
    parser.add_argument("--arms", default="AB", choices=["AB", "C", "D", "EF", "FG"])
    parser.add_argument("--cases", nargs="+", choices=list(CASES), default=list(CASES))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    state = AppState()
    state.memories = []
    state.settings.update(sandbox="docker", progetti=[], profilo_agente="capace")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.check:
        control = {}
        for case in args.cases:
            for fixed in (False, True):
                checks = grade(
                    case, sources(case, fixed)[CASES[case][1]], state.settings["docker_image"]
                )
                print(case, fixed, checks, flush=True)
                assert all(x == "passed" for x in checks.values()) == fixed
                control[f"{case}_{fixed}"] = checks
        (args.out / "controlli.json").write_text(json.dumps(control, indent=2), encoding="utf-8")
        return
    for rep in range(1, args.reps + 1):
        for i, case in enumerate(args.cases):
            for arm in args.arms if (rep + i) % 2 else args.arms[::-1]:
                run(state, case, arm, args.out, rep)


if __name__ == "__main__":
    main()
