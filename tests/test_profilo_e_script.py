"""Il profilo "capace" e il tool ``script`` (15/12/2026).

Il profilo: le reti comportamentali che sui log di Qwen4 scattavano a vuoto si
spengono, quelle meccaniche restano. Il tool: un programma Python con i tool
come funzioni, eseguito sull'host in questi test (la sandbox Docker usa la
stessa strada con ``docker exec -i``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core import agent
from core.backend import StreamEvent
from core.ciclo import profilo as profilo_mod
from core.ciclo import ripresa
from core.config import DEFAULTS, GenParams
from core.strumenti import script as script_mod
from core.system_prompt import SYSTEM_PROMPT, SYSTEM_PROMPT_LEAN
from core.tools import (
    SCRIPT_TOOLS,
    TOOL_IMPLS,
    TOOL_NAMES,
    TOOLS_SCHEMA,
    ToolContext,
    dispatch,
)
from core.verifiche import RegistroVerifiche


# ---------------------------------------------------------------------------
# Profilo
# ---------------------------------------------------------------------------


def test_un_profilo_sconosciuto_e_il_guidato():
    assert profilo_mod.risolvi("boh") is profilo_mod.PROFILO_GUIDATO
    assert profilo_mod.risolvi(None) is profilo_mod.PROFILO_GUIDATO
    assert profilo_mod.risolvi(" Capace ") is profilo_mod.PROFILO_CAPACE
    assert DEFAULTS["profilo_agente"] == profilo_mod.GUIDATO


def test_il_capace_spegne_solo_le_reti_comportamentali():
    capace = profilo_mod.PROFILO_CAPACE
    assert capace.reti_spente == {"rete_spinta", "rete_senza_prova"}
    assert not capace.watchdog_pensiero and capace.solo_verifiche_vere
    assert profilo_mod.PROFILO_GUIDATO.reti_spente == frozenset()


def test_cosa_misura_il_progetto():
    si = ["pytest -q", "cd /work && timeout 60 python -m pytest test_scheduler.py -v",
          "ruff check .", "npm test", "python test_api.py", "./scripts/check.sh",
          "bash lint.sh", "python -m py_compile a.py"]
    no = ["pip install cadquery 2>&1 | tail -3", "python -c \"import cadquery\"",
          "python - <<'EOF'\nprint(1)\nEOF", "curl -sfL https://example.org -o x",
          "node build_viewer.js"]
    for comando in si:
        assert profilo_mod.misura_il_progetto(comando), comando
    for comando in no:
        assert not profilo_mod.misura_il_progetto(comando), comando


def _esito(comando: str, codice: int) -> str:
    return json.dumps({"command": comando, "returncode": codice})


def test_il_registro_filtrato_ignora_sonde_e_installazioni():
    registro = RegistroVerifiche(filtro=profilo_mod.misura_il_progetto)
    assert registro.record("run_command", _esito("pip install cadquery", 1)) is None
    assert registro.record("run_command", _esito("python -c 'import x'", 1)) is None
    assert registro.unresolved is None
    assert registro.record("run_command", _esito("pytest -q", 1)) is not None
    assert registro.unresolved[0] == "pytest -q"
    # Il registro di serie resta com'era: la sonda e' un rosso.
    di_serie = RegistroVerifiche()
    di_serie.record("run_command", _esito("python -c 'import x'", 1))
    assert di_serie.unresolved is not None


def test_la_frase_del_watchdog_e_nel_prompt_e_sparisce_senza_watchdog():
    """Se il prompt cambia e la frase non combacia piu', questo test lo dice:
    una frase che descrive l'harness deve restare vera."""
    for prompt in (SYSTEM_PROMPT, SYSTEM_PROMPT_LEAN):
        assert profilo_mod.FRASE_WATCHDOG in prompt
        senza = profilo_mod.prompt_per_watchdog(prompt, watchdog=False)
        assert "l'harness lo interrompe" not in senza
        assert "Decidi la mossa prima di arrivarci" not in senza
        assert profilo_mod.prompt_per_watchdog(prompt, watchdog=True) == prompt


# ---------------------------------------------------------------------------
# Profilo dentro run_turn
# ---------------------------------------------------------------------------


class ScriptBackend:
    def __init__(self, steps: list[list[StreamEvent]]) -> None:
        self.steps = iter(steps)
        self.requests: list[Any] = []

    def stream(self, messages: Any, tools: Any, params: Any, **_: Any):
        self.requests.append(messages)
        yield from next(self.steps, [StreamEvent("content", text="Terminato.")])


