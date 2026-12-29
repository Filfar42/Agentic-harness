"""Il confronto col programma vero, con i casi scelti dall'harness e non dall'autore.

Perche' esiste
--------------
Nella misura del 28/12/2026 tre turni di ``csvmini`` ignoravano l'opzione
``quoting`` in lettura. Il modello la credeva senza effetto, e nel suo confronto
con ``csv`` l'aveva lasciata fuori: 73.424 casi, nessuna differenza, 83 casi del
giudice sbagliati (``docs/audit/MISURA_MODIFICHE_ABC_2026-12-28.md``). Un
controllo scritto dall'autore eredita la convinzione sbagliata dell'autore.

Come funziona
-------------
1. Una lettura separata, che vede la richiesta e non il codice ne' la
   conversazione, scrive tre funzioni: ``genera(rng)``, ``mio(x)``, ``vero(x)``.
2. L'harness genera un campione e **misura** quali elementi nominati nella
   richiesta non compaiono mai, anche per singola funzione consegnata
   (``leggi`` con ``quoting``). Se ne mancano li dice, e la lettura si rifa'.
3. Poi confronta qualche migliaio di casi e torna al modello i piu' corti fra i
   diversi, con gli elementi che ricorrono di piu' nelle differenze.

Non decide che il lavoro e' sbagliato: anche il confronto puo' avere un errore, e
la nota lo dice. Il registro delle verifiche resta l'unico giudice.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from ..inference import service_text
from .regole import MIN_RICHIESTA, Riferimento, confronto_fatto

FILE = ".analisi/confronto_harness.py"
MAX_GIRI = 3
CAMPIONE = 400
CASI = 4_000
MAX_SECONDI = 60
MAX_ELEMENTI = 80
# A 16.000 glimmer finiva lo spazio ragionando su ``sql`` e ``interprete``, e la
# risposta tagliata si butta: sei tentativi su sei senza generatore (29/12/2026).
MAX_TOKEN = 32_000
_SEGNO = "@@confronto@@"

PROMPT = """\
Non eseguire la richiesta qui sopra. Serve un confronto automatico fra il codice \
consegnato e {nome} ({come}), che la richiesta prende a modello. Il codice non lo vedi \
apposta: decidi i casi solo dalla richiesta. I file consegnati sono: {file}.

