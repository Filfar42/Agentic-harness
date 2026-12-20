"""Confronto fra patch su copie Docker. Nessuna prova valida il workspace reale."""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING

from .. import sandbox
from .base import _err, _ok, resolve_path

if TYPE_CHECKING:
    from ..tools import ToolContext


# L'exit code da solo non distingue i test superati da quelli saltati.
_PYTEST = """
import json, sys, pytest
class Results:
    def __init__(self):
        self.outcomes = {}
        self.assertions = {}
    def pytest_runtest_makereport(self, item, call):
        if call.when == 'call' and call.excinfo and call.excinfo.errisinstance(AssertionError):
            self.assertions[item.nodeid] = str(call.excinfo.value)[:240]
    def pytest_runtest_logreport(self, report):
        if report.when == 'call' or not report.passed:
            self.outcomes[report.nodeid] = report.outcome
results = Results()
code = pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--', sys.argv[1]], plugins=[results])
print('\\nHARNESS_RESULTS=' + json.dumps(results.outcomes), flush=True)
print('HARNESS_ASSERTIONS=' + json.dumps(results.assertions), flush=True)
sys.exit(int(code))
"""


def _pytest(root: Path, test: str, image: str, seconds: int, *,
            assertions: dict[str, str] | None = None) -> dict[str, str]:
    # L'unico mount è una copia in sola lettura. Test passato come argomento.
    proc = sandbox._run_docker([
        "run", "--rm", "--pull=never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", sandbox.MEM_LIMIT, "--pids-limit", sandbox.PIDS_LIMIT,
        "--tmpfs", "/work:rw,size=256m", "--tmpfs", "/tmp:rw,size=128m",
        "--volume", f"{root}:/input:ro", "--workdir", "/work",
        "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/work",
        "--entrypoint", "timeout", image, "--kill-after=2", str(seconds),
        "/bin/sh", "-c", 'cp -R /input/. /work/ && exec python -c "$1" "$2"',
        "prova_patch", _PYTEST, test,
    ], timeout=seconds + 15)
    marker = "\nHARNESS_RESULTS="
    if proc.returncode not in (0, 1) or marker not in proc.stdout:
        raise ValueError(f"Pytest non confrontabile ({proc.returncode}). "
                         + (proc.stderr or proc.stdout)[-500:])
    data = json.loads(proc.stdout.rsplit(marker, 1)[1].partition("\n")[0])
    if (not isinstance(data, dict) or not data or len(data) > 2000
            or any(v not in ("passed", "failed", "skipped") for v in data.values())
            or bool(proc.returncode) != ("failed" in data.values())):
        raise ValueError("Esiti pytest assenti o incoerenti. Restringi il test.")
    if assertions is not None:
        details = json.loads(proc.stdout.rsplit("\nHARNESS_ASSERTIONS=", 1)[-1].split("\n")[0])
        if not isinstance(details, dict):
            raise ValueError("Dettagli pytest non validi.")
        assertions.update(details)
    return data


def _snapshot(base: Path, dest: Path) -> str:
    from ..tools import _da_saltare

    size = count = 0
    digest = hashlib.sha256()

    def fail(exc: OSError) -> None:
        raise exc

    for folder, dirs, files in os.walk(base, onerror=fail):
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if not _da_saltare(d)
                         and not (here / d).is_symlink() and not (here / d).is_junction())
        for name in sorted(files):
            path = here / name
            if _da_saltare(name) or path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(base)
            if resolve_path(base, rel.as_posix()) != path:
                raise ValueError(f"Percorso cambiato durante la copia: {rel}")
            count += 1
            with path.open("rb") as stream:
                content = stream.read(64 * 1024**2 - size + 1)
            size += len(content)
            if count > 5000 or size > 64 * 1024**2:
                raise ValueError("Workspace oltre il limite di 5000 file o 64 MiB.")
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(content)
            digest.update(rel.as_posix().encode() + b"\0" + hashlib.sha256(content).digest())
    return digest.hexdigest()


