"""Le regole della richiesta, una per una: quale test le prova, e chi dice il giusto.

Perche' esiste
--------------
Il 23/12/2026 glimmer-1.5 ha fallito 18 turni difficili su 19, e 16 si sono
chiusi verdi (``docs/audit/PERCHE_GLIMMER_FALLISCE_2026-12-23.md``). Il verde
veniva da test scritti dallo stesso autore sulle parti che aveva in mente: la
regola sbagliata non aveva nessun test, oppure ne aveva uno col valore atteso
ricordato male. Il controllo di prima ("funzioni nuove senza test") chiedeva
prove di funzioni interne, mai della regola scoperta.

Due pezzi:

* **la copertura delle regole** (a chiusura): una lettura che vede solo la
  richiesta e i file di test, non il codice ne' la conversazione, elenca le
  regole e il test che prova ognuna. L'harness crede solo ai test che esistono
  davvero: gli altri valgono come "nessuno";
* **il riferimento** (all'inizio): se la richiesta prende a modello un programma
  che nella sandbox c'e', i valori attesi si chiedono a lui. A chiusura si guarda
  se un confronto con ingressi generati e' stato scritto davvero.

Nessuno dei due decide che il lavoro e' giusto o sbagliato: aggiungono lavoro
prima del riepilogo, e il registro delle verifiche resta l'unico giudice.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ..inference import service_text

# Sotto questa lunghezza una richiesta non e' un elenco di regole.
MIN_RICHIESTA = 400
MAX_TEST_CHARS = 120_000
MAX_DOC_CHARS = 30_000
MAX_SCOPERTE = 40
MAX_TOKEN_REGOLE = 8_000
TENTATIVI = 3

_NOME = re.compile(r"[A-Za-z_][\w.-]{0,40}")
_GENERATI = re.compile(r"\brandom\b|\bhypothesis\b|\bproduct\(|\brandrange\b|\bchoices?\(")

PROMPT_REGOLE = """\
Sopra ci sono la richiesta fatta a un programmatore, i documenti che nomina e i \
test che ha scritto. Non eseguirla. Devi dire quali regole della richiesta non sono provate da nessun test.

Scomponi la richiesta in regole singole e verificabili: ogni voce di un elenco, \
ogni operatore, funzione, opzione o forma nominata, ogni caso d'errore, ogni \
"solo", "anche", "mai", "subito", ogni limite di quantita' o di tempo. Poi aggiungi:
- fino a 6 coppie di regole che nella stessa situazione si influenzano (per \
esempio un'operazione fatta mentre un'altra e' a meta', o due opzioni insieme);
- per ogni requisito di velocita' o quantita', l'ordine o la forma d'ingresso \
piu' sfavorevole, non solo quello comodo.