def _call(name: str, args: dict[str, Any], ident: str) -> StreamEvent:
    return StreamEvent("tool_call", tool_call={"id": ident, "name": name,
                                               "arguments": json.dumps(args)})


def _gira(tmp_path: Path, steps: list[list[StreamEvent]], richiesta: str, **opzioni: Any):
    backend = ScriptBackend(steps)
    messaggi = [{"role": "user", "content": richiesta}]
    ctx = opzioni.pop("tool_ctx", None) or ToolContext(workspace=str(tmp_path), sandbox="host")
    kwargs: dict[str, Any] = {
        "backend": backend, "params": GenParams(model="fake"),
        "tools_schema": [*TOOLS_SCHEMA, *SCRIPT_TOOLS],
        "tool_ctx": ctx, "ui_messages": messaggi, "system_prompt": "SYS", "env_header": None,
        "max_steps": 12, "require_plan": False, "compact_history": False,
        "auto_preview": False, 
    }
    kwargs.update(opzioni)
    eventi = list(agent.run_turn(**kwargs))
    return eventi, messaggi, backend


def _solleciti(messaggi: list[dict[str, Any]]) -> list[str]:
    return [m["content"] for m in messaggi
            if m.get("role") == "user" and m.get("hidden") and not m.get("kind")]


_SONDA = [
    [_call("run_command", {"command": "python -c \"import sys; sys.exit(1)\""}, "r1")],
    [StreamEvent("content", text="La libreria non c'e': ecco cosa ho trovato.")],
]


def test_guidato_una_sonda_fallita_e_un_rosso_da_riparare(tmp_path):
    _e, messaggi, _ = _gira(tmp_path, _SONDA, "controlla se c'e' la libreria x")
    assert any("e' fallito" in s for s in _solleciti(messaggi))


def test_capace_una_sonda_fallita_e_un_esito(tmp_path):
    eventi, messaggi, _ = _gira(tmp_path, _SONDA, "controlla se c'e' la libreria x",
                                profilo="capace")
    assert _solleciti(messaggi) == []
    assert eventi[-1].reason == "completed"


def test_capace_un_test_rosso_resta_un_rosso(tmp_path):
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert False\n", encoding="utf-8")
    passi = [
        [_call("run_command", {"command": "python test_a.py && exit 1"}, "r1")],
        [StreamEvent("content", text="Fatto.")],
    ]
    _e, messaggi, _ = _gira(tmp_path, passi, "fai passare test_a", profilo="capace")
    assert any("e' fallito" in s for s in _solleciti(messaggi))


def test_capace_niente_senza_prova(tmp_path):
    (tmp_path / "a.txt").write_text("x\n", encoding="utf-8")
    passi = [[StreamEvent("content", text="Fatto: ho aggiornato a.txt.")]]
    _e, guidato, _ = _gira(tmp_path, list(passi), "modifica a.txt mettendo y")
    _e, capace, _ = _gira(tmp_path, list(passi), "modifica a.txt mettendo y",
                          profilo="capace")
    assert any("nessuna scrittura" in s for s in _solleciti(guidato))
    assert not any("nessuna scrittura" in s for s in _solleciti(capace))


def test_l_avviso_di_rilettura_resta_solo_nel_guidato(tmp_path):
    (tmp_path / "a.py").write_text("".join(f"x{i} = {i}\n" for i in range(40)), encoding="utf-8")
    passi = [[_call("read_file", {"filepath": "a.py"}, f"r{i}")] for i in range(4)]
    passi.append([StreamEvent("content", text="Il file assegna quaranta costanti.")])
    _e, guidato, _ = _gira(tmp_path, list(passi), "che cosa fa a.py?")
    _e, capace, _ = _gira(tmp_path, list(passi), "che cosa fa a.py?", profilo="capace")
    forme = {"rilettura", "ripetizione"}
    assert any(m.get("rete") in forme for m in guidato)
    assert not any(m.get("rete") in forme for m in capace)


def test_anche_il_capace_non_chiude_su_un_passo_solo_annunciato(tmp_path):
    passi = [
        [StreamEvent("content", text="Specifica chiara. Ora scrivo `a.py`.")],
        [_call("write_file", {"filepath": "a.py", "content": "x = 1\n"}, "w1")],
        [StreamEvent("content", text="Fatto: creato a.py.")],
    ]
    _e, messaggi, _ = _gira(tmp_path, passi, "crea a.py", profilo="capace")
    assert any("Hai annunciato" in s for s in _solleciti(messaggi))
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == "x = 1\n"


