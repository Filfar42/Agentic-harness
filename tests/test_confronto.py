"""Il confronto col programma vero, con i casi generati dall'harness (28/12/2026)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from core import agent, sandbox
from core.backend import StreamEvent
from core.ciclo import confronto
from core.ciclo.regole import Riferimento
from core.config import DEFAULTS, GenParams
from core.tools import SCRIPT_TOOLS, TOOLS_SCHEMA, ToolContext

RICHIESTA = (
    "Completa `testi.py`. `piega(testo, **opzioni)` e `riempi(testo, **opzioni)` danno lo stesso "
    "risultato di `textwrap.wrap` e `textwrap.fill`. Opzioni: `width`, `drop_whitespace`, "
    "`break_long_words`. " + "Il risultato deve essere identico a quello di textwrap. " * 8)
RIF = Riferimento("modulo", "textwrap")
# ``riempi`` ignora ``break_long_words``: la convinzione sbagliata dell'autore.
SBAGLIATO = ("import textwrap as t\n\n\ndef piega(testo, **o):\n    return t.wrap(testo, **o)\n\n\n"
             "def riempi(testo, **o):\n    o.pop('break_long_words', None)\n    return t.fill(testo, **o)\n")
GIUSTO = SBAGLIATO.replace("    o.pop('break_long_words', None)\n", "")

COMPLETO = '''```python
import textwrap
import testi

def genera(rng):
    f = rng.choice(["piega", "riempi"])
    o = {"width": rng.randrange(1, 9)}
    if rng.random() < .5:
        o["drop_whitespace"] = rng.random() < .5
    if rng.random() < .5:
        o["break_long_words"] = rng.random() < .5
    return f, "".join(rng.choice("ab ") for _ in range(rng.randrange(20))), o

def mio(x):
    return getattr(testi, x[0])(x[1], **x[2])

def vero(x):
    return {"piega": textwrap.wrap, "riempi": textwrap.fill}[x[0]](x[1], **x[2])
```'''
CIECO = COMPLETO.replace('if rng.random() < .5:\n        o["break', 'if f == "piega":\n        o["break')


class Backend:
    def __init__(self, passi: Any = (), servizio: Any = ()) -> None:
        self.passi, self.servizio, self.domande = iter(passi), iter(servizio), []

    def stream(self, messages: Any, tools: Any, params: Any, **_: Any):
        if not tools:
            self.domande.append(messages[-1]["content"])
            yield StreamEvent("content", text=next(self.servizio, ""))
            return
        yield from next(self.passi, [StreamEvent("content", text="Terminato.")])


def _attrezzi(base: Path) -> dict[str, Any]:
    def scrivi(testo: str) -> None:
        (base / ".analisi").mkdir(exist_ok=True)
        (base / confronto.FILE).write_text(testo, encoding="utf-8")

    def esegui(argomenti: str) -> tuple[int, str]:
        r = subprocess.run([sys.executable, confronto.FILE, *argomenti.split()], cwd=base,
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + "\n" + r.stderr

    return {"scrivi": scrivi, "esegui": esegui}


def _prepara(base: Path, codice: str, risposte: list[str]):
    (base / "testi.py").write_text(codice, encoding="utf-8")
    b, attrezzi = Backend(servizio=risposte), _attrezzi(base)
    c = confronto.prepara(RICHIESTA, RIF, {"testi.py": codice}, backend=b,
                          params=GenParams(model="finto"), **attrezzi)
    return c, b, attrezzi


def test_gli_elementi_vengono_dalla_richiesta():
    funzioni = confronto.funzioni_consegnate({"testi.py": SBAGLIATO}, RICHIESTA)
    assert funzioni == ["piega", "riempi"]
    # Ne' i parametri (``testo``, ``opzioni``) ne' il riferimento ne' i nomi di file.
    assert confronto.elementi(RICHIESTA, funzioni, RIF) == [
        "piega", "riempi", "width", "drop_whitespace", "break_long_words"]


def test_un_opzione_lasciata_fuori_si_vede_e_si_richiede(tmp_path):
    c, b, attrezzi = _prepara(tmp_path, SBAGLIATO, [CIECO, COMPLETO])
    assert "riempi con break_long_words" in b.domande[1]
    assert c is not None and c.mancano == []
    esito = confronto.gioca(c, **attrezzi)
    assert esito["diversi"] and all("'riempi'" in e["ingresso"] for e in esito["esempi"])
    assert "break_long_words" in esito["ricorrenti"]
    nota = confronto.nota(c, esito)
    assert "atteso" not in nota and "textwrap: " in nota and "tuo codice: " in nota


def test_il_codice_giusto_non_ha_differenze(tmp_path):
    c, b, attrezzi = _prepara(tmp_path, GIUSTO, [COMPLETO])
    assert len(b.domande) == 1
    assert confronto.gioca(c, **attrezzi)["diversi"] == 0


@pytest.mark.parametrize("risposta,motivo", [
    ("```python\ndef genera(rng):\n    return 1\n```", "Mancano le funzioni mio, vero"),
    ("```python\ndef genera(rng:\n```", "Non e' Python valido"),
    (COMPLETO.replace("import textwrap\n", ""), "Non usa sia textwrap"),
    (COMPLETO.replace('o = {"width": ', 'o = {"boh": '), "da' un risultato solo su 0"),
])
def test_un_confronto_inutilizzabile_non_arriva_al_modello(tmp_path, risposta, motivo):
    c, b, _ = _prepara(tmp_path, GIUSTO, [risposta] * 3)
    assert c is None and len(b.domande) == 3 and motivo in b.domande[1]


def test_due_risposte_vuote_chiudono_senza_il_terzo_tentativo(tmp_path):
    c, b, _ = _prepara(tmp_path, GIUSTO, ["", ""])
    assert c is None and len(b.domande) == 2 and "Ragiona poco" in b.domande[1]
    # Dopo una sola risposta vuota si riparte e il confronto si fa.
    c, b, _ = _prepara(tmp_path, GIUSTO, ["", COMPLETO])
    assert c is not None and len(b.domande) == 2


def test_quello_che_la_richiesta_non_nomina_non_e_una_differenza(tmp_path):
    # ``textwrap`` accetta ``tabsize`` e la richiesta non ne parla: il codice puo' rifiutarla.
    rifiuta = GIUSTO.replace("    return t.", "    if 'tabsize' in o:\n        raise ValueError\n    return t.")
    altro = COMPLETO.replace("    return f, ", """    if rng.random() < .3:
        o["tabsize"] = 4
    if rng.random() < .1:
        return f, b"ab", o
    return f, """)
    c, _, attrezzi = _prepara(tmp_path, rifiuta, [altro])
    esito = confronto.gioca(c, **attrezzi)
    assert esito["diversi"] == 0 and set(esito["scartati"]) == {"opzione tabsize", "tipo bytes"}


def test_un_crollo_non_vale_come_rifiuto(tmp_path):
    # ``textwrap`` rifiuta width=0 con ValueError; un IndexError e' un difetto.
    zero = COMPLETO.replace("randrange(1, 9)", "randrange(0, 9)")
    crolla = GIUSTO.replace("    return t.wrap", "    if o['width'] == 0:\n        [][0]\n    return t.wrap")
    c, _, attrezzi = _prepara(tmp_path, crolla, [zero])
    esempi = confronto.gioca(c, **attrezzi)["esempi"]
    assert esempi and all("IndexError" in e["avuto"] for e in esempi)


# --- nel turno --------------------------------------------------------------


def _call(name: str, ident: str, **args: Any) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": name, "arguments": json.dumps(args)})


def _gira(tmp_path, monkeypatch, backend, **altro: Any):
    def run(comando: str, workspace: Any, **_: Any) -> sandbox.CommandResult:
        r = subprocess.run(comando.replace("python3", f'"{sys.executable}"', 1), cwd=workspace, shell=True,
                           capture_output=True, text=True, timeout=120)
        return sandbox.CommandResult(r.returncode, r.stdout, r.stderr)

    monkeypatch.setattr(sandbox, "run", run)
    messaggi = [{"role": "user", "content": RICHIESTA}]
    eventi = list(agent.run_turn(**{
        "backend": backend, "params": GenParams(model="finto"), "tools_schema": [*TOOLS_SCHEMA, *SCRIPT_TOOLS],
        "tool_ctx": ToolContext(workspace=str(tmp_path), sandbox="docker"), "ui_messages": messaggi,
        "system_prompt": "SYS", "env_header": None, "max_steps": 12, "require_plan": False,
        "compact_history": False, "auto_preview": False, "estratto_pensiero": False, "revisore": False,
        "libreria_attiva": False, "profilo": "capace", "confronto_automatico": True, **altro}))
    return eventi, messaggi


def _passi() -> list[list[StreamEvent]]:
    prova = ("from testi import piega, riempi\n\n\ndef test_piega():\n    assert piega('a b', width=1) == ['a', 'b']\n"
             "\n\ndef test_riempi():\n    assert riempi('a b', width=1) == 'a\\nb'\n")
    pytest_ = "python3 -m pytest -q test_testi.py"
    return [
        [_call("write_file", "1", filepath="testi.py", content=SBAGLIATO),
         _call("write_file", "2", filepath="test_testi.py", content=prova)],
        [_call("run_command", "3", command=pytest_)],
        [StreamEvent("content", text="Fatto.")],
        [_call("write_file", "4", filepath="testi.py", content=GIUSTO)],
        [_call("run_command", "5", command=pytest_)],
        [StreamEvent("content", text="Corretto.")],
    ]


def test_nel_turno_le_differenze_tornano_al_modello_finche_ci_sono(tmp_path, monkeypatch):
    b = Backend(_passi(), ['{"tipo": "modulo", "nome": "textwrap"}', COMPLETO])
    eventi, messaggi = _gira(tmp_path, monkeypatch, b)
    note = [m["content"] for m in messaggi if m.get("rete") == "confronto"]
    assert len(note) == 1 and "break_long_words" in note[0]
    assert eventi[-1].reason == "completed" and "Corretto." in messaggi[-1]["content"]
    # Il confronto si scrive una volta sola, e il file consegnato non lo tocca nessuno.
    assert len(b.domande) == 2
    assert (tmp_path / "testi.py").read_text(encoding="utf-8") == GIUSTO


@pytest.mark.parametrize("altro", [{"confronto_automatico": False}, {"profilo": "guidato"}])
def test_spento_non_costa_niente(tmp_path, monkeypatch, altro):
    assert DEFAULTS["confronto_automatico"] is False
    b = Backend(_passi())
    _, messaggi = _gira(tmp_path, monkeypatch, b, **altro)
    assert not b.domande and not (tmp_path / confronto.FILE).exists()
    assert not any(m.get("rete") == "confronto" for m in messaggi)