Rispondi solo con righe JSON, una per regola, senza altro testo:
{"regola": "la regola, con le parole della richiesta", "test": "nome esatto della \
funzione di test che la prova, oppure vuoto", "prova": "se il test e' vuoto, un \
ingresso concreto che la metterebbe alla prova"}
Un test vale solo se il suo contenuto controlla proprio quella regola: un nome \
che le somiglia non basta. Nel dubbio lascia "test" vuoto. Metti per prime le \
regole senza test. Al massimo 60 righe."""

PROMPT_RIFERIMENTO = """\
Non eseguire la richiesta qui sopra: classificala. Dice che il risultato deve \
essere uguale a quello di un programma, un linguaggio o una libreria X che esiste \
gia' ("come fa X", "identico a X", "sostituisce X", "stessa semantica di X")?
Rispondi con una sola riga JSON:
{"tipo": "modulo", "nome": "..."} se X si puo' usare da un modulo Python della \
libreria standard o installato (il nome da importare);
{"tipo": "programma", "nome": "..."} se X e' un linguaggio o un programma da \
riga di comando (il nome del comando, per esempio node, python3, jq);
{"tipo": "nessuno", "nome": ""} se la richiesta non prende a modello niente."""

NOTA_RIFERIMENTO = (
    "<riferimento_disponibile>\nLa richiesta prende a modello {nome}, e nella sandbox "
    "c'e' davvero ({come}). I valori attesi chiedili a lui, non scriverli a memoria. "
    "Appena hai una prima versione, scrivi in .analisi/ un confronto che genera "
    "ingressi a caso combinando fra loro tutti gli elementi elencati nella richiesta, "
    "li passa al tuo codice e a {nome}, e stampa le prime differenze: casi scelti da "
    "te provano solo cio' a cui hai gia' pensato. I divieti della richiesta valgono "
    "per il codice consegnato: li' {nome} non va usato.\n</riferimento_disponibile>"
)

NOTA_CONFRONTO_MANCANTE = (
    "<confronto_mancante>\nLa richiesta prende a modello {nome}, che nella sandbox c'e' "
    "({come}), ma in questo turno non risulta nessun confronto con ingressi generati. "
    "Scrivilo adesso in .analisi/: ingressi a caso che combinano tutti gli elementi "
    "elencati nella richiesta, qualche migliaio, stesso ingresso al tuo codice e a "
    "{nome}. Correggi il codice finche' non resta nessuna differenza.\n"
    "</confronto_mancante>"
)

NOTA_REGOLE = (
    "<regole_senza_test>\nUna lettura che ha visto solo la richiesta e i tuoi test non ha "
    "trovato una prova per queste regole:\n{elenco}\nPer ognuna scrivi un test con un "
    "valore atteso esplicito ed eseguilo. Il valore atteso viene {fonte}, non da cio' "
    "che il codice fa adesso. Se un test nuovo fallisce, correggi il codice; cambia "
    "l'aspettativa solo se {prova_contraria}. Se una regola e' gia' provata, "
    "passa oltre.\n</regole_senza_test>"
)


@dataclass(frozen=True, slots=True)
class Riferimento:
    tipo: str
    nome: str

    @property
    def comando(self) -> str:
        return (f'python3 -c "import {self.nome}"' if self.tipo == "modulo"
                else f"command -v {self.nome}")

    @property
    def come(self) -> str:
        return f"`import {self.nome}`" if self.tipo == "modulo" else f"comando `{self.nome}`"


def _righe_json(testo: str) -> list[dict[str, Any]]:
    righe = []
    for intera in testo.splitlines():
        riga = intera[max(intera.find("{"), 0):].strip().strip("`,")
        if riga.startswith("{"):
            # ``"\\d+"`` scritto con una barra sola non e' JSON: la barra e' testo.
            riga = re.sub(r'\\(["\\/]|u[0-9a-fA-F]{4})|\\',
                          lambda m: m[0] if m[1] else "\\\\", riga)
            try:
                dato = json.loads(riga)
            except ValueError:
                continue
            if isinstance(dato, dict):
                righe.append(dato)
    return righe


def _chiedi(domanda: str, testo: str, backend: Any, params: Any, max_tokens: int,
            should_stop: Any) -> list[dict[str, Any]]:
    p = replace(params, think=False, temperature=0.1,
                max_tokens=min(int(getattr(params, "max_tokens", 0) or max_tokens), max_tokens))
    # La domanda sta in fondo: detta solo nel system prompt, glimmer-1.5 leggeva
    # la richiesta come rivolta a lui e cominciava a eseguirla.
    messaggi = [{"role": "system", "content": "Rispondi solo con JSON, senza altro testo."},
                {"role": "user", "content": f"{testo}\n\n# Domanda\n{domanda}"}]
    for _ in range(TENTATIVI):
        # Una risposta vuota capita (circa una su sei nelle prove del 23/12/2026).
        righe = _righe_json(service_text(backend, messaggi, p, should_stop=should_stop))
        if righe or (should_stop is not None and should_stop()):
            return righe
    return []


def trova_riferimento(richiesta: str, *, backend: Any, params: Any,
                      disponibile: Callable[[str], bool], should_stop: Any = None) -> Riferimento | None:
    """Il programma preso a modello, se la richiesta lo nomina e la sandbox ce l'ha."""
    if len(richiesta) < MIN_RICHIESTA:
        return None
    for d in _chiedi(PROMPT_RIFERIMENTO, f"# Richiesta\n{richiesta}", backend, params, 600,
                     should_stop)[:1]:
        tipo, nome = str(d.get("tipo") or ""), str(d.get("nome") or "").strip()
        if tipo not in ("modulo", "programma") or not _NOME.fullmatch(nome):
            return None
        # Il nome deve venire dalla richiesta (``sqlite3`` da "SQLite"), non dal modello.
        radice = nome.split(".")[0].rstrip("0123456789").lower()
        if not radice or not re.search(rf"(?<![a-z]){re.escape(radice)}(?![a-z])", richiesta.lower()):
            return None
        # ``sqlite3`` e' tutti e due: vale la forma che nella sandbox c'e'.
        for t in (tipo, "programma" if tipo == "modulo" else "modulo"):
            if t == "modulo" and "-" in nome:
                continue
            trovato = Riferimento(t, nome)
            if disponibile(trovato.comando):
                return trovato
    return None


