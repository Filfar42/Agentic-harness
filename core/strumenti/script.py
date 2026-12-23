"""Il tool ``script``: piu' tool in una chiamata, scritti come programma.

Perche' esiste
--------------
Ogni tool call costa un giro di modello: generare la chiamata, aspettare il
risultato, rileggerlo nel contesto. Per un lavoro meccanico su tanti file --
"trova tutti i punti che usano X e cambiali in Y", "leggi questi venti JSON e
dimmi quali hanno il campo Z" -- il modello spende dieci passi e riempie il
contesto di risultati intermedi che gli servono solo per decidere la chiamata
successiva. Con Qwen4 a 350 tok/s scrivere un programma che fa tutto costa
pochi secondi, e nel contesto rientra solo cio' che il programma stampa.

E' la tecnica che a fine 2026 si chiama *programmatic tool calling*: il
modello orchestra i tool con il codice invece che con una chiamata per volta.

Come funziona
-------------
Il programma del modello viene preceduto dal testo di ``script_lib.py`` (le
funzioni ``read``, ``write``, ``edit``, ``search``, ``ls``, ``run``) e passato
a ``python3 -`` sullo stdin: nella sandbox Docker con ``docker exec -i``, o
sull'host se la sandbox e' spenta. Niente file nel workspace, niente limiti di
lunghezza della riga di comando.

La libreria stampa alla fine una riga marcata con gli effetti; ``separa``
la toglie dallo stdout e la restituisce, e ``core/tools.tool_script`` la usa
per tenere l'harness al corrente come dopo un ``write_file``: file noti,
file toccati, simboli nuovi (per la rete di copertura).

Cosa non fa
-----------
* Le verifiche dentro ``run()`` entrano nel registro con il loro exit code
  (``Effetti.comandi``), ma un verde seguito da una scrittura dello stesso
  programma no: non misura il codice che resta. Quelle lanciate con
  ``subprocess`` non si vedono: per una verifica resta meglio ``run_command``.
* Il guard-rail dei comandi si applica al **testo** del programma, come a un
  ``python -c`` passato a ``run_command``; la sandbox resta il recinto vero.
* Il rifiuto di modificare le asserzioni dei test con una verifica rossa e il
  controllo di sintassi di ``write_file`` non ci sono, come per un ``sed -i``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_TOOL = "script"

_LIB = Path(__file__).with_name("script_lib.py")
MARCATORE = "\x1e__HARNESS_EFFETTI__"


def libreria() -> str:
    """Il testo della libreria, letto alla chiamata (e' piccolo)."""
    return _LIB.read_text(encoding="utf-8")


def componi(codice: str, *, conosciuti: set[str] | frozenset[str],
            sola_lettura: bool, perimetro: tuple[str, ...] | None = None) -> str:
    """Il programma completo: libreria, stato dell'harness, codice del modello.

    Il codice del modello gira con ``exec`` in un dizionario suo, compilato con
    il nome ``<script>``: i numeri di riga dei traceback sono quelli del suo
    programma, non quelli della libreria davanti.
    """
    return (
        libreria()
        + "\n\n# --- stato passato dall'harness ---\n"
        + f"_CONOSCIUTI = set({json.dumps(sorted(conosciuti), ensure_ascii=False)})\n"
        + f"_SOLA_LETTURA = {bool(sola_lettura)!r}\n"
        + f"_PERIMETRO = {tuple(perimetro) if perimetro is not None else None!r}\n"
        + "\n# --- il programma del modello ---\n"
        + f"_CODICE = {json.dumps(codice, ensure_ascii=False)}\n"
        + "_SPAZIO = {'__name__': '__main__', 'read': read, 'write': write, 'edit': edit,\n"
        + "           'search': search, 'ls': ls, 'run': run, 'Esito': Esito}\n"
        + "exec(compile(_CODICE, '<script>', 'exec'), _SPAZIO)\n"
    )


@dataclass
class Effetti:
    """Cio' che il programma ha fatto al workspace, secondo la libreria."""

    scritti: dict[str, str] = field(default_factory=dict)
    prima: dict[str, str | None] = field(default_factory=dict)
    nuovi: list[str] = field(default_factory=list)
    letti: list[str] = field(default_factory=list)
    comandi: list[dict[str, Any]] = field(default_factory=list)
    # False se la riga marcata non e' arrivata (timeout, processo ucciso):
    # gli effetti ci possono essere stati, ma l'harness non li conosce.
    noti: bool = True


def separa(stdout: str) -> tuple[str, Effetti]:
    """Toglie dallo stdout la riga degli effetti e la restituisce letta."""
    testo = stdout or ""
    indice = testo.rfind(MARCATORE)
    if indice < 0:
        return testo, Effetti(noti=False)
    riga = testo[indice + len(MARCATORE):].split("\n", 1)[0]
    pulito = testo[:indice].rstrip("\n")
    try:
        dati: Any = json.loads(riga)
    except ValueError:
        return pulito, Effetti(noti=False)
    if not isinstance(dati, dict):
        return pulito, Effetti(noti=False)
    scritti = dati.get("scritti") if isinstance(dati.get("scritti"), dict) else {}
    prima = dati.get("prima") if isinstance(dati.get("prima"), dict) else {}
    letti = dati.get("letti") if isinstance(dati.get("letti"), list) else []
    nuovi = dati.get("nuovi") if isinstance(dati.get("nuovi"), list) else []
    return pulito, Effetti(
        scritti={str(k): str(v) for k, v in scritti.items()},
        prima={str(k): (v if isinstance(v, str) else None) for k, v in prima.items()},
        nuovi=[str(x) for x in nuovi],
        letti=[str(x) for x in letti],
        comandi=_comandi(dati),
    )


def _comandi(dati: dict[str, Any]) -> list[dict[str, Any]]:
    finali = dati.get("scritture")
    esiti = []
    for voce in dati.get("comandi") or []:
        if not (isinstance(voce, list) and len(voce) == 3 and isinstance(voce[1], int)):
            continue
        if voce[1] == 0 and voce[2] != finali:
            continue
        esiti.append({"comando": str(voce[0])[:2_000], "returncode": voce[1]})
    return esiti