Scrivi un solo blocco ```python con tre funzioni:
- `genera(rng)`: torna un ingresso a caso usando solo `rng` (un `random.Random`). \
L'ingresso e' fatto di tuple, liste, dizionari, stringhe e numeri. Se le funzioni \
consegnate sono piu' d'una, il primo elemento e' il nome della funzione. Combina fra loro \
tutti gli elementi che la richiesta nomina, con i nomi della richiesta, e solo quelli: niente \
opzioni ne' tipi di valore che la richiesta non ammette, anche se {nome} li accetta. Casi quasi sempre \
corti, molti ai margini (vuoto, zero, negativo, ripetuto), qualcuno non valido.
- `mio(ingresso)`: importa il codice consegnato, lo chiama e torna il risultato.
- `vero(ingresso)`: ottiene lo stesso risultato da {nome}, nella stessa forma.

Passa ogni opzione a ogni funzione che la accetta, anche dove pensi che non abbia \
effetto: lo dira' {nome}. Non scrivere valori attesi, non catturare eccezioni, non \
stampare niente e non elencare casi a mano: usa `rng`."""

# Una risposta vuota e' quasi sempre una risposta tagliata: ridare il blocco vuoto da
# correggere non dice niente.
VUOTA = """

La risposta di prima e' finita prima del blocco di codice. Ragiona poco e scrivi subito \
una versione semplice: poche forme di ingresso, corte, combinate a caso."""

RIFAI = """

La versione di prima era questa:
```python
{codice}
```
{problema}
Riscrivila intera, corretta."""

NOTA = (
    "<differenze_dal_vero>\nL'harness ha confrontato il tuo codice con {nome} su {provati} "
    "ingressi generati dalla richiesta: {diversi} danno un risultato diverso.{ricorrenti}\n"
    "Esempi, i piu' corti:\n{esempi}\n"
    "Per ognuno trova la regola che manca, non il singolo caso, e correggi il codice. "
    "Rilancia il confronto con `python3 {file}`; poi rilancia i test. Se e' il confronto a "
    "chiamare male {nome} o il tuo codice, non cambiare il codice: dillo nella risposta "
    "finale.\n</differenze_dal_vero>"
)

# Gira nella sandbox. Le righe con @@ le riempie l'harness.
_MOTORE = '''

# --- da qui in poi lo scrive l'harness -------------------------------------
import copy as _copy, json as _json, random as _random, re as _re, signal as _signal
import sys as _sys, time as _time

_ELEMENTI = @@ELEMENTI@@
_FUNZIONI = @@FUNZIONI@@
_PAROLE = set(@@PAROLE@@)      # tutte le parole della richiesta
_OPZIONI = @@OPZIONI@@         # la richiesta scrive ``f(..., **opzioni)``
_CADUTE = {"IndexError", "KeyError", "AttributeError", "UnboundLocalError", "NameError",
           "RecursionError", "AssertionError", "ImportError", "ModuleNotFoundError"}


class _Tempo(BaseException):
    pass


def _suona(*_):
    raise _Tempo


_SVEGLIA = hasattr(_signal, "setitimer")
if _SVEGLIA:
    _signal.signal(_signal.SIGALRM, _suona)


def _prova(f, x):
    if _SVEGLIA:
        _signal.setitimer(_signal.ITIMER_REAL, 2)
    try:
        return "valore", repr(f(_copy.deepcopy(x)))
    except _Tempo:
        return "tempo", "oltre 2 secondi"
    except (Exception, SystemExit) as e:
        return "errore", type(e).__name__, str(e)[:120]
    finally:
        if _SVEGLIA:
            _signal.setitimer(_signal.ITIMER_REAL, 0)


def _uguali(vero, mio):
    if vero[0] != mio[0]:
        return False
    if vero[0] == "errore":      # conta il rifiuto, non il tipo; un crollo pero' non e' un rifiuto
        return mio[1] == vero[1] or mio[1] not in _CADUTE
    return vero == mio


def _dice(e, testo):
    return _re.search(r"(?<![A-Za-z0-9_])" + _re.escape(e) + r"(?![A-Za-z0-9_])", testo, _re.I) is not None


def _fuori(x):
    """Cio' che la richiesta non nomina: un'opzione, o un tipo di valore. Li' una
    differenza non e' un difetto del codice."""
    if _OPZIONI and isinstance(x, (tuple, list)):
        for d in x:
            if isinstance(d, dict):
                for k in d:
                    if isinstance(k, str) and k not in _PAROLE:
                        return "opzione " + k[:40]
    da_vedere = [x]
    while da_vedere:
        v = da_vedere.pop()
        if isinstance(v, dict):
            da_vedere += [*v.keys(), *v.values()]
        elif isinstance(v, (tuple, list)):
            da_vedere += v
        elif not (v is None or isinstance(v, (str, int, float)) or type(v).__name__ in _PAROLE):
            return "tipo " + type(v).__name__
    return ""


def _mostra(r):
    return r[1] if r[0] == "valore" else ("eccezione " + " ".join(r[1:]) if r[0] == "errore" else r[1])


def _principale(modo, quanti, secondi, seme):
    rng, fine = _random.Random(seme), _time.monotonic() + secondi
    casi, viste, riusciti, scartati = [], set(), 0, {}
    for _ in range(quanti * 3):
        if len(casi) >= quanti or _time.monotonic() > fine:
            break
        x = genera(rng)
        testo = repr(x)
        if testo in viste:
            continue
        viste.add(testo)
        fuori = _fuori(x)
        if fuori:
            scartati[fuori] = scartati.get(fuori, 0) + 1
            continue
        vero = _prova(globals()["vero"], x)
        if vero[0] == "tempo":
            continue
        riusciti += vero[0] == "valore"
        mio = _prova(globals()["mio"], x) if modo != "campione" else vero
        casi.append((testo, vero, mio, _uguali(vero, mio)))
    esito = {"provati": len(casi), "riusciti": riusciti, "scartati": scartati}
    if modo == "campione":
        testi = [c[0] for c in casi]
        esito["mancano"] = [e for e in _ELEMENTI if not any(_dice(e, t) for t in testi)]
        if len(_FUNZIONI) > 1:
            for f in _FUNZIONI:
                suoi = [t for t in testi if _dice(f, t)]
                esito["mancano"] += [f + " con " + e for e in _ELEMENTI if e not in _FUNZIONI
                                     and e not in esito["mancano"] and not any(_dice(e, t) for t in suoi)]
        errori = sorted({" ".join(c[1][1:]) for c in casi if c[1][0] == "errore"})
        esito["errori"] = errori[:5]
        return esito
    diversi = sorted((c for c in casi if not c[3]), key=lambda c: len(c[0]))
    esito["diversi"] = len(diversi)
    media = len(diversi) / max(len(casi), 1)
    ricorrenti = []
    for e in _ELEMENTI:
        con = [c for c in casi if _dice(e, c[0])]
        quota = sum(not c[3] for c in con) / len(con) if len(con) >= 20 else 0
        if len(con) < len(casi) and quota >= 0.05 and quota >= 1.5 * media:
            ricorrenti.append((round(quota, 3), e))
    esito["ricorrenti"] = [e for _, e in sorted(ricorrenti, reverse=True)[:5]]
    # I piu' corti, ma non otto volte lo stesso: uno per insieme di elementi e tipo d'esito.
    scelti, forme = [], set()
    for giro in (0, 1):
        for c in diversi:
            forma = (c[1][0], c[2][:2] if c[2][0] == "errore" else c[2][0],
                     tuple(e for e in _ELEMENTI if _dice(e, c[0])))
            if len(scelti) < 8 and c not in scelti and (giro or forma not in forme):
                forme.add(forma)
                scelti.append(c)
    esito["esempi"] = [{"ingresso": c[0][:600], "atteso": _mostra(c[1])[:400],
                        "avuto": _mostra(c[2])[:400]} for c in sorted(scelti, key=lambda c: len(c[0]))]
    return esito


if __name__ == "__main__":
    _a = _sys.argv[1:]
    _r = _principale(_a[0] if _a else "tutto", int(_a[1]) if len(_a) > 1 else @@CASI@@,
                     float(_a[2]) if len(_a) > 2 else @@SECONDI@@, int(_a[3]) if len(_a) > 3 else 0)
    if len(_a) > 3:
        print("@@SEGNO@@" + _json.dumps(_r))
    else:
        print(_r["provati"], "ingressi provati,", _r.get("diversi", 0), "diversi")
        for _e in _r.get("esempi", []):
            print("- ingresso", _e["ingresso"], "\\n  atteso ", _e["atteso"], "\\n  ottenuto", _e["avuto"])
        _sys.exit(1 if _r.get("diversi") else 0)
'''

# ``esegui(argomenti) -> (codice d'uscita, testo)``: lancia FILE nella sandbox.
Esegui = Callable[[str], tuple[int, str]]


@dataclass(slots=True)
class Confronto:
    """Il confronto di un turno: si scrive una volta, si rigioca con semi nuovi."""

    rif: Riferimento
    script: str = ""
    giri: int = 0
    mancano: list[str] = field(default_factory=list)


def funzioni_consegnate(sorgenti: dict[str, str], richiesta: str) -> list[str]:
    """Le funzioni di primo livello che la richiesta chiama per nome."""
    nomi = []
    for testo in sorgenti.values():
        try:
            albero = ast.parse(testo)
        except (SyntaxError, ValueError):
            continue
        nomi += [n.name for n in albero.body if isinstance(n, ast.FunctionDef)
                 and re.search(rf"\b{re.escape(n.name)}\(", richiesta)]
    return list(dict.fromkeys(nomi))


def elementi(richiesta: str, funzioni: list[str], rif: Riferimento) -> list[str]:
    """I nomi che la richiesta scrive fra apici inversi: opzioni, parole chiave, funzioni."""
    trovati: dict[str, None] = dict.fromkeys(funzioni)
    esclusi = {rif.nome.lower(), rif.nome.lower().rstrip("0123456789"), "python", "pytest", "import"}
    for pezzo in re.findall(r"`([^`\n]+)`", richiesta):
        if re.search(r"\.(?:py|md|txt|json)\b|\bpytest\b", pezzo) or rif.nome + "." in pezzo:
            continue
        # Dentro ``leggi(testo, **opzioni)`` ci sono nomi di parametri, non elementi.
        senza = pezzo
        for f in funzioni:
            senza = re.sub(rf"\b{re.escape(f)}\(.*", f, senza)
        for nome in re.findall(r"[A-Za-z_][A-Za-z_0-9]+", senza):
            if nome.lower() not in esclusi and not nome.startswith("__"):
                trovati.setdefault(nome)
    return list(trovati)[:MAX_ELEMENTI]


def _codice(risposta: str) -> str:
    blocchi = re.findall(r"```(?:python|py)?\s*\n(.*?)```", risposta, re.S)
    return max(blocchi, key=len).strip() if blocchi else ""


def _difetto(codice: str, rif: Riferimento, moduli: list[str]) -> str:
    """Perche' il codice proposto non e' usabile, o vuoto."""
    try:
        nomi = {n.name for n in ast.parse(codice).body if isinstance(n, ast.FunctionDef)}
    except (SyntaxError, ValueError) as e:
        return f"Non e' Python valido: {e}."
    mancano = [n for n in ("genera", "mio", "vero") if n not in nomi]
    if mancano:
        return f"Mancano le funzioni {', '.join(mancano)}."
    # ``rng.`` e' il generatore: per il resto vale la stessa prova di ``regole``.
    if not confronto_fatto(rif, moduli, ["random\n" + codice]):
        return f"Non usa sia {rif.nome} sia il codice consegnato ({', '.join(moduli)})."
    return ""


def _monta(codice: str, voci: list[str], funzioni: list[str], richiesta: str) -> str:
    motore = _MOTORE
    parole = sorted(set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", richiesta)))
    opzioni = re.search(r"\w\([^()\n]*\*\*[A-Za-z_]", richiesta) is not None
    for segno, valore in (("ELEMENTI", repr(voci)), ("PAROLE", repr(parole)), ("OPZIONI", repr(opzioni)),
                          ("FUNZIONI", repr(funzioni)), ("CASI", str(CASI)),
                          ("SECONDI", str(MAX_SECONDI)), ("SEGNO", _SEGNO)):
        motore = motore.replace(f"@@{segno}@@", valore)
    return "import os, sys\nsys.path.insert(0, os.getcwd())\n" + codice + motore


def _esito(uscita: tuple[int, str]) -> dict[str, Any] | None:
    for riga in reversed(uscita[1].splitlines()):
        if riga.startswith(_SEGNO):
            try:
                return json.loads(riga[len(_SEGNO):])
            except ValueError:
                return None
    return None


def prepara(richiesta: str, rif: Riferimento, sorgenti: dict[str, str], *, backend: Any, params: Any,
            scrivi: Callable[[str], None], esegui: Esegui, should_stop: Any = None) -> Confronto | None:
    """Scrive il confronto e ne misura la copertura. ``None``: non se n'e' cavato uno usabile."""
    if len(richiesta) < MIN_RICHIESTA or not sorgenti:
        return None
    moduli = [re.sub(r"^.*/|\.py$", "", f) for f in sorgenti]
    funzioni = funzioni_consegnate(sorgenti, richiesta)
    voci = elementi(richiesta, funzioni, rif)
    p = replace(params, max_tokens=min(int(getattr(params, "max_tokens", 0) or MAX_TOKEN), MAX_TOKEN))
    base = (f"# Richiesta\n{richiesta}\n\n# Domanda\n"
            + PROMPT.format(nome=rif.nome, come=rif.come, file=", ".join(sorgenti)))
    migliore, coda, vuote = None, "", 0
    for _ in range(3):
        if should_stop is not None and should_stop():
            return None
        codice = _codice(service_text(
            backend, [{"role": "system", "content": "Rispondi solo con un blocco di codice Python."},
                      {"role": "user", "content": base + coda}], p, should_stop=should_stop))
        if not codice:
            vuote += 1
            if vuote == 2:
                break      # la terza costerebbe altrettanto per lo stesso esito
            coda = VUOTA
            continue
        problema = _difetto(codice, rif, moduli)
        if not problema:
            script = _monta(codice, voci, funzioni, richiesta)
            scrivi(script)
            uscita = esegui(f"campione {CAMPIONE} 30 1")
            esito = _esito(uscita)
            if esito is None:
                problema = "Si ferma con un errore:\n" + uscita[1][-800:]
            elif esito["provati"] < CAMPIONE // 10 or esito["riusciti"] < esito["provati"] * 0.2:
                problema = (f"{rif.nome} da' un risultato solo su {esito['riusciti']} ingressi dei "
                            f"{esito['provati']} diversi generati. Errori: {'; '.join(esito['errori'])}.")
                if esito["scartati"]:
                    problema += (" Scartati perche' la richiesta non li ammette: "
                                 + ", ".join(list(esito["scartati"])[:8]) + ".")
            else:
                mancano = esito["mancano"]
                if migliore is not None and len(mancano) >= len(migliore.mancano):
                    break      # gliel'abbiamo gia' detto e non ne ha aggiunti
                migliore = Confronto(rif, script, mancano=mancano)
                if not mancano:
                    break
                problema = ("In " + str(esito["provati"]) + " ingressi generati non compare mai: "
                            + ", ".join(mancano[:40]) + ". Aggiungi quelli che riguardano gli ingressi; "
                            "salta solo i nomi che la richiesta vieta o che non sono ingressi.")
        coda = RIFAI.format(codice=codice[:20_000], problema=problema)
    if migliore is not None:
        scrivi(migliore.script)
    return migliore


def gioca(c: Confronto, *, scrivi: Callable[[str], None], esegui: Esegui) -> dict[str, Any] | None:
    """Un giro con un seme mai usato. ``None``: il confronto non e' arrivato in fondo."""
    c.giri += 1
    scrivi(c.script)      # il modello puo' averlo cambiato
    return _esito(esegui(f"tutto {CASI} {MAX_SECONDI} {1000 + c.giri}"))


def nota(c: Confronto, esito: dict[str, Any]) -> str:
    esempi = "\n".join(f"- ingresso: {e['ingresso']}\n  {c.rif.nome}: {e['atteso']}\n  tuo codice: {e['avuto']}"
                       for e in esito["esempi"])
    ricorrenti = (" Le differenze sono piu' frequenti con: "
                  + ", ".join(f"`{e}`" for e in esito["ricorrenti"]) + ".") if esito["ricorrenti"] else ""
    return NOTA.format(nome=c.rif.nome, provati=esito["provati"], diversi=esito["diversi"],
                       ricorrenti=ricorrenti, esempi=esempi, file=FILE)
