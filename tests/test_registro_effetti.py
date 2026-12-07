"""Il registro degli effetti: ogni tool dichiara cosa fa al mondo.

Prima la stessa conoscenza stava sparsa in quattro punti e ``sculta`` (che con
``out`` scrive file nel workspace) non compariva in nessuno: niente intento in
diario e niente istantanea ombra dopo un export.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from core import tools
from core.ciclo import ripresa


def _orfana(nome: str, args: dict[str, Any], call_id: str = "c1") -> list[dict[str, Any]]:
    return [{"role": "assistant", "content": "", "tool_calls": [
        {"id": call_id, "type": "function",
         "function": {"name": nome, "arguments": json.dumps(args)}},
    ]}]


def _ripara(messaggi: list[dict[str, Any]], workspace: str) -> dict[str, Any]:
    assert ripresa.ripara_orfani(messaggi, workspace) == 1
    esito = next(m for m in messaggi if m.get("role") == "tool")
    return json.loads(esito["content"])


def test_ogni_tool_si_dichiara_nel_registro():
    """Un tool nuovo non puo' nascere senza decidere se ha effetti."""
    dichiarati = set(ripresa.EFFETTI) | ripresa.SENZA_EFFETTI
    assert set(tools.TOOL_IMPLS) <= dichiarati, set(tools.TOOL_IMPLS) - dichiarati
    assert not set(ripresa.EFFETTI) & ripresa.SENZA_EFFETTI


def test_le_viste_del_registro():
    assert {"write_file", "edit_file", "run_command", "sculta"} <= ripresa.CON_DIARIO
    assert "preview" not in ripresa.CON_DIARIO
    assert {"write_file", "edit_file", "run_command", "preview", "sculta"} <= ripresa.CON_OMBRA
    assert not ripresa.CON_OMBRA & ripresa.SENZA_EFFETTI


def test_il_server_fotografa_dopo_un_export_di_sculta():
    from server import main

    assert "sculta" in main.EFFETTI_OMBRA


def test_l_intento_di_sculta_porta_le_impronte_delle_uscite(tmp_path):
    (tmp_path / "pezzo.stl").write_bytes(b"solido")
    rec = ripresa.intento("s1", "sculta", {"file": "a.sculta", "out": ["pezzo.stl", "pezzo.glb"]},
                          str(tmp_path))
    assert rec["impronte"] == {
        "pezzo.stl": hashlib.sha256(b"solido").hexdigest(),
        "pezzo.glb": None,
    }


def test_un_export_interrotto_dice_quali_file_sono_cambiati(tmp_path):
    messaggi = _orfana("sculta", {"file": "a.sculta", "out": ["a.stl", "b.stl"]})
    messaggi.append(ripresa.intento("c1", "sculta", {"file": "a.sculta", "out": ["a.stl", "b.stl"]},
                                    str(tmp_path)))
    (tmp_path / "a.stl").write_bytes(b"scritto a meta'")
    corpo = _ripara(messaggi, str(tmp_path))
    assert corpo["error_code"] == "esito_sconosciuto"
    assert corpo["file_cambiati"] == ["a.stl"]
    assert "Controlla" in corpo["hint"]


def test_un_test_interrotto_si_puo_rilanciare(tmp_path):
    """Prima tornava "controlla il suo effetto": un passo sprecato su pytest."""
    messaggi = _orfana("run_command", {"command": "uv run pytest -q"})
    messaggi.append(ripresa.intento("c1", "run_command", {"command": "uv run pytest -q"},
                                    str(tmp_path)))
    corpo = _ripara(messaggi, str(tmp_path))
    assert corpo["retryable"] is True
    assert "rilanciala" in corpo["hint"]


def test_un_comando_qualunque_interrotto_va_controllato(tmp_path):
    messaggi = _orfana("run_command", {"command": "rm build/cache.bin"})
    messaggi.append(ripresa.intento("c1", "run_command", {"command": "rm build/cache.bin"},
                                    str(tmp_path)))
    corpo = _ripara(messaggi, str(tmp_path))
    assert corpo["retryable"] is False
    assert "controlla il suo effetto" in corpo["hint"]


def test_un_intento_salvato_con_la_forma_storica_si_ripara_ancora(tmp_path):
    """Le sessioni salvate prima del registro hanno filepath + sha_prima."""
    (tmp_path / "a.py").write_text("x = 2\n", encoding="utf-8")
    messaggi = _orfana("edit_file", {"filepath": "a.py"})
    messaggi.append({"role": "intento", "tool_call_id": "c1", "name": "edit_file",
                     "content": "", "filepath": "a.py",
                     "sha_prima": hashlib.sha256(b"x = 1\n").hexdigest()})
    corpo = _ripara(messaggi, str(tmp_path))
    assert corpo["effetto"].startswith("avvenuto")
    assert corpo["filepath"] == "a.py"
