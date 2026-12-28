"""Quello che lo strato decisionale fa dentro un turno. Tutto spento di serie.

* ``ombra``: a ogni passo prevede la mossa successiva e la confronta con
  quella che il modello fa davvero. Non cambia niente del turno.
* ``verifica_automatica``: dopo una scrittura riuscita rilancia l'ultima
  verifica **gia' lanciata dal modello in questo turno** e ne accoda l'esito.
* ``strumenti_del_turno``: toglie dallo schema, per tutto il turno, i tool di
  nicchia che la richiesta non nomina.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.decisioni.mosse import MOSSE, categoria, mossa, regola_mossa, tratti_storia
from core.decisioni.strato import Cascata, Decisione, Decisore, Registro
from core.verifiche import (
    RUNNER_PYTEST,
    RUNNER_STATICI,
    _eseguibile,
    _scarta_wrapper,
    _senza_cd,
    _tokenizza,
)

# --------------------------------------------------------------------------- verifica automatica

DURATA_MASSIMA_S = 20.0
_SHELL = re.compile(r"[;&|<>`$\n]")
_CD_INTERNO = re.compile(r"^\s*cd\s+/work(?:/[\w./-]*)?\s*&&\s*")
_RIPETIBILI = RUNNER_PYTEST | {"py_compile", "unittest"} | (RUNNER_STATICI - {"black", "isort"})
_CHE_SCRIVONO = ("--fix", "--unsafe-fixes", "--write", "--add-noqa", "--basetemp", "--junit", "--output", "-o")


def ripetibile(comando: str) -> bool:
    """Si puo' rilanciare da soli? Solo test, lint e sintassi, su una riga senza shell.

    Il comando l'ha gia' lanciato il modello, nella stessa sandbox e con le
    stesse guardie: qui si esclude quello che, rifatto, avrebbe altri effetti.
    """
    if ".." in comando:
        return False
    nudo = _CD_INTERNO.sub("", comando, count=1)
    if _SHELL.search(nudo) or _senza_cd(nudo) != nudo.strip():
        return False
    token = _scarta_wrapper(_tokenizza(nudo) or [])
    if not token or _eseguibile(token[0]) not in _RIPETIBILI:
        return False
    if _eseguibile(token[0]) == "ruff" and token[1:2] != ["check"]:
        return False
    return not any(a.startswith(_CHE_SCRIVONO) for a in token[1:])


# --------------------------------------------------------------------------- strumenti del turno

ESSENZIALI = frozenset({
    "run_command", "read_file", "read_files", "write_file", "edit_file", "edit_files",
    "search_files", "list_files", "manage_plan", "ask_user_question",
})
# Un tool di nicchia resta se la richiesta ne parla. Parole larghe di proposito:
# lasciarne uno di troppo costa qualche token, toglierne uno utile costa il compito.
_RICHIAMI = {
    "processo": r"server|servizio|background|worker|demone|porta \d|avvia|websocket|api\b|http",
    "script": r"tutti i file|in blocco|rinomina|ogni file|massa|script",
    "simboli": r"simbol|definizion|refactor|rinomina|dove (?:e'|è|viene) usat|codebase|progetto",
    "preview": r"mostra|anteprima|html|pagina|sito|web|grafic|interfaccia|\bui\b|svg|gioco|demo|vedere",
    "manage_notes": r"\bnot[ae]\b|ricorda|appunt|memori",
    "sculta": r"sculta|\bstl\b|3d|stampa|modello solido|\bcad\b|step\b",
    "lavoratore": r"parallel|delega|lavorator|divid",
    "esplora": r"esplor|delega|panoramica|capire il codice|codebase|progetto",
    "wiki_search": r"wiki|document|conoscen",
    "web_search": r"",
    "web_fetch": r"",
}


def strumenti_del_turno(
    schema: list[dict[str, Any]], richiesta: str, messaggi: Sequence[dict[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Lo schema ristretto, uguale per tutto il turno per non rompere la cache.

    Un tool sconosciuto a questa tabella resta: si toglie solo cio' che si sa
    essere di nicchia. Resta anche un tool gia' usato nella conversazione.
    """
    usati = {str((c.get("function") or {}).get("name") or "")
             for m in messaggi for c in m.get("tool_calls") or []}

    def tieni(nome: str) -> bool:
        if nome in ESSENZIALI or nome in usati or nome not in _RICHIAMI:
            return True
        return bool(re.search(_RICHIAMI[nome], richiesta, re.IGNORECASE))
    return [t for t in schema if tieni(str(t["function"]["name"]))]


