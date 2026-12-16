"""Tracce per leggere i log dopo: i sotto-turni e cosa li ha fatti scattare.

Il 15/12/2026, nella prima prova del profilo capace, il revisore ha cambiato un
file del progetto e non c'era modo di sapere con quale comando: i messaggi di
un sotto-turno (esploratore, revisore, lavoratore, cercatore della wiki)
vivevano solo in memoria e sparivano con lui. Nel log del padre restava il
referto.

Qui ogni sotto-turno lascia una riga in ``<chat>.sottoturni.jsonl`` accanto
alla sessione: tipo, compito, durata, passi, esito e tutti i suoi messaggi. Lo
script ``scripts/analisi_benchmark.py`` li legge insieme alla sessione e alla
telemetria.

Una traccia non deve mai rompere il lavoro: ogni errore di scrittura si logga
e si ignora. Senza ``chat_id`` (i test, i sotto-turni dei sotto-turni) non si
scrive niente.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

VERSIONE = 1
MAX_MESSAGGIO_CHARS = 60_000


def percorso_sottoturni(chat_id: str) -> Path:
    from .session import messages_path

    p = messages_path(chat_id)
    return p.with_name(p.name[: -len(".jsonl")] + ".sottoturni.jsonl")


def _taglia(msg: dict[str, Any]) -> dict[str, Any]:
    out = dict(msg)
    contenuto = out.get("content")
    if isinstance(contenuto, str) and len(contenuto) > MAX_MESSAGGIO_CHARS:
        out["content"] = contenuto[:MAX_MESSAGGIO_CHARS] + f"\n[tagliato: {len(contenuto)} caratteri]"
    return out


def registra_sottoturno(tool_ctx: Any, tipo: str, compito: str, messaggi: list[dict[str, Any]],
                        esito: dict[str, Any], inizio: float, passi: int) -> None:
    chat_id = str(getattr(tool_ctx, "chat_id", "") or "")
    if not chat_id:
        return
    riga = {
        "v": VERSIONE,
        "tipo": tipo,
        "ts_inizio": inizio,
        "durata_s": round(time.time() - inizio, 2),
        "passo_padre": int(getattr(tool_ctx, "step", 0) or 0),
        "passi": passi,
        "compito": compito,
        "esito": esito,
        "messaggi": [_taglia(m) for m in messaggi],
    }
    try:
        percorso = percorso_sottoturni(chat_id)
        percorso.parent.mkdir(parents=True, exist_ok=True)
        with percorso.open("a", encoding="utf-8") as f:
            f.write(json.dumps(riga, ensure_ascii=False, default=str) + "\n")
    except (OSError, ValueError, TypeError) as exc:
        logger.warning("traccia del sotto-turno non scritta: %s", exc)
