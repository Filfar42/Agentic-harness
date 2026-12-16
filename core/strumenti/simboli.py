"""Indice dei simboli: dov'e' definito, chi lo usa, cosa c'e' in un file.

Nei log di Qwen4 (06-15/12/2026) la domanda "dove sta ``X``" costava un
``search_files`` con una regex scritta a mano, poi un ``read_file`` per
distinguere la definizione dalle chiamate, a volte due giri. Qui la risposta e'
strutturale: per Python con ``ast`` (classi, funzioni, metodi, assegnazioni
di modulo), per JS/TS con espressioni regolari sulle forme comuni
(``function``, ``class``, ``const/let/var X =``, metodi di classe).

L'indice si ricalcola per file quando cambia ``mtime``: un progetto di qualche
migliaio di file si indicizza una volta, poi costa uno ``stat`` per file.
"""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass
from pathlib import Path

ESTENSIONI_PY = (".py",)
ESTENSIONI_JS = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx")
MAX_FILE = 4000
MAX_BYTES_FILE = 1_000_000
MAX_RISULTATI = 60


@dataclass(frozen=True)
class Simbolo:
    nome: str
    tipo: str  # class | def | method | var
    file: str
    riga: int
    contenitore: str = ""

    def come_dict(self) -> dict[str, object]:
        d: dict[str, object] = {"nome": self.nome, "tipo": self.tipo,
                                "file": self.file, "riga": self.riga}
        if self.contenitore:
            d["in"] = self.contenitore
        return d


_CACHE: dict[str, tuple[float, list[Simbolo]]] = {}


def _simboli_py(rel: str, testo: str) -> list[Simbolo]:
    try:
        albero = ast.parse(testo)
    except (SyntaxError, ValueError):
        return []
    out: list[Simbolo] = []

    def visita(nodi: list[ast.stmt], dentro: str) -> None:
        for n in nodi:
            if isinstance(n, ast.ClassDef):
                out.append(Simbolo(n.name, "class", rel, n.lineno, dentro))
                visita(n.body, n.name)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(Simbolo(n.name, "method" if dentro else "def", rel, n.lineno, dentro))
            elif not dentro and isinstance(n, (ast.Assign, ast.AnnAssign)):
                bersagli = n.targets if isinstance(n, ast.Assign) else [n.target]
                for b in bersagli:
                    if isinstance(b, ast.Name):
                        out.append(Simbolo(b.id, "var", rel, n.lineno))

    visita(albero.body, "")
    return out


_JS = [
    (re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)"), "def"),
    (re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"), "class"),
    (re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*[:=]"), "var"),
    (re.compile(r"^\s*(?:export\s+)?(?:interface|type|enum)\s+([A-Za-z_$][\w$]*)"), "class"),
]
_METODO_JS = re.compile(
    r"^\s+(?:public\s+|private\s+|protected\s+|static\s+|async\s+|get\s+|set\s+)*"
    r"([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*(?::\s*[^{]+)?\{")
_PAROLE_JS = {"if", "for", "while", "switch", "catch", "return", "function", "constructor"}


def _simboli_js(rel: str, testo: str) -> list[Simbolo]:
    out: list[Simbolo] = []
    classe = ""
    for i, riga in enumerate(testo.splitlines(), 1):
        for rx, tipo in _JS:
            m = rx.match(riga)
            if m:
                out.append(Simbolo(m.group(1), tipo, rel, i))
                if tipo == "class" and "class" in riga:
                    classe = m.group(1)
                break
        else:
            m = _METODO_JS.match(riga)
            if m and classe and m.group(1) not in _PAROLE_JS:
                out.append(Simbolo(m.group(1), "method", rel, i, classe))
    return out


def _file_di_codice(base: Path, sotto: str = "") -> list[Path]:
    from ..tools import _da_saltare

    radice = (base / sotto) if sotto else base
    if radice.is_file():
        return [radice]
    trovati: list[Path] = []
    for cartella, dirs, files in os.walk(radice):
        dirs[:] = sorted(d for d in dirs if not _da_saltare(d))
        for f in sorted(files):
            if f.endswith(ESTENSIONI_PY + ESTENSIONI_JS) and not _da_saltare(f):
                trovati.append(Path(cartella) / f)
                if len(trovati) >= MAX_FILE:
                    return trovati
    return trovati


def simboli_del_file(base: Path, percorso: Path) -> list[Simbolo]:
    try:
        st = percorso.stat()
    except OSError:
        return []
    chiave = str(percorso)
    vecchio = _CACHE.get(chiave)
    if vecchio and vecchio[0] == st.st_mtime:
        return vecchio[1]
    if st.st_size > MAX_BYTES_FILE:
        return []
    try:
        testo = percorso.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = percorso.relative_to(base).as_posix()
    trovati = _simboli_py(rel, testo) if rel.endswith(ESTENSIONI_PY) else _simboli_js(rel, testo)
    _CACHE[chiave] = (st.st_mtime, trovati)
    return trovati


def definizioni(base: Path, nome: str, sotto: str = "") -> list[Simbolo]:
    """Dove ``nome`` e' definito. ``Classe.metodo`` restringe al contenitore."""
    contenitore, _, semplice = nome.rpartition(".")
    out = []
    for f in _file_di_codice(base, sotto):
        for s in simboli_del_file(base, f):
            if s.nome == semplice and (not contenitore or s.contenitore == contenitore):
                out.append(s)
                if len(out) >= MAX_RISULTATI:
                    return out
    return out


def usi(base: Path, nome: str, sotto: str = "") -> tuple[list[dict[str, object]], bool]:
    """Le righe che nominano ``nome`` come parola intera, escluse le definizioni."""
    semplice = nome.rpartition(".")[2]
    rx = re.compile(rf"(?<![\w$]){re.escape(semplice)}(?![\w$])")
    defs = {(s.file, s.riga) for s in definizioni(base, nome, sotto)}
    out: list[dict[str, object]] = []
    for f in _file_di_codice(base, sotto):
        rel = f.relative_to(base).as_posix()
        try:
            righe = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, riga in enumerate(righe, 1):
            if rx.search(riga) and (rel, i) not in defs:
                out.append({"file": rel, "riga": i, "testo": riga.strip()[:160]})
                if len(out) >= MAX_RISULTATI:
                    return out, True
    return out, False
