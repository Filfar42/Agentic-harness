"""Il ragionamento restituito dentro il turno e il livello del revisore.

Si accendono solo dagli script di prova, e non sono impostazioni: finche' la
campagna non li misura, il messaggio che parte e' quello di prima (docs/esperimenti/CAMPAGNA_GLIMMER.md).
"""

from __future__ import annotations

from typing import Any

import pytest
from core import revisore as revisore_mod
from core.ciclo.messaggi import build_api_messages
from core.config import DEFAULTS, GenParams
from core.textutils import estimate_messages_tokens
from core.tools import ToolContext

CHIAMATA = [{"id": "c1", "type": "function", "function": {"name": "list_files", "arguments": "{}"}}]
STORIA: list[dict[str, Any]] = [
    {"role": "user", "content": "prima richiesta"},
    {"role": "assistant", "content": "<think>vecchio</think>\nfatto"},
    {"role": "user", "content": "seconda richiesta"},
    {"role": "assistant", "content": "<think>la regola e' X</think>", "tool_calls": CHIAMATA},
    {"role": "tool", "tool_call_id": "c1", "name": "list_files", "content": "{}"},
    {"role": "assistant", "content": "<think>tagliato a meta'</think>"},
    {"role": "user", "content": "riprendi", "hidden": True},
    {"role": "assistant", "content": "<think>ultimo</think>\ntesto"},
]


def _api(**kw: Any) -> list[dict[str, Any]]:
    return build_api_messages(STORIA, system_prompt="S", env_header=None, nota_comunicazione=False, **kw)


def test_spento_non_parte_niente_di_nuovo():
    assert not {"rendi_pensiero", "livello_revisore"} & set(DEFAULTS)
    assert _api() == _api(rendi_pensiero=False)
    assert not any("reasoning_content" in m for m in _api())
    assert "la regola" not in str(_api()) and "tagliato" not in str(_api())


def test_torna_solo_il_ragionamento_del_turno_in_corso_e_mai_nel_testo():
    api = _api(rendi_pensiero=True)
    assert [m["reasoning_content"] for m in api if "reasoning_content" in m] == [
        "la regola e' X", "tagliato a meta'", "ultimo"]
    assert not any("<think>" in str(m.get("content")) for m in api)
    assert [m["content"] for m in api if m["role"] == "assistant"] == ["fatto", "", "", "testo"]


def test_aggiungere_un_passo_non_cambia_i_messaggi_gia_partiti():
    prima = build_api_messages(STORIA[:5], system_prompt="S", env_header=None,
                               nota_comunicazione=False, rendi_pensiero=True)
    assert _api(rendi_pensiero=True)[:len(prima)] == prima


def test_il_ragionamento_restituito_pesa_nella_stima():
    m = {"role": "assistant", "content": ""}
    assert estimate_messages_tokens([{**m, "reasoning_content": "parola " * 500}]) > estimate_messages_tokens([m]) + 500


@pytest.mark.parametrize(("livello", "atteso"), [("", False), ("high", "high")])
def test_il_livello_del_revisore(tmp_path, livello, atteso):
    visti: dict[str, Any] = {}

    def finto(**kw: Any):
        visti.update(kw)
        kw["ui_messages"].append({"role": "assistant", "content": "NESSUN RILIEVO"})
        yield from ()

    class Finto:
        def scope(self, _):
            return self

    revisore_mod.esegui("c", backend=Finto(), params=GenParams(model="fake", think="high"), tools_schema=[],
                        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"), env_header=None,
                        run_turn=finto, livello=livello)
    assert visti["params"].think == atteso


def _sed(comando: str, righe: list[str]) -> Any:
    from core.ciclo.avanzamento import Chiamata

    return Chiamata("run_command", {"command": comando}, True,
                    {"esito": "ok", "returncode": 0, "command": comando, "stdout": "\n".join(righe)})


def test_leggere_un_sorgente_con_sed_e_studio_rileggerlo_a_fette_no():
    from core.ciclo.avanzamento import Avanzamento, Chiamata

    a = Avanzamento()
    f = "/usr/local/lib/python3.12/ipaddress.py"
    sorgente = [f"riga numero {n}" for n in range(400)]
    assert a.registra_passo(1, [_sed(f"sed -n '1,200p' {f}", sorgente[:200])])
    assert a.registra_passo(2, [_sed(f"sed -n '200,300p' {f}; echo ==; sed -n '1,20p' {f}",
                                     [*sorgente[199:300], "==", *sorgente[:20]])])
    assert not a.registra_passo(3, [_sed(f"sed -n '50,250p' {f}", sorgente[49:250])])
    assert a.registra_passo(4, [Chiamata("read_file", {"filepath": "b.py"}, True,
                                         {"filepath": "b.py", "content": "\n".join(sorgente[300:])})])
    assert not a.registra_passo(5, [_sed("cat b.py", sorgente[300:])])
    assert not a.registra_passo(6, [_sed("ls -la", [f"file nuovo {n}" for n in range(50)])])
    assert not a.registra_passo(7, [_sed(f"sed -n '1,3p' {f}", ["a = 1", "b = 2", "c = 3"])])
