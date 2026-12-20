"""Le letture ancora uguali al disco sopravvivono allo scatto della zona integrale.

Sessione glimmer del 19/12/2026 (``presenze``): con la finestra "ultimi 3
risultati" il codice letto quattro chiamate prima usciva dal prompt, il modello
lo rileggeva e il monitor chiudeva il turno per stallo.
"""
from __future__ import annotations

import json

from core.ciclo.messaggi import build_api_messages, zona_integrale
from core.config import Budgets


def _chiamata(cid: str, nome: str, args: dict, risultato: dict) -> list[dict]:
    return [
        {"role": "assistant", "content": "", "tool_calls": [{
            "id": cid, "type": "function",
            "function": {"name": nome, "arguments": json.dumps(args)},
        }]},
        {"role": "tool", "tool_call_id": cid, "name": nome, "ok": True,
         "content": json.dumps(risultato)},
    ]


def _lettura(cid: str, fp: str, chars: int = 2_000) -> list[dict]:
    return _chiamata(cid, "read_file", {"filepath": fp},
                     {"status": "ok", "filepath": fp, "content": "x" * chars})


def _comando(cid: str, chars: int = 2_000) -> list[dict]:
    return _chiamata(cid, "run_command", {"command": f"echo {cid}"},
                     {"status": "ok", "esito": "OK", "returncode": 0, "stdout": "y" * chars})


def _posizioni(ui: list[dict]) -> list[int]:
    return [i for i, m in enumerate(ui) if m["role"] == "tool"]


def _pos_di(ui: list[dict], cid: str) -> int:
    return next(i for i, m in enumerate(ui) if m.get("tool_call_id") == cid)


BUDGETS = Budgets(tool_result_full_window=3, tool_result_full_tokens=4_000)


def test_la_lettura_viva_resta_integrale_dopo_lo_scatto():
    ui = [{"role": "user", "content": "correggi calcolo.py"}]
    ui += _lettura("r1", "presenze/calcolo.py")
    for i in range(6):
        ui += _comando(f"c{i}")
    zona, scatto = zona_integrale(ui, _posizioni(ui), BUDGETS)
    assert scatto >= 0
    assert _pos_di(ui, "r1") in zona
    # I comandi vecchi escono comunque: solo le letture vive sopravvivono.
    assert _pos_di(ui, "c0") not in zona


def test_la_lettura_superata_da_una_scrittura_esce():
    ui = [{"role": "user", "content": "correggi calcolo.py"}]
    ui += _lettura("r1", "presenze/calcolo.py")
    ui += _chiamata("w1", "edit_file", {"filepath": "presenze/calcolo.py",
                                        "old_string": "a", "new_string": "b"},
                    {"status": "ok", "filepath": "presenze/calcolo.py"})
    for i in range(6):
        ui += _comando(f"c{i}")
    zona, _ = zona_integrale(ui, _posizioni(ui), BUDGETS)
    assert _pos_di(ui, "r1") not in zona


def test_resta_solo_l_ultima_copia_di_un_file():
    ui = [{"role": "user", "content": "leggi"}]
    ui += _lettura("r1", "a.py")
    ui += _lettura("r2", "a.py")
    for i in range(6):
        ui += _comando(f"c{i}")
    zona, _ = zona_integrale(ui, _posizioni(ui), BUDGETS)
    assert _pos_di(ui, "r2") in zona
    assert _pos_di(ui, "r1") not in zona


def test_read_files_conta_come_lettura_viva():
    ui = [{"role": "user", "content": "leggi"}]
    ui += _chiamata(
        "rf", "read_files", {"files": [{"filepath": "a.py"}, {"filepath": "b.py"}]},
        {"status": "ok", "files": [
            {"filepath": "a.py", "content": "x" * 1_000},
            {"filepath": "b.py", "content": "z" * 1_000},
        ]},
    )
    for i in range(6):
        ui += _comando(f"c{i}")
    zona, _ = zona_integrale(ui, _posizioni(ui), BUDGETS)
    assert _pos_di(ui, "rf") in zona
    api = build_api_messages(ui, system_prompt="S", env_header="E", budgets=BUDGETS)
    assert any("z" * 1_000 in str(m.get("content")) for m in api if m["role"] == "tool")


def test_le_letture_tenute_non_sforano_la_quota():
    """L'invariante di ``budgets_for`` vale anche con le letture tenute."""
    from core.textutils import estimate_tokens

    ui = [{"role": "user", "content": "leggi tutto"}]
    for i in range(12):
        ui += _lettura(f"r{i}", f"f{i}.py", chars=1_500)
    for i in range(5):
        ui += _comando(f"c{i}", chars=1_000)
    zona, _ = zona_integrale(ui, _posizioni(ui), BUDGETS)
    costo = sum(estimate_tokens(ui[p]["content"]) for p in zona)
    assert len(zona) <= 3 or costo <= BUDGETS.tool_result_full_tokens + 200
    # Fra le tenute ci sono le letture piu' recenti, non le piu' vecchie.
    assert _pos_di(ui, "r11") in zona
    assert _pos_di(ui, "r0") not in zona
