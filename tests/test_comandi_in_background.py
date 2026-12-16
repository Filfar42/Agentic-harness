"""Comandi lunghi in background con notifica (16/12/2026).

Con Qwen4 veloce un terzo del turno e' attesa di comandi. ``run_command`` oltre
``soglia_background_s`` lascia il comando in un thread; l'esito arriva come
``<notifica>`` al primo passo dopo la fine. Vedi ``core/strumenti/attesa.py``.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tests.test_agent_loop as fake
from tests.test_agent_loop import fake_ollama  # noqa: F401

from core import agent as agent_mod
from core.backend import GenParams, OllamaBackend
from core.process import ComandoAnnullato, run_bounded
from core.strumenti import attesa as attesa_mod
from core.tools import TOOLS_SCHEMA, ToolContext, dispatch

PY = sys.executable.replace("\\", "/")
LENTO = f'"{PY}" -c "import time; time.sleep(1.2); print(\'finito\')"'
LENTO_ROSSO = f'"{PY}" -c "import time; time.sleep(1.2); raise SystemExit(2)"'
VELOCE = f'"{PY}" -c "print(42)"'


def _ctx(tmp_path: Path, soglia: float = 0.3, **kw) -> ToolContext:
    return ToolContext(workspace=str(tmp_path), sandbox="host", timeout_s=30,
                       soglia_background_s=soglia, **kw)


def _run(ctx: ToolContext, command: str) -> dict:
    return json.loads(dispatch(ctx, "run_command", {"command": command}))


def _cmd(command: str) -> dict:
    return {"message": {"content": "", "tool_calls": [
        {"function": {"name": "run_command", "arguments": {"command": command}}}]}}


def _write(path: str, content: str) -> dict:
    return {"message": {"content": "", "tool_calls": [
        {"function": {"name": "write_file", "arguments": {"filepath": path, "content": content}}}]}}


def _testo(t: str) -> dict:
    return {"message": {"content": t}}


def _turno(url: str, ctx: ToolContext, ui: list, max_steps: int = 8) -> list:
    return list(agent_mod.run_turn(
        backend=OllamaBackend(url, timeout_s=20), params=GenParams(model="fake:latest"),
        tools_schema=TOOLS_SCHEMA, tool_ctx=ctx, ui_messages=ui,
        system_prompt="SYS", env_header=None, max_steps=max_steps,
    ))


def _notifiche(ui: list) -> list[dict]:
    return [m for m in ui if m.get("rete") == "notifica_comando"]


def _esito_notifica(m: dict) -> dict:
    corpo = m["content"].split("Esito:\n", 1)[1].rsplit("\n</notifica>", 1)[0]
    return json.loads(corpo)


# --- il tool ----------------------------------------------------------------


def test_spento_di_serie_il_comando_si_aspetta_come_prima(tmp_path):
    ctx = ToolContext(workspace=str(tmp_path), sandbox="host", timeout_s=30)
    assert ctx.soglia_background_s == 0
    esito = _run(ctx, LENTO)
    assert esito["esito"] == "ok" and "finito" in esito["stdout"]
    assert not attesa_mod.in_corso(ctx)


def test_un_comando_veloce_risponde_subito_anche_acceso(tmp_path):
    ctx = _ctx(tmp_path, soglia=5)
    esito = _run(ctx, VELOCE)
    assert esito["esito"] == "ok" and "42" in esito["stdout"]
    assert not attesa_mod.in_corso(ctx)


def test_un_comando_lungo_passa_in_background_e_poi_ha_l_esito_completo(tmp_path):
    ctx = _ctx(tmp_path)
    esito = _run(ctx, LENTO)
    assert esito["esito"] == "IN CORSO" and esito["id"] == "cmd-1"
    assert "notifica" in esito["next_step"]
    [c] = attesa_mod.in_corso(ctx)
    assert attesa_mod.aspetta(c, 10)
    [c] = attesa_mod.finiti(ctx)
    from core.tools import esito_comando_finito
    finale = json.loads(esito_comando_finito(ctx, c))
    assert finale["esito"] == "ok" and "finito" in finale["stdout"]
    assert finale["id"] == "cmd-1" and "da_rifare" not in finale


def test_lo_stesso_comando_rilanciato_aspetta_quello_in_corso(tmp_path):
    ctx = _ctx(tmp_path)
    (tmp_path / "conta.txt").write_text("", encoding="utf-8")
    comando = (f'"{PY}" -c "import time; open(\'conta.txt\',\'a\').write(\'x\'); '
               f'time.sleep(1.0)"')
    assert _run(ctx, comando)["esito"] == "IN CORSO"
    secondo = _run(ctx, comando)
    assert secondo["esito"] == "ok", secondo
    # un solo lancio, e nessuna notifica doppia in sospeso
    assert (tmp_path / "conta.txt").read_text(encoding="utf-8") == "x"
    assert not attesa_mod.in_corso(ctx)


def test_al_massimo_due_in_corso_poi_si_torna_in_primo_piano(tmp_path):
    ctx = _ctx(tmp_path)
    a = _run(ctx, LENTO)
    b = _run(ctx, LENTO.replace("finito", "finito2"))
    c = _run(ctx, LENTO.replace("finito", "finito3"))
    assert a["esito"] == b["esito"] == "IN CORSO"
    assert c["esito"] == "ok" and "finito3" in c["stdout"]
    attesa_mod.annulla_tutti(ctx)


def test_nei_sotto_turni_e_in_sola_lettura_niente_background(tmp_path):
    for kw in ({"readonly_request": True}, {"perimetro": ("a.py",)},
               {"filtro_comandi": lambda c: True}):
        ctx = _ctx(tmp_path, **kw)
        assert _run(ctx, LENTO)["esito"] == "ok", kw


def test_le_scritture_durante_il_comando_lo_rendono_da_rifare(tmp_path):
    ctx = _ctx(tmp_path)
    assert _run(ctx, LENTO)["esito"] == "IN CORSO"
    scritto = json.loads(dispatch(ctx, "write_file", {"filepath": "mod.py", "content": "x = 1\n"}))
    assert scritto.get("status") == "ok", scritto
    dispatch(ctx, "write_file", {"filepath": ".analisi/prova.py", "content": "y = 2\n"})
    [c] = attesa_mod.in_corso(ctx)
    attesa_mod.aspetta(c, 10)
    attesa_mod.finiti(ctx)
    from core.tools import esito_comando_finito
    finale = json.loads(esito_comando_finito(ctx, c))
    assert finale["da_rifare"] == ["mod.py"]  # il banco di prova non conta
    assert "Rilancia" in finale["next_step"]


def test_annullare_uccide_il_processo_sull_host(tmp_path):
    segno = tmp_path / "vivo.txt"
    comando = (f'"{PY}" -c "import time; time.sleep(1.5); '
               f'open(r\'{segno.as_posix()}\',\'w\').write(\'x\')"')
    inizio = time.monotonic()
    try:
        run_bounded(comando, shell=True, cwd=str(tmp_path), timeout=30,
                    annulla=lambda: time.monotonic() - inizio > 0.3)
    except ComandoAnnullato:
        pass
    else:  # pragma: no cover
        raise AssertionError("annulla non ha fermato il comando")
    time.sleep(1.8)
    assert not segno.exists()


# --- il ciclo ---------------------------------------------------------------


def test_il_modello_lavora_mentre_il_test_gira_e_riceve_la_notifica(fake_ollama, tmp_path):
    url, handler = fake_ollama
    fake.SCRIPT = [
        [_cmd(LENTO)],
        [_write("note.txt", "appunti")],     # lavoro indipendente intanto
        [_write("altro.txt", "ancora")],
        [_testo("Fatto: tutto.\nVerifica: verde.\nPoi: niente.")],
    ]
    # Il modello e' lento quanto basta perche' il comando finisca a meta' turno.
    handler.delay = 0.8
    ctx = _ctx(tmp_path)
    ui = [{"role": "user", "content": "lancia i test e intanto scrivi le note"}]
    eventi = _turno(url, ctx, ui)

    [primo] = [e for e in eventi if isinstance(e, agent_mod.ToolFinished)
               and e.name == "run_command" and not e.call_id.startswith("notifica-")]
    assert json.loads(primo.result)["esito"] == "IN CORSO"
    assert primo.ok, "IN CORSO non e' un fallimento"
    [notifica] = _notifiche(ui)
    assert _esito_notifica(notifica)["esito"] == "ok"
    # la notifica sta dopo i risultati dei tool, mai fra chiamata e risultato
    i = ui.index(notifica)
    assert ui[i - 1]["role"] == "tool"
    # e' arrivata mentre lavorava, non perche' l'harness ha dovuto aspettare
    assert ui[i + 1].get("tool_calls") is None and ui[i + 1]["role"] == "assistant"
    assert sum(1 for m in ui if m.get("role") == "assistant" and not m.get("tool_calls")) == 1
    assert any(isinstance(e, agent_mod.ToolFinished) and e.call_id == "notifica-cmd-1"
               for e in eventi)
    assert eventi[-1].reason == "completed"
    assert not attesa_mod.in_corso(ctx)


def test_chiudere_con_un_comando_in_corso_fa_aspettare(fake_ollama, tmp_path):
    url, _handler = fake_ollama
    fake.SCRIPT = [
        [_cmd(LENTO_ROSSO)],
        [_testo("Aspetto il test.")],          # vorrebbe chiudere
        [_testo("Il test e' rosso: exit 2. Mi fermo qui.")],
    ]
    ctx = _ctx(tmp_path)
    ui = [{"role": "user", "content": "lancia i test"}]
    eventi = _turno(url, ctx, ui, max_steps=3)

    [notifica] = _notifiche(ui)
    esito = _esito_notifica(notifica)
    assert esito["esito"] == "FALLITO" and esito["returncode"] == 2
    # la notifica arriva prima del passo che risponde al rosso
    risposte = [m for m in ui if m.get("role") == "assistant" and not m.get("tool_calls")]
    assert ui.index(notifica) > ui.index(risposte[0])
    # e il rosso entra nel registro delle verifiche come un comando normale
    assert ctx.red_command is not None
    assert any(isinstance(e, agent_mod.ToolStarted) and e.call_id == "notifica-cmd-1"
               for e in eventi)


def test_complete_del_piano_aspetta_il_verdetto(fake_ollama, tmp_path):
    url, _handler = fake_ollama
    piano = {"message": {"content": "", "tool_calls": [{"function": {
        "name": "manage_plan", "arguments": {"action": "set", "steps": ["Lancia i test"]}}}]}}
    chiudi = {"message": {"content": "", "tool_calls": [{"function": {
        "name": "manage_plan", "arguments": {"action": "complete", "step_id": 1,
                                             "note": "test verdi"}}}]}}
    fake.SCRIPT = [[piano], [_cmd(LENTO_ROSSO)], [chiudi], [_testo("Fatto.")]]
    ctx = _ctx(tmp_path)
    ui = [{"role": "user", "content": "lancia i test"}]
    _turno(url, ctx, ui, max_steps=4)

    esiti = [json.loads(m["content"]) for m in ui
             if m.get("role") == "tool" and m.get("name") == "manage_plan"]
    # il complete ha visto il rosso: non e' passato alla cieca
    assert "error" in esiti[-1], esiti[-1]


def test_un_verde_su_file_cambiati_non_vale_come_verifica(fake_ollama, tmp_path):
    url, handler = fake_ollama
    fake.SCRIPT = [
        [_cmd(LENTO)],
        [_write("mod.py", "x = 1\n")],
        [_testo("Fatto.")],
        [_testo("Fatto davvero.")],
    ]
    handler.delay = 0.1
    ctx = _ctx(tmp_path)
    ui = [{"role": "user", "content": "scrivi mod.py e lancia i test"}]
    _turno(url, ctx, ui, max_steps=4)
    [notifica] = _notifiche(ui)
    esito = _esito_notifica(notifica)
    assert esito["esito"] == "ok" and esito["da_rifare"] == ["mod.py"]


def test_la_fine_del_turno_annulla_i_comandi_rimasti(fake_ollama, tmp_path):
    url, _handler = fake_ollama
    segno = tmp_path / "vivo.txt"
    lunghissimo = (f'"{PY}" -c "import time; time.sleep(2); '
                   f'open(r\'{segno.as_posix()}\',\'w\').write(\'x\')"')
    fake.SCRIPT = [[_cmd(lunghissimo)]]
    ctx = _ctx(tmp_path)
    eventi = _turno(url, ctx, [{"role": "user", "content": "lancia"}], max_steps=1)
    assert isinstance(eventi[-1], agent_mod.TurnFinished)
    assert not attesa_mod.in_corso(ctx)
    time.sleep(2.3)
    assert not segno.exists(), "il comando e' sopravvissuto al turno"
