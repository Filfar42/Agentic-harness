"""Argomenti dei tool riportati alla forma dello schema, senza indovinare."""

from __future__ import annotations

from typing import Any


def normalizza_argomenti(name: str, args: Any) -> Any:
    """Le forme abbreviate che un modello scrive quando il file e' uno solo.

    ``read_files {"filepath": "a.py"}`` e ``{"files": ["a.py"]}`` hanno un solo
    significato possibile: rifiutarle costerebbe un passo per una parentesi.
    """
    gruppo = {"read_files": "files", "edit_files": "edits"}.get(name)
    if gruppo is None or not isinstance(args, dict):
        return args
    if gruppo not in args and "filepath" in args:
        return {gruppo: [args]}
    voci = args.get(gruppo)
    if isinstance(voci, dict) or (gruppo == "files" and isinstance(voci, str)):
        voci = [voci]
    if not isinstance(voci, list):
        return args
    if gruppo == "files":
        voci = [{"filepath": v} if isinstance(v, str) else v for v in voci]
    return {**args, gruppo: voci}
