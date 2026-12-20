"""Visibilità delle righe nei risultati di lettura inviati per un singolo passo."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_RIGHE_RECUPERO = 80
MAX_CARATTERI_RECUPERO = 4000
MAX_FILE_RECUPERO = 2


def percorso(chiave: str) -> str:
    return os.path.normcase(os.path.normpath(chiave))


def impronte(testo: str, prima: int) -> set[tuple[int, int]]:
    return {(n, hash(riga)) for n, riga in enumerate(testo.splitlines(), prima)}


def stampa_semplice(esito: dict) -> dict | None:
    """Un solo percorso letterale. Pipeline e stampe composite restano ambigue."""
    m = re.fullmatch(
        r"""(?:cat|sed -n ['"]?(\d+)(?:,(\d+))?p['"]?)\s+([\w./][\w./-]*)""",
        str(esito.get("command", "")).strip(),
    )
    if not m or esito.get("returncode") != 0 or esito.get("stdout_deposito"):
        return None
    testo = esito.get("stdout")
    if (
        not isinstance(testo, str)
        or not testo
        or esito.get("_context_truncated")
        or esito.get("truncated")
    ):
        return None
    return {
        "filepath": m[3],
        "range": f"{m[1]}-{m[2] or m[1]}" if m[1] else "intero file",
        "content": testo,
    }


def _selezioni(esito):
    file = esito.get("files", [esito])
    if isinstance(file, list):
        yield from (f for f in file if isinstance(f, dict) and f.get("filepath"))


@dataclass
class VistaLetture:
    """Nessun corpo di file conservato fra i passi. Le note non sono codice."""

    righe: dict[str, set[tuple[int, int]]] = field(default_factory=dict)
    interi: dict[str, str] = field(default_factory=dict)

    @classmethod
    def dal_prompt(cls, messaggi: Iterable[dict[str, Any]]) -> VistaLetture:
        vista = cls()
        for m in messaggi:
            if m.get("role") != "tool" or m.get("name") not in (
                "read_file",
                "read_files",
                "run_command",
            ):
                continue
            try:
                esito = json.loads(m["content"])
            except (ValueError, KeyError, TypeError, RecursionError):
                continue
            if not isinstance(esito, dict):
                continue
            if m["name"] == "run_command":
                esito = stampa_semplice(esito) or {}
            for f in _selezioni(esito):
                testo = f.get("content")
                if not isinstance(testo, str) or f.get("error") or f.get("truncated"):
                    continue
                # Il taglio della busta può riguardare un'altra voce del batch.
                if "...troncato..." in testo or (
                    esito.get("_context_truncated") and "[..." in testo
                ):
                    continue
                nome = percorso(str(f["filepath"]))
                intervallo = str(f.get("range", "intero file"))
                if intervallo == "intero file":
                    prima = 1
                    if m["name"] != "run_command":
                        vista.interi[nome] = hashlib.sha256(
                            testo.encode("utf-8", "replace")
                        ).hexdigest()[:16]
                else:
                    try:
                        prima = int(intervallo.split("-", 1)[0])
                    except ValueError:
                        continue
                vista.righe.setdefault(nome, set()).update(impronte(testo, prima))
        return vista

    def limita_cache(self, base: Path, cache: dict[str, tuple[str, int]]) -> None:
        """'Invariato' è lecito solo se la copia intera corrisponde al digest."""
        validi = {percorso(str(base / nome)): digest for nome, digest in self.interi.items()}
        for chiave in list(cache):
            if validi.get(percorso(chiave)) != cache[chiave][0]:
                del cache[chiave]


@dataclass
class Riletture:
    """Classificazione di un passo senza nuovi dati, anche con più chiamate."""

    presenti: int = 0
    assenti: int = 0
    file_assente: str = ""
    file_presente: str = ""
    # Tutti i file riletti fuori vista nel passo, non solo l'ultimo.
    file_assenti: set[str] = field(default_factory=set)
    righe: int = 0
    caratteri: int = 0
    incompleto: bool = False

    def osserva(self, vista: VistaLetture, esito: dict, prima: int) -> None:
        nome = str(esito["filepath"])
        testo = esito.get("content")
        if esito.get("status") == "invariato":
            if percorso(nome) in vista.interi:
                self.presenti += 1
                self.file_presente = nome
            else:
                self.incompleto = True
            return
        if not isinstance(testo, str) or not testo.strip() or esito.get("truncated"):
            self.incompleto = True
            return
        chiavi = impronte(testo, prima)
        self.righe += len(chiavi)
        self.caratteri += len(testo)
        if chiavi <= vista.righe.get(percorso(nome), set()):
            self.presenti += 1
            self.file_presente = nome
        else:
            self.assenti += 1
            self.file_assente = nome
            self.file_assenti.add(percorso(nome))

    @property
    def mirata(self) -> bool:
        return (
            not self.incompleto
            and not self.presenti
            and 0 < self.assenti <= MAX_FILE_RECUPERO
            and self.righe <= MAX_RIGHE_RECUPERO
            and self.caratteri <= MAX_CARATTERI_RECUPERO
        )
