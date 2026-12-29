"""L'harness leggero: le varianti in prova e i bracci che le confrontano.

Nessuna di queste e' un'impostazione: si accendono solo da qui. Quella che passa
la conferma diventa comportamento fisso dell'harness, quella che non passa si
toglie (docs/esperimenti/HARNESS_LEGGERO.md).

Gli strumenti su misura
-----------------------
Le descrizioni dei tool sono il blocco fisso piu' grande del prompt: 5.400
token stimati per 19 tool, contro i 1.700 delle istruzioni. In 53 corse di prova
e 11 sessioni vere di glimmer-1.5 ``esplora``, ``lavoratore`` e ``simboli`` non
sono mai stati chiamati, ``sculta`` in una sessione sola. Due regole:

* ``MAI_USATI``: fuori sempre;
* ``A_RICHIESTA``: dentro solo se la conversazione ne parla, o l'ha gia' usato.

Si guarda **tutta** la conversazione e non l'ultima richiesta: cosi' un tool
che entra resta, e l'elenco cambia al massimo una volta. Gli schemi stanno in
testa al prompt, e ogni cambio costa il ricalcolo di tutto quello che segue.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

MAI_USATI = frozenset({"esplora", "lavoratore", "simboli"})
# Le parole sono larghe di proposito: un tool di troppo costa qualche centinaio
# di token, uno che manca toglie all'utente una cosa che ha chiesto.
A_RICHIESTA: dict[str, re.Pattern[str]] = {
    "sculta": re.compile(
        r"\bsculta\b|\.sculta\b|\b3d\b|\b3mf\b|\bstl\b|\bcad\b|\.(?:glb|obj|step|stp|blend)\b|\bmesh\b"
        r"|\bstampant|\btridimension|\bmodellazion|\bsolid[oi]\b", re.I),
    "manage_memory": re.compile(
        r"\bricord|\bmemori[ae]\b|\bmemorizz|\bdimentic|\bd'ora in (?:poi|avanti)\b"
        r"|\bremember|\bforget|\bmemory\b", re.I),
}


def _testo(contenuto: Any) -> str:
    if isinstance(contenuto, list):
        return "\n".join(str(p.get("text") or "") for p in contenuto if isinstance(p, dict))
    return str(contenuto or "")


def nascosti(messaggi: Iterable[dict[str, Any]], ambiente: str = "") -> set[str]:
    """I nomi da togliere. ``ambiente`` e' l'albero del workspace: un file
    ``.sculta`` nella cartella vale come averne parlato."""
    richieste, usati = [ambiente], set()
    for m in messaggi:
        if m.get("role") == "user" and not m.get("hidden"):
            richieste.append(_testo(m.get("content")))
        for c in m.get("tool_calls") or []:
            usati.add(str((c.get("function") or {}).get("name") or ""))
    testo = "\n".join(richieste)
    return set(MAI_USATI) | {
        nome for nome, parole in A_RICHIESTA.items()
        if nome not in usati and not parole.search(testo)
    }


def su_misura(schemi: list[dict[str, Any]], messaggi: Iterable[dict[str, Any]],
              ambiente: str = "") -> list[dict[str, Any]]:
    fuori = nascosti(messaggi, ambiente)
    return [t for t in schemi if t["function"]["name"] not in fuori]


# Il contrario di quello che serve a un modello che non vede i suoi errori.
FRASE_RICONTROLLO = (
    "smetti e agisci: non ricontrollare una\n"
    "decisione gia' presa, lo fara' il risultato del tool."
)


def con_ricontrollo(prompt: str) -> str:
    """Il prompt senza il divieto di ricontrollare una decisione gia' presa."""
    assert FRASE_RICONTROLLO in prompt, "la frase non c'e' piu': la variante non cambierebbe niente"
    return prompt.replace(FRASE_RICONTROLLO, "smetti e agisci.")


# Fuori dalle prove restano solo i tool che hanno bisogno di una persona o della
# rete. ``manage_memory``, ``processo`` e ``sculta`` qui ci sono: nelle sessioni vere
# Glimmer li ha davanti, e il loro peso e' parte di quello che si misura.
SENZA_CONFERMA = ("preview", "ask_user_question", "wiki_search")

# Due fattori incrociati: i cinque cambiamenti insieme, e l'invito a chiudere da
# solo. Ogni compito gira nei quattro modi, quindi ogni fattore si misura su tutte
# le coppie. ``ciclo`` va a ``run_turn``, ``ctx`` a ``ToolContext``, il resto lo
# applica ``esperimento_difficile.turno``. Le controprove sono accese in "oggi"
# perche' lo sono nelle impostazioni di chi usa l'harness.
_OGGI: dict[str, Any] = {"regole": False, "senza": SENZA_CONFERMA}
_LEGGERO: dict[str, Any] = {
    "regole": False, "senza": SENZA_CONFERMA, "su_misura": True, "ricontrollo": True,
    "ciclo": {"rendi_pensiero": True, "abilita_delega": False},
    "ctx": {"controprove_automatiche": False, "sintassi_salva_riscritture": True},
}


def _senza_invito(braccio: dict[str, Any]) -> dict[str, Any]:
    return {**braccio, "ctx": {**braccio.get("ctx", {}), "senza_invito_a_chiudere": True}}


BRACCI: dict[str, dict[str, Any]] = {
    "oggi": _OGGI, "oggi_senza_invito": _senza_invito(_OGGI),
    "leggero": _LEGGERO, "leggero_senza_invito": _senza_invito(_LEGGERO),
}
# (prima, dopo): le coppie che misurano ogni fattore.
FATTORI = {
    "harness leggero": (("oggi", "leggero"), ("oggi_senza_invito", "leggero_senza_invito")),
    "senza l'invito a chiudere": (("oggi", "oggi_senza_invito"), ("leggero", "leggero_senza_invito")),
}
# Per la conferma, turni interi: dieci compiti dove a dicembre qualcosa falliva e due
# sempre riusciti, che possono solo dire se una variante rovina quello che funzionava.
# Fuori i quattro oltre i 42 minuti di media. Scelti prima di qualunque risultato.
COMPITI_INTERI = ["foglio", "lavori", "difetti", "magazzino", "permessi", "cassa", "reti", "regex",
                  "formati", "binari", "agenda", "versioni"]


def ruota(bracci: list[str], n: int) -> list[str]:
    """Al compito n si parte dal braccio n: nessuno gira sempre per primo."""
    return bracci[n % len(bracci):] + bracci[:n % len(bracci)]
