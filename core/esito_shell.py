"""L'exit code di una riga di shell e' l'esito della verifica che contiene?

Il registro delle verifiche si fida dell'exit code. Per ``pytest -q`` va bene;
per ``pytest -q | tail; echo fine`` l'exit code e' quello di ``echo``, e una
suite rossa entrava nel registro come verde. Nelle sessioni salvate al
22/12/2026 otto verifiche su 284 con exit 0 hanno ancora questa forma, dopo che
``pipefail`` ha gia' coperto il caso semplice ``pytest | tail``.

Due pezzi, uno di riserva all'altro:

* **dentro la sandbox** la riga gira con delle funzioni di shell che portano il
  nome dei runner (``preludio``): ognuna lancia il programma vero e annota il
  suo exit code. Il registro riceve gli esiti dei singoli runner;
* **dove non si puo'** (host, immagine senza bash, ``sh -c``) resta la regola
  ``esito_attribuibile``: se l'exit code della riga puo' venire da altro, uno
  zero non e' un verde. Non e' nemmeno un rosso: non si sa.
"""

from __future__ import annotations

import re
import shlex
from typing import Any

MARCATORE = "\x1e__HARNESS_VERIFICHE__"
_CAMPO, _FINE = "\x1f", "\x1e"
MAX_COMANDO = 2_000

# I programmi che lanciano verifiche, o che lanciano chi le lancia. Le shell
# annidate mancano di proposito: ``bash -c "pytest; true"`` ha lo stesso
# problema un livello piu' giu', e a quello risponde ``esito_attribuibile``.
RUNNER = (
    "pytest", "py.test", "python", "python3", "uv", "poetry", "tox", "nox", "nose2",
    "ruff", "mypy", "pyright", "flake8", "pylint", "black", "isort",
    "npm", "npx", "yarn", "pnpm", "node", "jest", "vitest", "mocha", "eslint", "tsc",
    "cargo", "go", "dotnet", "mvn", "gradle", "make", "ctest", "rspec", "phpunit",
    "timeout", "env",
)

_REDIREZIONE = re.compile(r"\d*>&\d+|&>>?")
_OPERATORE = re.compile(r"^[();|&\n]+$")
_SHELL = frozenset({"sh", "bash", "dash", "zsh"})
_META = frozenset({"--version", "-V", "--help", "--collect-only", "--co", "--fixtures",
                   "--markers", "--setup-plan", "--listTests", "--list"})
_INSTALLA = frozenset({"install", "add", "ci", "sync", "uninstall", "remove"})
_GESTORI = frozenset({"pip", "pip3", "uv", "npm", "yarn", "pnpm", "poetry", "apt", "apt-get",
                      "cargo", "go", "conda"})
_PROVA_IN_LINEA = re.compile(r"\bassert|\braise\b|\bexit\s*\(|\bunittest\b|\bpytest\.main\b")

Segmento = tuple[list[str], str]


# Il corpo di un heredoc e' l'input di un programma, non una riga di comandi.
_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)??[ \t]*\2[ \t]*(?=\n|$)", re.S)