# ---------------------------------------------------------------------------
# Tool script
# ---------------------------------------------------------------------------


def _ctx(tmp_path: Path, **kw: Any) -> ToolContext:
    return ToolContext(workspace=str(tmp_path), sandbox="host", **kw)


def _script(ctx: ToolContext, code: str) -> dict[str, Any]:
    return json.loads(dispatch(ctx, "script", {"code": code}))


def test_il_tool_e_registrato_ovunque():
    assert "script" in TOOL_IMPLS and "script" in TOOL_NAMES
    assert "script" in ripresa.CON_DIARIO and "script" in ripresa.CON_OMBRA


def test_cerca_e_sostituisce_su_molti_file_in_una_chiamata(tmp_path):
    for i in range(5):
        (tmp_path / f"m{i}.py").write_text(f"def f{i}():\n    return vecchio_nome()\n",
                                           encoding="utf-8")
    (tmp_path / "altro.txt").write_text("vecchio_nome\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _script(ctx, (
        "toccati = []\n"
        "for f, n, riga in search(r'vecchio_nome', glob='*.py'):\n"
        "    edit(f, 'vecchio_nome', 'nuovo_nome')\n"
        "    toccati.append(f)\n"
        "print(len(toccati), 'file')\n"
    ))
    assert esito["esito"] == "ok", esito
    assert esito["stdout"].strip() == "5 file"
    assert script_mod.MARCATORE not in esito["stdout"]
    assert sorted(f["filepath"] for f in esito["file_scritti"]) == [f"m{i}.py" for i in range(5)]
    assert "nuovo_nome" in (tmp_path / "m3.py").read_text(encoding="utf-8")
    assert (tmp_path / "altro.txt").read_text(encoding="utf-8") == "vecchio_nome\n"
    # L'harness sa cosa e' successo, come dopo un edit_file.
    assert {f"m{i}.py" for i in range(5)} <= ctx.known_files
    assert {f"m{i}.py" for i in range(5)} <= ctx.touched_files