# --------------------------------------------------------------------------- nel turno


def cascata_mossa() -> Cascata:
    return Cascata("prossima_mossa", MOSSE,
                   [Decisore("regole", lambda c: regola_mossa(c["tratti"]), soglia=0.8)])


@dataclass(slots=True)
class DecisioniTurno:
    """Vive quanto un turno. L'agente la chiama in tre punti, tutti dopo i tool."""

    ombra: bool = False
    verifica_automatica: bool = False
    registro: Registro = field(default_factory=Registro)
    cascata: Cascata = field(default_factory=cascata_mossa)
    mosse: list[str] = field(default_factory=list)
    esiti: list[bool] = field(default_factory=list)
    _prevista: Decisione | None = None
    _ultima_verifica: str = ""

    def prevedi(self) -> None:
        if self.ombra:
            self._prevista = self.cascata.decidi({"tratti": tratti_storia(self.mosse, self.esiti)})

    def osserva(self, passo: int, chiamate: Sequence[tuple[str, dict[str, Any], bool, float]]) -> None:
        """Il passo e' finito: ``(tool, argomenti, riuscita, secondi)`` per ogni chiamata."""
        fatta = mossa([categoria(n, a) for n, a, _, _ in chiamate])
        if self.ombra and self._prevista is not None:
            d = self._prevista
            self.registro.scrivi(
                famiglia=d.famiglia, passo=passo, prevista=d.scelta, confidenza=round(d.confidenza, 3),
                fonte=d.fonte, ms=round(d.ms, 3), scartati=list(d.scartati), fatta=fatta,
                giusta=None if d.astenuta else d.scelta == fatta)
            self._prevista = None
        self.mosse.append(fatta)
        self.esiti.append(all(ok for _, _, ok, _ in chiamate))
        for nome, args, _, secondi in chiamate:
            comando = str(args.get("command") or "")
            if nome == "run_command" and categoria(nome, args) == "verifica":
                self._ultima_verifica = (
                    comando if secondi <= DURATA_MASSIMA_S and ripetibile(comando) else "")

    def verifica_da_rilanciare(
        self, chiamate: Sequence[tuple[str, dict[str, Any], bool, float]],
    ) -> str:
        """Il comando da rilanciare adesso, o "". Dopo ``osserva``."""
        if not self.verifica_automatica or not self._ultima_verifica:
            return ""
        categorie = [(categoria(n, a), ok) for n, a, ok, _ in chiamate]
        if any(c == "verifica" for c, _ in categorie):
            return ""        # l'ha appena fatta il modello
        return self._ultima_verifica if ("scrivi", True) in categorie else ""

    def segna_verifica(self, passo: int, verde: bool, secondi: float) -> None:
        self.registro.scrivi(famiglia="verifica_automatica", passo=passo, verde=verde,
                             ms=round(secondi * 1000, 1))


def dalle_impostazioni(impostazioni: dict[str, Any], file: Path | None = None) -> DecisioniTurno | None:
    """``None`` quando e' tutto spento: il ciclo dell'agente non se ne accorge nemmeno."""
    ombra = bool(impostazioni.get("decisioni_ombra"))
    verifica = bool(impostazioni.get("verifica_automatica"))
    if not ombra and not verifica:
        return None
    return DecisioniTurno(ombra=ombra, verifica_automatica=verifica, registro=Registro(file))


def nota_verifica(comando: str, risultato: str, verde: bool, limite: int = 3000) -> str:
    """Quello che il modello legge: l'esito, senza dire che il compito e' finito."""
    if len(risultato) > limite:
        risultato = risultato[: limite // 3] + "\n[...]\n" + risultato[-2 * limite // 3:]
    return (f"dopo la tua modifica l'harness ha rilanciato `{comando}`: "
            f"{'passa' if verde else 'fallisce'}. Non serve ripeterlo identico; copre solo cio' "
            f"che quel comando prova.\n{risultato}")
