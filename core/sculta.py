"""Sculta: modellazione 3D per l'agente, attraverso la sua CLI.

Sculta (https://github.com/wrong-nebula/sculta) e' un motore di modellazione
poliedrica in Rust, pensato per gli agenti: un linguaggio a pipe dichiarativo
(``box(4, 2, 0.4) | cut(cyl(0.5, 1))``), booleane che restano a tenuta stagna,
e un renderer da studio senza GPU che fa un PNG in pochi millisecondi.

Si usa la **CLI** e non il server MCP. L'harness non ha un client MCP, e per
quattro tool non valeva costruirne uno; ma la ragione vera e' un'altra: con la
CLI il modello sta in un file ``.sculta`` del workspace, e il modello lo
modifica con ``edit_file`` come qualsiasi altro sorgente. Lo stato vive su
disco e non in un processo che muore col turno, e un'iterazione e' una
modifica di due righe invece di uno script riscritto per intero.

L'eseguibile si cerca in quest'ordine:

1. ``sculta_cmd`` nelle impostazioni, se l'utente l'ha scritto;
2. ``sculta`` sul PATH (il binario nativo, o ``npm i -g sculta-3d``);
3. ``npx -y sculta-3d``: basta Node 18, il primo avvio scarica ~1 MB.

Se non c'e' nessuno dei tre il tool **non esiste** per il modello: nessuno
schema, nessuna riga di prompt. Stessa regola della ricerca online -- una porta
chiusa a chiave descritta ad ogni passo costa token e invita a provarla.
"""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path
from typing import Any

SCULTA_TOOL = "sculta"
PACCHETTO_NPM = "sculta-3d"

# Le estensioni che la CLI sa scrivere, divise per flag: ``--out`` per le
# mesh, ``--render`` per l'anteprima, ``--draw`` per la tavola quotata. La CLI
# ne accetta **una per flag**, ed e' un limite suo, non nostro.
ESTENSIONI_MESH = (".glb", ".obj", ".stl", ".3mf", ".step", ".blend")
FLAG_PER_ESTENSIONE: dict[str, str] = {
    **dict.fromkeys(ESTENSIONI_MESH, "--out"),
    ".png": "--render",
    ".svg": "--draw",
}
VISTE = ("quad", "front", "back", "right", "left", "top", "iso")
UNITA = ("m", "cm", "mm", "um", "in", "ft")
ARGOMENTI_SPEC = ("deform", "curves", "uv", "remesh", "scene")

# Exit code documentati da ``sculta --help``.
ESITI = {
    0: "ok",
    1: "errore di script, di lettura o di esportazione",
    2: "uso della CLI non valido",
    3: "la geometria non e' a tenuta stagna (controllo strict fallito)",
}


def comando(settings: dict[str, Any]) -> list[str] | None:
    """Il comando con cui lanciare la CLI, o ``None`` se Sculta non c'e'.

    Spento nelle impostazioni vale come assente: e' cosi' che si toglie il
    tool al modello senza disinstallare niente.
    """
    if not settings.get("sculta_enabled", True):
        return None
    scritto = str(settings.get("sculta_cmd") or "").strip()
    if scritto:
        # Un percorso Windows con le barre rovesciate non sopravvive a shlex
        # in modalita' POSIX: si spezza a mano solo se serve.
        parti = shlex.split(scritto, posix=False)
        parti = [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in parti]
        eseguibile = trova(parti[0]) or (
            parti[0] if Path(parti[0]).is_file() else None
        )
        return [eseguibile, *parti[1:]] if eseguibile else None
    nativo = trova("sculta")
    if nativo:
        return [nativo]
    npx = trova("npx")
    if npx:
        return [npx, "-y", PACCHETTO_NPM]
    return None


def su_windows() -> bool:
    return os.name == "nt"


def cartelle_note() -> list[Path]:
    """Dove Node e npm mettono gli eseguibili su Windows, PATH o non PATH.

    L'harness eredita il PATH del terminale da cui parte: se quel terminale e'
    stato aperto prima di installare Node, o se l'avvio passa da un
    collegamento con un ambiente suo, ``C:\\Program Files\\nodejs`` non c'e'
    e ``shutil.which`` torna ``None`` con Node installato. Osservato il
    07/12/2026: tool sparito dallo schema e Qwen che ripiega su uno script.
    """
    if not su_windows():
        return []
    cartelle = []
    for variabile, sotto in (
        ("ProgramFiles", "nodejs"),
        ("ProgramFiles(x86)", "nodejs"),
        ("APPDATA", "npm"),  # dove finisce ``npm install -g sculta-3d``
        ("LOCALAPPDATA", "Programs/nodejs"),
    ):
        radice = os.environ.get(variabile)
        if radice:
            cartelle.append(Path(radice) / sotto)
    return cartelle


def trova(nome: str) -> str | None:
    """``shutil.which`` e, se fallisce, le cartelle note di Node.

    Su Windows si cerca il ``.cmd`` e non il nome nudo: nella cartella di Node
    c'e' anche ``npx`` senza estensione, uno script bash che CreateProcess non
    sa lanciare.
    """
    trovato = shutil.which(nome)
    if trovato:
        return trovato
    for cartella in cartelle_note():
        for estensione in (".cmd", ".exe"):
            candidato = cartella / f"{nome}{estensione}"
            if candidato.is_file():
                return str(candidato)
    return None


def diagnosi(settings: dict[str, Any]) -> dict[str, Any]:
    """Per le impostazioni: Sculta e' stata trovata, e come?"""
    cmd = comando(settings)
    if not settings.get("sculta_enabled", True):
        return {"trovata": False, "motivo": "spenta"}
    if cmd is None:
        return {"trovata": False, "motivo": "non_trovata"}
    return {"trovata": True, "comando": " ".join(cmd)}


def argomenti_eval(
    uscite: dict[str, str], *, scene: bool, view: str, unit: str
) -> list[str]:
    """I flag di ``sculta eval`` per le uscite gia' risolte (flag -> percorso)."""
    args = ["eval", "--strict", "--critique"]
    if scene:
        args.append("--scene")
    if unit:
        args += ["--unit", unit]
    for flag in ("--out", "--render", "--draw"):
        if flag in uscite:
            args += [flag, uscite[flag]]
    if view and "--render" in uscite:
        args += ["--view", view]
    return args


def ambiente(cmd: list[str]) -> dict[str, str]:
    """L'ambiente del processo: il PATH con davanti le cartelle di Node.

    ``npx.cmd`` e ``sculta.cmd`` sono script che a loro volta lanciano
    ``node`` per nome. Trovarli fuori dal PATH non basta: se la cartella di
    Node non e' nel PATH del figlio, cmd.exe risponde "'node' non e'
    riconosciuto". Osservato il 07/12/2026, subito dopo aver aggiunto la
    ricerca nelle cartelle note.
    """
    env = dict(os.environ)
    davanti = [str(Path(cmd[0]).parent)] if cmd else []
    davanti += [str(c) for c in cartelle_note() if c.is_dir()]
    attuale = env.get("PATH") or env.get("Path") or ""
    gia = {voce.rstrip("\\/").lower() for voce in attuale.split(os.pathsep) if voce}
    nuove = []
    for voce in davanti:
        if voce.rstrip("\\/").lower() not in gia and voce not in nuove:
            nuove.append(voce)
    valore = os.pathsep.join([*nuove, attuale]) if attuale else os.pathsep.join(nuove)
    # Su Windows la chiave puo' chiamarsi Path: si riscrive quella che c'e'.
    chiave = next((k for k in env if k.upper() == "PATH"), "PATH")
    env[chiave] = valore
    return env