def prova_patch(ctx: ToolContext, test: str, edits: list[dict[str, str]]) -> str:
    from ..tools import ToolContext, looks_like_test_file, tool_edit_files

    if (ctx.sandbox != "docker" or ctx.readonly_request or ctx.perimetro is not None
            or ctx.filtro_comandi is not None or not ctx.puo_usare("run_command")
            or not ctx.puo_usare("edit_files")):
        return _err("prova_patch richiede Docker e un turno con permessi di modifica e verifica.")
    if not 1 <= len(edits) <= 3:
        return _err("Fornisci da una a tre sostituzioni.")
    base = ctx.base
    target = resolve_path(base, test)
    if not target.is_file() or target.suffix != ".py":
        return _err("Scegli un file pytest esistente.")
    test = target.relative_to(base).as_posix()
    changes = []
    for edit in edits:
        path = resolve_path(base, edit["filepath"])
        rel = path.relative_to(base).as_posix()
        if (path == target or looks_like_test_file(rel) or path.name == "conftest.py"
                or path.suffix != ".py" or not path.is_file()):
            return _err(f"Scegli un sorgente Python esterno ai test: {rel}")
        changes.append({**edit, "filepath": rel})

    rows = []
    deadline = time.monotonic() + min(120, ctx.timeout_s)
    try:
        with tempfile.TemporaryDirectory(prefix="prova-patch-") as tmp:
            root = Path(tmp).resolve()
            if root.is_relative_to(base):
                return _err("La cartella temporanea deve essere esterna al workspace.")
            fingerprint = _snapshot(base, root)
            if not (root / test).is_file():
                return _err("Il file di test è escluso dalla copia.")
            originals = {root / name: (root / name).read_bytes()
                         for name in {test, *(e["filepath"] for e in changes)}}

            def trial(indices: tuple[int, ...]) -> dict[str, str]:
                if ((ctx.ferma_attesa and ctx.ferma_attesa())
                        or (ctx.correzioni_in_attesa and ctx.correzioni_in_attesa())):
                    raise ValueError("Esperimento interrotto prima della prova successiva.")
                remaining = int(deadline - time.monotonic())
                if remaining < 1:
                    raise ValueError("Tempo esaurito prima della conferma.")
                for path, content in originals.items():
                    if path != root / test:
                        path.write_bytes(content)
                if indices:
                    local = ToolContext(workspace=str(root))
                    result = json.loads(tool_edit_files(local, [changes[i - 1] for i in indices]))
                    if "error" in result:
                        raise ValueError(f"Variante {indices}: {result['error']}")
                return _pytest(root, test, ctx.docker_image, min(20, remaining))

            baseline = trial(())
            failed = {k for k, v in baseline.items() if v == "failed"}
            if not failed:
                return _err("Il test originale non fallisce nella copia. Nessuna patch valutata.")
            candidates = []
            for n in range(1, len(changes) + 1):
                for ids in itertools.combinations(range(1, len(changes) + 1), n):
                    outcome = trial(ids)
                    if outcome.keys() != baseline.keys():
                        raise ValueError("È cambiato l'insieme dei test raccolti.")
                    fixed = sorted(k for k in failed if outcome[k] == "passed")
                    worse = sorted(k for k, v in baseline.items()
                                   if outcome[k] != v and outcome[k] != "passed")
                    rows.append({"indici": ids, "riparati": len(fixed), "regressioni": len(worse),
                                 "esempi": [k[:120] for k in (worse or fixed)[:2]]})
                    if len(fixed) == len(failed) and not worse:
                        candidates.append((ids, outcome))
                if candidates:
                    break
            confirmed = None
            if candidates:
                winner, expected = candidates[0]
                if trial(()) != baseline or trial(winner) != expected:
                    raise ValueError("Controllo instabile. Nessuna soluzione confermata.")
                confirmed = winner
            if any(resolve_path(base, p.relative_to(root).as_posix()).read_bytes() != content
                   for p, content in originals.items()):
                raise ValueError("Sorgenti o test modificati nel frattempo. Ripeti il confronto.")
            return _ok({
                "test": test, "snapshot": fingerprint, "test_raccolti": len(baseline),
                "falliti_originale": len(failed), "prove": rows,
                "esempi_falliti": [k[:120] for k in sorted(failed)[:3]],
                "minima_confermata": confirmed, "applicata": False,
                "next_step": ("Indici da 1. Applica solo le modifiche indicate con edit_files "
                              "e verifica nel workspace con run_command." if confirmed else
                              "Nessuna combinazione risolve tutti i fallimenti senza regressioni."),
            })
    except (OSError, ValueError, sandbox.SandboxError) as exc:
        return _err(str(exc), prove=rows, applicata=False)
