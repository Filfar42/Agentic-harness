"""La mossa di un passo e i tratti dello stato: una definizione sola per dati, banco e modalita' ombra.

Se l'estrazione e il codice dal vivo descrivessero lo stato in due modi, un
modello addestrato sulle tracce dal vivo leggerebbe un'altra lingua.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from core.ciclo.avanzamento import comando_muto
from core.esito_shell import misura

LETTURE = frozenset({"read_file", "read_files", "search_files", "list_files", "simboli"})
SCRITTURE = frozenset({"write_file", "edit_file", "edit_files"})
MOSSE = ("leggi", "cerca", "scrivi", "verifica", "esegui", "piano", "altro", "chiudi")

_SCRIVE = re.compile(r"<<|(?<![0-9&])>{1,2}\s*[\w./]|\bsed\s+-i|\btee\b|\b(?:cp|mv|rm|mkdir|touch)\s"
                     r"|\.write\(|write_text\(")


def categoria(nome: str, args: dict[str, Any]) -> str:
    """La mossa, non il tool: ``run_command`` da solo nasconde quattro mestieri diversi."""
    if nome in LETTURE:
        return "cerca" if nome in ("search_files", "list_files", "simboli") else "leggi"
    if nome in SCRITTURE:
        return "scrivi"
    if nome == "run_command":
        c = str(args.get("command") or "")
        if comando_muto(c):
            return "leggi"
        if misura(c):
            return "verifica"
        return "scrivi" if _SCRIVE.search(c) else "esegui"
    if nome == "script":
        return "scrivi" if _SCRIVE.search(str(args.get("code") or "")) else "esegui"
    return {"manage_plan": "piano", "ask_user_question": "domanda"}.get(nome, "altro")


def mossa(categorie: Sequence[str]) -> str:
    """La mossa del passo e' quella della prima chiamata; senza chiamate il modello chiude."""
    if not categorie:
        return "chiudi"
    return "altro" if categorie[0] == "domanda" else categorie[0]


def tratti_storia(mosse: Sequence[str], esiti: Sequence[bool]) -> list[str]:
    """Le mosse gia' fatte e com'e' andata l'ultima. Niente testo: si puo' registrare."""
    i = len(mosse)
    t = ["b", "m1=" + (mosse[-1] if mosse else "inizio"),
         "m12=" + "|".join(mosse[-2:]), "m123=" + "|".join(mosse[-3:]),
         "pos=" + ("0" if i == 0 else "1-3" if i < 4 else "4-15" if i < 16 else "16+")]
    if mosse:
        t += [f"ok={esiti[-1]}", f"m1ok={mosse[-1]}|{esiti[-1]}"]
    return t


def regola_mossa(tratti: Sequence[str]) -> dict[str, float]:
    x = set(tratti)
    if "pos=0" in x:
        return {"leggi": .8, "cerca": .1, "scrivi": .1}
    if "m1=scrivi" in x:
        return {"verifica": .5, "scrivi": .4, "leggi": .1}
    if "m1ok=verifica|False" in x:
        return {"scrivi": .5, "leggi": .3, "verifica": .2}
    if "m1ok=verifica|True" in x:
        return {"piano": .4, "verifica": .3, "scrivi": .3}
    if "m1=piano" in x:
        return {"scrivi": .5, "leggi": .3, "verifica": .2}
    return {"leggi": .5, "scrivi": .4, "verifica": .1}
