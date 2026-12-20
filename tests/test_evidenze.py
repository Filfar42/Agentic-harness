"""Regressioni osservate nella sessione presenze."""

import json
from dataclasses import replace

from core import agent, compaction, tools
from core.config import Budgets
from core.context import compact_result
from core.evidenze import mostra_registro, registro_tool
from core.textutils import estimate_tokens
from tests.test_compaction_state import _compatta, _continua, _ultimo
from tests.test_compattazione import FintoBackend, cronologia


def evento(nome, **payload):
    return {"role": "tool", "name": nome, "content": json.dumps(payload)}


def prova():
    return evento(
        "run_command",
        command="python -m pytest -q | tail -20; git status",
        returncode=128,
        stdout="21 passed in 0.21s\n" + "x" * 1500,
        stderr="fatal: not a git repository",
    )


def test_prova_composta_non_confonde_test_e_git():
    m = prova()
    for testo in (compaction.trascrizione([m]), mostra_registro(registro_tool([], [m], 32768), [])):
        assert "21 passed" in testo and "128" in testo and "not a git repository" in testo


def test_chiusura_selettiva_con_id_e_motivazione(tmp_path):
    msgs = cronologia(14)
    be = FintoBackend("APERTO:\n- correggere cinque errori\n- verificare il mese")
    assert _compatta(msgs, be, tmp_path)
    _continua(msgs, 14)
    be.testo = "CHIUSI:\n- [A1] 11 passed\n- [A2]\n- [A99] inesistente\nIPOTESI: sembra lento"
    assert _compatta(msgs, be, tmp_path)
    assert "[A1] correggere cinque errori" in be.chiamate[-1][0][1]["content"]
    assert _ultimo(msgs)["active_state"] == "APERTO:\n- verificare il mese"


def test_api_invalida_subito_senza_mutare_checkpoint():
    batch = evento(
        "read_files",
        files=[
            {"filepath": p, "range": "3-4", "content": "def f():\n    pass"}
            for p in ("a.py", "b.py")
        ],
    )
    registro = registro_tool([], [batch, prova()], 32768)
    msgs = [{"role": "summary", "content": "resoconto", "evidenze": registro}]

    def vista():
        return next(
            m["content"]
            for m in agent.build_api_messages(msgs, system_prompt="sys", env_header=None)
            if "resoconto" in m["content"]
        )

    assert "21 passed" in vista() and "def f()" in vista()
    msgs.append(evento("edit_files", files=[{"filepath": "a.py", "sha256": "abc"}]))
    assert "a.py" not in vista() and "b.py" in vista() and "21 passed" not in vista()
    assert len(registro) == 3
    assert not mostra_registro(registro, [evento("run_command", command="sed -i s/a/b/ a.py")])
    assert not mostra_registro(
        registro, [{"role": "user", "hidden": True, "content": "<aggiornamento_workspace>"}]
    )
    assert "21 passed" in mostra_registro(registro, [evento("run_command", command="cat b.py")])


def test_batch_leggibile_anche_prima_del_checkpoint():
    m = evento(
        "read_files",
        files=[{"filepath": "a.py", "range": "1-100", "content": "def f():\n" + "x\n" * 99}],
    )
    assert "a.py" in compaction.trascrizione([m])
    breve = compact_result(m["content"], full=False, budgets=Budgets())
    assert "a.py" in breve and "def f()" in breve and "1-100" in breve