def documenti_nominati(richiesta: str, base: Path) -> str:
    """I testi del progetto che la richiesta chiama per nome: spesso le regole stanno li'."""
    pezzi = []
    for nome in dict.fromkeys(re.findall(r"[\w./-]+\.(?:md|txt|rst)\b", richiesta)):
        p = (base / nome).resolve()
        if p.is_relative_to(base.resolve()) and p.is_file():
            pezzi.append(f"## {nome}\n" + p.read_text(encoding="utf-8", errors="replace")[:MAX_DOC_CHARS])
    return "\n\n".join(pezzi[:4])


def confronto_fatto(rif: Riferimento, moduli: list[str], sorgenti: list[str]) -> bool:
    """Un sorgente del turno mette insieme riferimento, codice consegnato e ingressi generati?"""
    if rif.tipo == "modulo":
        usa = re.compile(rf"\b(?:import|from)\s+(?:[\w.]+\s*,\s*)*{re.escape(rif.nome)}\b")
    elif re.fullmatch(r"python[\d.]*", rif.nome):
        # Le prove girano gia' in Python: ``format(v, s)`` e' il riferimento, e
        # dal testo non si distingue. Bastano gli ingressi generati.
        usa = re.compile("")
    else:
        usa = re.compile(rf"\bsubprocess\b[\s\S]*\b{re.escape(rif.nome)}\b")
    return any(usa.search(s) and _GENERATI.search(s) and any(m in s for m in moduli)
               for s in sorgenti)


def regole_scoperte(richiesta: str, test: str, *, documenti: str = "",
                    backend: Any, params: Any,
                    should_stop: Any = None) -> list[tuple[str, str]] | None:
    """``[(regola, prova possibile)]`` senza un test che esista. ``None``: non si sa."""
    if len(richiesta) < MIN_RICHIESTA:
        return None
    righe = _chiedi(PROMPT_REGOLE,
                    f"# Richiesta\n{richiesta}\n\n"
                    + (f"# Documenti nominati\n{documenti}\n\n" if documenti else "")
                    + f"# Test scritti\n{test[:MAX_TEST_CHARS]}",
                    backend, params, MAX_TOKEN_REGOLE, should_stop)
    if not righe:
        return None
    nomi = set(re.findall(r"\b(?:def|function|func|fn|it|test)\s*\(?\s*['\"]?(\w+)", test))
    scoperte = []
    for d in righe:
        regola = " ".join(str(d.get("regola") or "").split())
        citati = re.findall(r"\w+", str(d.get("test") or ""))
        if regola and not any(c in nomi for c in citati):
            scoperte.append((regola[:240], " ".join(str(d.get("prova") or "").split())[:240]))
    return scoperte


def nota_regole(scoperte: list[tuple[str, str]], rif: Riferimento | None) -> str:
    elenco = "\n".join(f"- {r}" + (f" -- per esempio: {p}" if p else "")
                       for r, p in scoperte[:MAX_SCOPERTE])
    return NOTA_REGOLE.format(
        elenco=elenco,
        fonte=f"da {rif.nome} eseguito" if rif else "dalla frase della richiesta",
        prova_contraria=(f"{rif.nome} eseguito da' un altro risultato" if rif
                         else "la richiesta dice altro, e cita la frase"))
