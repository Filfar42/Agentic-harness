"""Le corse gemelle di scripts/prova_watchdog.py (docs/esperimenti/WATCHDOG.md)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "compiti_difficili")]
import prova_watchdog as prova


def chiama(nome, passo=1, **args):
    return {"role": "assistant", "content": "", "think": {"passo": passo}, "tool_calls": [{"function": {"name": nome, "arguments": json.dumps(args)}}]}


def registra(d: Path, messaggi, copie):
    d.mkdir(parents=True)
    (d / "messaggi.json").write_text(json.dumps(messaggi), encoding="utf-8")
    for nome, testo in copie.items():
        (d / "copie" / nome).mkdir(parents=True)
        (d / "copie" / nome / "cassa.py").write_text(testo, encoding="utf-8")


def campagna(tmp_path):
    nota = {"role": "user", "content": "rileggi", "hidden": True, "rete": "rilettura"}
    primo = [{"role": "user", "content": "Completa"}, chiama("write_file", filepath="cassa.py", content="uno"),
             {"role": "tool", "content": "{}"}, nota, {"role": "assistant", "content": "Fatto"}]
    registra(tmp_path / "conferma" / "1-1_cassa.oggi", primo, {"001_passo1": "uno"})
    secondo = [*primo, {"role": "user", "content": prova.SECONDA}, chiama("write_file", filepath="cassa.py", content="due"),
               {"role": "tool", "content": "{}"}, nota, chiama("write_file", 2, filepath="cassa.py", content="tre"),
               {"role": "tool", "content": "{}"}, nota]
    registra(tmp_path / "funzioni" / "distillazione-cassa.niente", secondo, {"001_passo1": "due", "002_passo2": "tre"})
    registra(tmp_path / "conferma" / "1-1_cassa.leggero", primo, {"001_passo1": "uno"})
    return secondo


def test_un_punto_per_turno_e_solo_dall_harness_di_oggi(tmp_path):
    campagna(tmp_path)
    assert [(p["nome"], p["indice"], p["riassume"]) for p in prova.punti(tmp_path)] == [
        ("rilettura-conferma-cassa-oggi", 3, True), ("rilettura-funzioni-cassa-niente", 8, False)]


def test_le_due_gemelle_differiscono_solo_per_l_avviso(tmp_path):
    messaggi = campagna(tmp_path)
    con, senza = (prova.cronologia(messaggi, 8, b) for b in prova.BRACCI)
    assert con[:-1] == senza and con[-1]["rete"] == "rilettura" and senza[-1]["role"] == "tool"


def test_il_modulo_da_ritrovare_e_quello_prima_dell_avviso(tmp_path):
    messaggi = campagna(tmp_path)
    f = prova.modulo_di_allora(tmp_path / "funzioni" / "distillazione-cassa.niente", messaggi, 8, "cassa.py")
    assert f.read_text(encoding="utf-8") == "due"


def test_si_rifanno_solo_le_chiamate_del_secondo_turno_e_i_test_restano_dell_agente(tmp_path):
    campagna(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    for n in ("test_base.py", "test_cassa.py"):
        (ws / n).write_text("", encoding="utf-8")
    fatte = []
    ctx = SimpleNamespace(workspace=str(ws), authored_tests=set())
    prova.rimetti(SimpleNamespace(dispatch=lambda _c, nome, args: fatte.append((nome, args.get("content")))), ctx,
                  tmp_path, prova.punti(tmp_path)[1])
    assert fatte == [("write_file", "due")]
    assert ctx.authored_tests == {"test_cassa.py"}


def test_senza_toglie_solo_gli_avvisi_del_gruppo(monkeypatch):
    from core import agent
    from core.ciclo import reti

    note = [reti.Nota("rilettura", "a"), reti.Nota("riorienta", "b"), reti.Nota("json_leak", "c")]
    monkeypatch.setattr(reti, "note_dopo_tool", lambda _c: list(note))
    monkeypatch.setattr(agent, "run_turn", agent.run_turn)
    prova.aggancia(Path(), {"gruppo": "rilettura"}, "senza", None)
    assert [n.conteggio for n in reti.note_dopo_tool(None)] == ["riorienta", "json_leak"]
