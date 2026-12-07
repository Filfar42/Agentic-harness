"""Le fondamenta comuni a tutti i tool: l'errore recuperabile, la guardia
sui percorsi, la forma delle risposte.

``resolve_path`` resta **l'unica** guardia sui percorsi: la usano i tool, la
rotta ``/api/preview/file`` e il diario degli effetti. Stare qui invece che in
``core/tools.py`` permette ai moduli in ``core/strumenti/`` di usarla senza
un import circolare.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any


class WorkspaceError(Exception):
    """Errore recuperabile: viene rimandato al modello come testo.

    Accetta lo stesso ``hint`` di ``_err``, perche' i tool alzano e ritornano
    errori senza una regola fissa e il suggerimento e' la parte utile: dice al
    modello cosa fare invece di riprovare uguale. Prima era una ``Exception``
    nuda, e ``raise WorkspaceError(msg, hint=...)`` -- scritto in due punti di
    ``web_search`` -- moriva con ``TypeError: takes no keyword arguments``:
    il dispatcher lo prendeva per un errore di argomenti e al modello
    arrivava "Argomenti non validi per 'web_search'", che e' falso e non
    aiuta nessuno.
    """

    def __init__(self, message: str, *, hint: str = "") -> None:
        super().__init__(message)
        self.hint = hint


def resolve_path(workspace: str | Path, target: str) -> Path:
    """Risolve ``target`` dentro ``workspace``, rifiutando ogni evasione.

    Corregge il bug della versione precedente, che usava
    ``str(target).startswith(str(base))``: con base ``/work`` un path
    ``/workspace-altrui`` superava il controllo. Qui si usa
    ``Path.is_relative_to``, che confronta i componenti del path.
    """
    if not isinstance(target, str) or "\0" in target:
        raise WorkspaceError("Percorso non valido: usa una stringa senza caratteri NUL.")
    base = Path(workspace).resolve()
    raw = (target or ".").strip().replace("\\", "/")
    # NTFS alternate data streams bypass ordinary file semantics, and reserved
    # device names can refer to devices even under an otherwise confined path.
    if os.name == "nt":
        relative_part = raw[2:] if re.match(r"^[A-Za-z]:", raw) else raw
        if ":" in relative_part or any(
            re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part, re.I)
            for part in relative_part.split("/")
        ):
            raise WorkspaceError("Percorso non valido: stream NTFS e dispositivi Windows vietati.")

    candidate = Path(raw)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        resolved = (base / candidate).resolve()

    # Un solo controllo: ``resolved != base`` era morto, perche'
    # ``base.is_relative_to(base)`` e' gia' vero e la seconda clausola copre da
    # sola anche il caso della radice. Due condizioni per una domanda sola su un
    # controllo di sicurezza sono peggio di una: chi legge si chiede quale delle
    # due sta facendo il lavoro.
    if not resolved.is_relative_to(base):
        raise WorkspaceError(
            f"Accesso negato: '{target}' e' fuori dal workspace ({base}). "
            "Usa esclusivamente percorsi relativi alla radice del workspace."
        )
    return resolved


def _ok(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _err(message: str, *, hint: str = "", **extra: Any) -> str:
    payload: dict[str, Any] = {"error": message}
    if hint:
        payload["hint"] = hint
    # Campi diagnostici (``righe``, ``piu_vicino``...): solo se hanno un valore.
    payload.update({k: v for k, v in extra.items() if v not in (None, "", [], {})})
    return json.dumps(payload, ensure_ascii=False)