def test_budget_anche_con_molte_letture():
    eventi = [prova()] + [
        evento("read_file", filepath=f"{i}.py", content="abc\n" * 100) for i in range(120)
    ]
    for finestra in (8192, 32768, 128000):
        testo = mostra_registro(registro_tool([], eventi, finestra), [])
        assert estimate_tokens(testo) <= min(2200, finestra // 14)
        assert "21 passed" in testo and "119.py" in testo


def test_cache_solo_per_file_integrale(tmp_path):
    (tmp_path / "a.py").write_text("abc\n" * 1000, encoding="utf-8")
    ctx = tools.ToolContext(workspace=str(tmp_path))
    tools.tool_read_file(ctx, "a.py", 1, 3)
    ctx.budgets = replace(ctx.budgets, read_file_max_chars=100)
    assert json.loads(tools.tool_read_file(ctx, "a.py"))["truncated"]
    ctx.budgets = replace(ctx.budgets, read_file_max_chars=5000)
    assert len(json.loads(tools.tool_read_file(ctx, "a.py"))["content"]) == 4000
    assert json.loads(tools.tool_read_file(ctx, "a.py"))["status"] == "invariato"


def test_id_ricopiati_non_si_accumulano():
    s = "APERTO:\n- Aggiungere i test\n- Correggere i fallimenti"
    nuovo = "APERTO:\n- [A1] Aggiungere i test\nCHIUSI:\n- [A2] 11 passed"
    assert compaction.stato_attivo(s, nuovo) == "APERTO:\n- Aggiungere i test"


def test_contatori_presenze_distinguono_modifiche_e_sovrapposizioni():
    from scripts.misure_presenze import misure

    a = evento("read_file", filepath="a", range="1-3", content="a\nb\nc")
    b = evento("read_file", filepath="a", range="2-3", content="b\nc")
    c = evento("read_file", filepath="a", range="2-3", content="b\nd")
    cmd = evento("run_command", command="pytest -q | tail -20")
    cmd2 = evento("run_command", command="pytest -q | tail -10")
    edit = dict(evento("edit_file", filepath="a"), ok=True)
    stats = misure([a, b, c, cmd, cmd2, cmd, edit, cmd])
    assert stats["riletture"] == 1
    assert stats["comandi_identici"] == 1
    assert stats["pytest_ripetuti"] == 2


def test_letture_shell_e_pipe_nel_pattern():
    from core.ciclo.avanzamento import Avanzamento, Chiamata, comando_muto
    from scripts.misure_presenze import letture_shell

    cmd = "cat a.py; grep -n '^(a|b);' b.py; sed -n '1,30p' c.py"
    assert comando_muto(cmd)
    assert not comando_muto(cmd + " && python -m pytest")
    assert not comando_muto("cat a.py\npython -m pytest")
    assert not comando_muto("cat a.py & python -m pytest")
    assert comando_muto("cat a.py 2>&1 | head")
    assert list(letture_shell(cmd)) == [("a.py", "intero"), ("c.py", "1,30p")]
    a = Avanzamento()
    for i in range(1, 7):
        a.registra_passo(i, [Chiamata("run_command", {"command": cmd}, True, {"esito": "ok"})])
    assert a.da_riorientare and a.sole_letture == 6
    a.registra_passo(7, [Chiamata("run_command", {"command": "pytest"}, True, {"esito": "ok"})])
    assert not a.sole_letture


def test_secondo_esito_e_revisore_superano_il_checkpoint():
    registro = registro_tool([], [prova()], 32768)
    assert not mostra_registro(registro, [prova()])
    assert not mostra_registro(
        registro, [{"role": "user", "hidden": True, "workspace_changed": True}]
    )


def test_modifica_a_parita_di_timestamp_e_dimensione(tmp_path):
    import os
    from core.strumenti.istantanea import cambiati, fotografa

    p = tmp_path / "piccolo.py"
    p.write_text("x = 1", encoding="utf-8")
    prima = fotografa(tmp_path)
    tempo = p.stat().st_mtime_ns
    p.write_text("x = 2", encoding="utf-8")
    os.utime(p, ns=(tempo, tempo))
    assert cambiati(prima, fotografa(tmp_path)) == ["piccolo.py"]


def test_scrittura_storica_supera_invalidazione_senza_promettere_contenuto():
    from core.evidenze import nota_scritture

    scrittura = evento("edit_files", files=[{"filepath": "calcolo.py", "sha256": "abc"}])
    registro = registro_tool([], [scrittura, prova()], 32768)
    assert "abc" in mostra_registro(registro, [])
    registro = registro_tool(registro, [evento("run_command", command="python genera.py")], 32768)
    assert "calcolo.py" in nota_scritture(registro)
    assert "abc" not in mostra_registro(registro, [])
    assert "21 passed" not in mostra_registro(registro, [])
    assert not nota_scritture(registro_tool([], [dict(scrittura, ok=False)], 32768))