def test_non_riscrive_un_file_mai_letto(tmp_path):
    (tmp_path / "a.txt").write_text("originale\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _script(ctx, "write('a.txt', 'sovrascritto')\n")
    assert esito["esito"] == "FALLITO"
    assert "non l'hai letto" in esito["stderr"]
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "originale\n"
    # Letto nello script, si puo'.
    esito = _script(ctx, "read('a.txt')\nwrite('a.txt', 'nuovo')\n")
    assert esito["esito"] == "ok", esito
    # Letto prima dall'harness (known_files), anche.
    ctx.known_files.add("b.txt")
    (tmp_path / "b.txt").write_text("b\n", encoding="utf-8")
    assert _script(ctx, "write('b.txt', 'B')\n")["esito"] == "ok"


def test_non_esce_dal_workspace(tmp_path):
    dentro = tmp_path / "ws"
    dentro.mkdir()
    (tmp_path / "fuori.txt").write_text("segreto\n", encoding="utf-8")
    esito = _script(_ctx(dentro), "print(read('../fuori.txt'))\n")
    assert esito["esito"] == "FALLITO"
    assert "fuori dal workspace" in esito["stderr"]
    assert "segreto" not in esito["stdout"]


def test_edit_pretende_il_conteggio_esatto(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\nx = 1\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _script(ctx, "edit('a.py', 'x = 1', 'x = 2')\n")
    assert esito["esito"] == "FALLITO" and "compare 2 volte" in esito["stderr"]
    assert _script(ctx, "print(edit('a.py', 'x = 1', 'x = 2', count=None))\n")["stdout"].strip() == "2"


def test_sola_lettura_scrive_solo_nel_banco_di_prova(tmp_path):
    ctx = _ctx(tmp_path, readonly_request=True)
    esito = _script(ctx, "write('nuovo.txt', 'x')\n")
    assert esito["esito"] == "FALLITO" and "sola lettura" in esito["stderr"]
    assert not (tmp_path / "nuovo.txt").exists()
    assert _script(ctx, "write('.analisi/prova.txt', 'x')\n")["esito"] == "ok"


def test_i_file_scritti_prima_dell_errore_restano_detti(tmp_path):
    esito = _script(_ctx(tmp_path), "write('uno.txt', '1')\nraise RuntimeError('boom')\n")
    assert esito["esito"] == "FALLITO"
    assert [f["filepath"] for f in esito["file_scritti"]] == ["uno.txt"]
    assert "boom" in esito["stderr"] and "<script>" in esito["stderr"]


def test_run_esegue_e_non_solleva(tmp_path):
    esito = _script(_ctx(tmp_path), (
        "e = run('python -c \"import sys; print(42); sys.exit(3)\"')\n"
        "print(e.rc, e.out.strip())\n"
    ))
    assert esito["stdout"].strip() == "3 42"


def test_simboli_nuovi_per_la_copertura(tmp_path):
    (tmp_path / "m.py").write_text("def vecchia():\n    pass\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    _script(ctx, "edit('m.py', 'def vecchia():', 'def nuova():\\n    pass\\n\\ndef vecchia():')\n")
    assert "nuova" in ctx.new_symbols and "vecchia" not in ctx.new_symbols


def test_il_guard_rail_vale_sul_testo_del_programma(tmp_path):
    esito = json.loads(dispatch(_ctx(tmp_path), "script",
                                {"code": "import shutil\nshutil.rmtree('..')\n"}))
    assert "error" in esito


def test_separa_senza_marcatore_dice_effetti_sconosciuti():
    testo, effetti = script_mod.separa("ciao\n")
    assert testo == "ciao\n" and not effetti.noti


def test_script_dentro_il_turno_conta_come_progresso_e_scrittura(tmp_path):
    passi = [
        [_call("script", {"code": "write('a.txt', 'ciao')\nprint('scritto')"}, "s1")],
        [StreamEvent("content", text="Fatto: creato a.txt.")],
    ]
    eventi, messaggi, _ = _gira(tmp_path, passi, "crea a.txt con ciao", profilo="guidato")
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "ciao"
    assert eventi[-1].reason == "completed"
    # niente "senza prova": lo script ha scritto
    assert not any("nessuna scrittura" in s for s in _solleciti(messaggi))
    # e il diario ha l'intento, come per run_command
    assert any(m.get("role") == "intento" and m.get("tool_call_id") == "s1" for m in messaggi)


def test_nella_sandbox_il_programma_passa_sullo_stdin(tmp_path, monkeypatch):
    """Con Docker: ``docker exec -i ... python3 -``, il programma sullo stdin."""
    from core import sandbox as sandbox_mod

    chiamate: list[tuple[list[str], str | None]] = []

    def finto_run_docker(args, timeout=0, input_text=None):
        import subprocess

        chiamate.append((list(args), input_text))
        return subprocess.CompletedProcess(
            args, 0, "fatto\n" + script_mod.MARCATORE + '{"scritti": {}, "letti": []}\n', "")

    monkeypatch.setattr(sandbox_mod, "ensure_container", lambda *a, **k: "c")
    monkeypatch.setattr(sandbox_mod, "_run_docker", finto_run_docker)
    ctx = ToolContext(workspace=str(tmp_path), sandbox="docker")
    esito = json.loads(dispatch(ctx, "script", {"code": "print('fatto')"}))
    assert esito["esito"] == "ok" and esito["stdout"].strip() == "fatto"
    args, stdin = chiamate[-1]
    assert args[:2] == ["exec", "-i"]
    assert "python3 -" in args[-1]
    assert stdin is not None and "print('fatto')" in stdin and "def edit(" in stdin


def test_il_server_offre_script(monkeypatch):
    from server.stato import AppState

    stato = AppState.__new__(AppState)
    stato.settings = {**DEFAULTS, "sculta_enabled": False, "progetti": []}
    monkeypatch.setattr(AppState, "thinking_enabled", lambda self: True)
    nomi = {t["function"]["name"] for t in stato.tools_schema()}
    assert "script" in nomi


def test_scritture_senza_libreria_si_vedono_dal_disco(tmp_path):
    """15/12/2026: una rinomina con pathlib.write_text dava file_scritti vuoto."""
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "via.txt").write_text("ciao", encoding="utf-8")
    ctx = _ctx(tmp_path)
    esito = _script(ctx, (
        "import pathlib, os\n"
        "pathlib.Path('a.py').write_text('x = 2\\n')\n"
        "os.remove('via.txt')\n"
        "write('b.py', 'y = 1\\n')\n"
    ))
    assert [f["filepath"] for f in esito["file_scritti"]] == ["b.py", "a.py"]
    assert esito["scritti_senza_libreria"] == ["a.py"]
    assert esito["file_cancellati"] == ["via.txt"]
    assert "a.py" in ctx.touched_files
