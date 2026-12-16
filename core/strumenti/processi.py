"""Processi in background con un nome: avvia, leggi il log, ferma, elenca.

Nei log di Qwen4 (06-15/12/2026) ``run_command`` in background non compare
mai: un server di prova o un watcher si lanciava in primo piano, scadeva il
tempo, e il modello leggeva "FALLITO" su un processo che funzionava. Il tool
``preview`` gestisce un'app sola e la mostra all'utente; questo gestisce
fino a ``MAX_PROCESSI`` processi del modello (un server e il suo worker, un
``pytest --watch``), ognuno col suo nome e il suo log.

Nella sandbox Docker si riusano ``sandbox.start_background`` e compagni con
uno slot per nome (il log resta in /tmp del container, fuori dal progetto).
Sull'host si usa ``subprocess.Popen`` in un gruppo di processi suo, con il log
nella cartella temporanea di sistema.
"""

from __future__ import annotations

import hashlib
import os
import re
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import sandbox as sandbox_mod

MAX_PROCESSI = 4
RIGHE_LOG = 40
NOME_VALIDO = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")


@dataclass
class Processo:
    nome: str
    comando: str
    avviato: float
    pid: str = ""
    popen: subprocess.Popen[bytes] | None = None
    log: Path | None = None


@dataclass
class _Registro:
    processi: dict[str, Processo] = field(default_factory=dict)


# Per workspace: i processi sopravvivono al turno, il ToolContext no.
_REGISTRI: dict[str, _Registro] = {}


def _registro(workspace: str) -> _Registro:
    return _REGISTRI.setdefault(str(Path(workspace).resolve()), _Registro())


def _slot(nome: str) -> str:
    return f"proc-{nome}"


def _log_host(workspace: str, nome: str) -> Path:
    h = hashlib.sha1(str(Path(workspace).resolve()).encode()).hexdigest()[:12]
    cartella = Path(tempfile.gettempdir()) / "harness-processi" / h
    cartella.mkdir(parents=True, exist_ok=True)
    return cartella / f"{nome}.log"


def _coda(testo: str, righe: int) -> str:
    return "\n".join(testo.splitlines()[-righe:])


def _docker_kw(ctx: Any) -> dict[str, Any]:
    return {"image": ctx.docker_image, "network": ctx.sandbox_network,
            "ports": ctx.preview_ports}


def vivo(ctx: Any, p: Processo) -> bool:
    if p.popen is not None:
        return p.popen.poll() is None
    try:
        return sandbox_mod.background_alive(ctx.workspace, slot=_slot(p.nome), **_docker_kw(ctx))
    except sandbox_mod.SandboxError:
        return False


def log(ctx: Any, p: Processo, righe: int = RIGHE_LOG) -> str:
    if p.log is not None:
        try:
            with p.log.open("rb") as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 64_000))
                return _coda(f.read().decode("utf-8", "replace"), righe)
        except OSError:
            return ""
    return _coda(sandbox_mod.background_log(ctx.workspace, slot=_slot(p.nome), lines=righe,
                                            **_docker_kw(ctx)), righe)


def avvia(ctx: Any, nome: str, comando: str, env: dict[str, str] | None = None) -> Processo:
    reg = _registro(ctx.workspace)
    if nome in reg.processi:
        ferma(ctx, nome)
    if ctx.sandbox == "docker":
        pid = sandbox_mod.start_background(comando, ctx.workspace, slot=_slot(nome),
                                           **_docker_kw(ctx))
        p = Processo(nome=nome, comando=comando, avviato=time.time(), pid=pid)
    else:
        percorso = _log_host(ctx.workspace, nome)
        out = percorso.open("wb")
        kw: dict[str, Any] = {}
        if os.name == "nt":
            kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        else:
            kw["start_new_session"] = True
        try:
            popen = subprocess.Popen(
                comando, shell=True, cwd=str(ctx.workspace), stdout=out,
                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, **kw,
            )
        finally:
            out.close()
        p = Processo(nome=nome, comando=comando, avviato=time.time(), pid=str(popen.pid),
                     popen=popen, log=percorso)
    reg.processi[nome] = p
    return p


def _ferma_host(popen: subprocess.Popen[bytes]) -> None:
    if popen.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(popen.pid)],
                       capture_output=True, check=False)
    else:
        try:
            os.killpg(popen.pid, signal.SIGTERM)
        except OSError:
            popen.terminate()
    try:
        popen.wait(timeout=3)
    except subprocess.TimeoutExpired:
        if os.name != "nt":
            try:
                os.killpg(popen.pid, signal.SIGKILL)
            except OSError:
                popen.kill()
        else:
            popen.kill()
        popen.wait(timeout=3)


def ferma(ctx: Any, nome: str) -> Processo | None:
    p = _registro(ctx.workspace).processi.pop(nome, None)
    if p is None:
        return None
    if p.popen is not None:
        _ferma_host(p.popen)
    else:
        try:
            sandbox_mod.stop_background(ctx.workspace, slot=_slot(nome), **_docker_kw(ctx))
        except sandbox_mod.SandboxError:
            pass
    return p


def elenco(ctx: Any) -> list[Processo]:
    return list(_registro(ctx.workspace).processi.values())


def ferma_tutti(workspace: str) -> int:
    """Per la suite e per lo spegnimento: ferma i processi host del workspace."""
    reg = _REGISTRI.pop(str(Path(workspace).resolve()), None)
    if reg is None:
        return 0
    for p in reg.processi.values():
        if p.popen is not None:
            _ferma_host(p.popen)
    return len(reg.processi)