def segmenti(comando: str) -> list[Segmento] | None:
    """``[(parole, operatore che segue)]``, o ``None`` se la riga non si legge."""
    testo = _HEREDOC.sub(r"\3", comando or "")
    lexer = shlex.shlex(_REDIREZIONE.sub(" ", testo), posix=True,
                        punctuation_chars="();|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    pezzi: list[Segmento] = []
    parole: list[str] = []
    try:
        for token in lexer:
            if _OPERATORE.match(token):
                if parole:
                    pezzi.append((parole, token.strip() or ";"))
                    parole = []
            else:
                parole.append(token)
    except ValueError:
        return None
    if parole:
        pezzi.append((parole, ""))
    return pezzi


def _nudo(parole: list[str]) -> tuple[str, list[str]]:
    from .verifiche import _eseguibile, _scarta_wrapper

    nudo = _scarta_wrapper(list(parole))
    return (_eseguibile(nudo[0]).lower(), nudo[1:]) if nudo else ("", [])


def _in_linea(nome: str, argomenti: list[str]) -> bool:
    return bool(re.match(r"(python|node|py$)", nome)) and bool(
        {"-c", "-e", "-"} & set(argomenti[:2]))


def _estraneo(nome: str, argomenti: list[str]) -> bool:
    """Non parla del progetto, comunque finisca: lettura, file, installazione."""
    from .verifiche import NON_DIAGNOSTICI

    # ``uv pip install``: il sottocomando sta fra i primi due argomenti.
    return (not nome or nome in NON_DIAGNOSTICI or nome == "rm"
            or (nome in _GESTORI and bool(_INSTALLA & set(argomenti[:2]))))


def _misura(parole: list[str]) -> bool:
    """Il pezzo misura il progetto se esce 0? ``pytest --version`` no."""
    nome, argomenti = _nudo(parole)
    if _estraneo(nome, argomenti) or _META & set(argomenti):
        return False
    return not _in_linea(nome, argomenti) or bool(_PROVA_IN_LINEA.search(" ".join(argomenti)))


def lancia_una_verifica(parole: list[str]) -> bool:
    """Il programma lanciato e' un runner, o il suo nome sta solo nel testo?

    ``python -c "import pytest; ..."`` e' una sonda: se sbaglia non e' un rosso
    del progetto, e nessuno la rilancera' identica per spegnerlo.
    """
    nome, argomenti = _nudo(parole)
    if _estraneo(nome, argomenti):
        return False
    return not _in_linea(nome, argomenti) or bool(
        re.search(r"\b(?:pytest|unittest)\.main\b", " ".join(argomenti)))


def misura(comando: str) -> bool:
    """Un exit 0 di questo comando dice qualcosa sul progetto?"""
    pezzi = segmenti(comando)
    return pezzi is None or any(_misura(p) for p, _ in pezzi)


def _verifica(parole: list[str]) -> bool:
    from .ciclo.profilo import misura_il_progetto

    return misura_il_progetto(" ".join(parole)) and _misura(parole)


def verifiche_nella_riga(comando: str) -> list[str]:
    """I pezzi della riga che misurano il progetto, uno per comando."""
    return [shlex.join(p) for p, _ in segmenti(comando) or [] if _verifica(p)]


def esito_attribuibile(comando: str, *, pipefail: bool = True) -> bool:
    """Se una verifica della riga fallisce, la riga esce con un codice non zero?

    ``pipefail``: la riga gira con la regola della sandbox, che lo accende per
    ``pytest | filtro`` (``sandbox.pipeline_pytest``) e solo per quello.
    """
    from .sandbox import pipeline_pytest

    pezzi = segmenti(comando)
    if pezzi is None:
        return False
    pipe_ok = pipefail and pipeline_pytest(comando)
    for i, (parole, _) in enumerate(pezzi):
        nome = parole[0].rsplit("/", 1)[-1]
        if nome in _SHELL and "-c" in parole[:-1]:
            interno = parole[parole.index("-c") + 1]
            if not esito_attribuibile(interno, pipefail=False):
                return False
        if not _verifica(parole):
            continue
        if parole[0] in {"!", "if", "while", "until"}:
            return False
        seguono = [op for _, op in pezzi[i:]]
        if i == len(pezzi) - 1 and seguono[0] in {"", ";"}:
            continue
        ammessi = {"&&", "|"} if pipe_ok else {"&&"}
        # L'ultimo pezzo puo' chiudere con un a capo o un ``;`` di troppo.
        if any(op not in ammessi for op in seguono[:-1]) or seguono[-1] not in {"", ";"}:
            return False
    return True


def sonda_accanto(comando: str) -> bool:
    """Una verifica e una prova in linea sulla stessa riga (``pytest && python -c ...``).

    Il non zero puo' essere della prova, e la riga intera diventerebbe un rosso
    che nessuno rilancera' identico.
    """
    pezzi = [p for p, _ in segmenti(comando) or []]
    return any(map(_verifica, pezzi)) and any(
        _in_linea(*_nudo(p)) and not _verifica(p) for p in pezzi)


def filtro_che_mente(comando: str) -> bool:
    """``pytest | grep FAILED`` esce 1 quando e' tutto verde, e ``| head`` puo' troncarlo.

    Con ``pipefail`` la riga intera risultava rossa, e nessun ``pytest -q`` verde
    la spegneva: il 23/12/2026 un turno con 302 test verdi si e' chiuso rosso.
    ``tail`` legge tutto ed esce 0: li' l'exit code e' gia' quello del runner.
    """
    pezzi = segmenti(comando) or []
    return any(op == "|" and _verifica(parole) and _nudo(pezzi[i + 1][0])[0] != "tail"
               for i, (parole, op) in enumerate(pezzi[:-1]))


def solo_pipe_dopo_la_verifica(comando: str) -> bool:
    """Dopo la prima verifica ci sono soltanto filtri: l'exit code e' suo o loro."""
    pezzi = segmenti(comando) or []
    for i, (parole, _) in enumerate(pezzi):
        if _verifica(parole):
            return all(op == "|" for _, op in pezzi[i:-1]) and pezzi[-1][1] in ("", ";")
    return False


# ``head`` chiude la pipe appena ha finito, e pytest che sta ancora scrivendo esce
# 1 come se un test fosse fallito. Qui legge anche il resto, fino a 50 MB.
_HEAD = ("head() { local r=0; command head \"$@\" || r=$?; "
         "command head -c 50000000 >/dev/null; return $r; }; ")


def preludio(percorso: str, comando: str = "") -> str:
    """Le funzioni bash che annotano in ``percorso`` l'esito di ogni runner.

    Su una riga sola: i numeri di riga negli errori di bash restano quelli del
    comando. ``|| r=$?`` serve con ``set -e``, che altrimenti chiuderebbe la
    shell prima dell'annotazione.
    """
    annota = (
        "__hv() { local r=0 s; command \"$@\" || r=$?; printf -v s '\\037%s' \"$@\"; "
        f"printf '%s\\037%s%s\\036' \"$r\" \"$PWD\" \"$s\" >> {percorso}; return $r; }}; "
    )
    if re.search(r"\|\s*head\b", comando) and not re.search(r"\b(?:while|for|until)\b", comando):
        annota += _HEAD
    return annota + "".join(f'{n}() {{ __hv {n} "$@"; }}; ' for n in RUNNER)


def separa(stderr: str) -> tuple[str, list[dict[str, Any]]]:
    """Toglie dallo stderr le annotazioni e le restituisce lette."""
    indice = (stderr or "").rfind(MARCATORE)
    if indice < 0:
        return stderr, []
    esiti: list[dict[str, Any]] = []
    for voce in stderr[indice + len(MARCATORE):].split(_FINE):
        campi = voce.split(_CAMPO)
        if len(campi) < 3 or not campi[0].strip().isdigit():
            continue
        esiti.append({"comando": shlex.join(campi[2:])[:MAX_COMANDO],
                      "returncode": int(campi[0]), "cartella": campi[1]})
    return stderr[:indice].removesuffix("\n"), esiti


def verifiche(esiti: list[dict[str, Any]], *, pipefail: bool = False) -> list[dict[str, Any]]:
    """Fra i comandi annotati, quelli che misurano il progetto."""
    scelte = []
    for e in esiti:
        comando = str(e.get("comando") or "")
        pezzi = segmenti(comando)
        if pezzi is None or not any(_verifica(p) for p, _ in pezzi):
            continue
        if e.get("returncode") == 0 and not esito_attribuibile(comando, pipefail=pipefail):
            continue
        scelte.append(e)
    return scelte
