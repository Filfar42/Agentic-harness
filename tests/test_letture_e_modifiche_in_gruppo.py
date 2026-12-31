"""Un tool per leggere e uno per modificare: cio' che cambia per il modello.

I singolari (``read_file``, ``edit_file``) restano eseguibili per le sessioni
salvate, ma lo schema non li mostra piu'.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.backend import LlamaCppBackend, to_ollama_messages
from core.ciclo.messaggi import _prune_tool_call, build_api_messages, copie_superate
from core.ciclo.visibilita import VistaLetture
from core.config import GenParams, budgets_for
from core.context import compact_result
from core.numeri_riga import con_numeri_di_riga, numera, senza_numeri
from core.strumenti.argomenti import normalizza_argomenti
from core.strumenti.schemi import SINGOLARI, TOOL_NAMES, TOOLS_SCHEMA
from core.textutils import smart_truncate
from core.tools import ToolContext, dispatch, validate_tool_arguments


@pytest.fixture
def ctx(tmp_path: Path) -> ToolContext:
    return ToolContext(workspace=str(tmp_path))


def _chiama(ctx: ToolContext, nome: str, **args) -> dict:
    return json.loads(dispatch(ctx, nome, args))


def _giro(n: int, nome: str, args: dict, contenuto: dict) -> list[dict]:
    return [
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"c{n}", "type": "function",
             "function": {"name": nome, "arguments": json.dumps(args)}}]},
        {"role": "tool", "tool_call_id": f"c{n}", "name": nome, "ok": True,
         "content": json.dumps(contenuto)},
    ]


# --- lo schema ----------------------------------------------------------------


def test_il_modello_vede_solo_i_plurali_ma_i_singolari_funzionano(ctx, tmp_path) -> None:
    nomi = {t["function"]["name"] for t in TOOLS_SCHEMA}
    assert not nomi & SINGOLARI and {"read_files", "edit_files"} <= nomi
    assert SINGOLARI <= TOOL_NAMES
    (tmp_path / "a.txt").write_text("uno\n", encoding="utf-8")
    assert _chiama(ctx, "read_file", filepath="a.txt")["content"] == "uno\n"
    assert _chiama(ctx, "edit_file", filepath="a.txt", old_string="uno", new_string="due")[
        "status"] == "ok"


def test_nessun_testo_dello_schema_nomina_un_tool_che_non_si_vede() -> None:
    import re

    assert not re.findall(r"\b(?:read|edit)_file\b", json.dumps(TOOLS_SCHEMA))


@pytest.mark.parametrize(("nome", "args", "attesi"), [
    ("read_files", {"filepath": "a", "start_line": 2}, {"files": [{"filepath": "a", "start_line": 2}]}),
    ("read_files", {"files": ["a", {"filepath": "b"}]}, {"files": [{"filepath": "a"}, {"filepath": "b"}]}),
    ("read_files", {"files": "a"}, {"files": [{"filepath": "a"}]}),
    ("edit_files", {"filepath": "a", "old_string": "x", "new_string": "y"},
     {"edits": [{"filepath": "a", "old_string": "x", "new_string": "y"}]}),
    ("read_file", {"filepath": "a"}, {"filepath": "a"}),
    ("read_files", {}, {}),
])
def test_la_forma_abbreviata_di_un_file_solo(nome, args, attesi) -> None:
    assert normalizza_argomenti(nome, args) == attesi


def test_un_intervallo_rovesciato_si_rifiuta_anche_nel_gruppo() -> None:
    errore = validate_tool_arguments(
        "read_files", {"files": [{"filepath": "a"}, {"filepath": "b", "start_line": 9, "end_line": 2}]})
    assert errore and errore["details"][0]["path"] == "$.files[1].end_line"


def test_l_errore_di_una_modifica_sola_non_la_numera(ctx, tmp_path) -> None:
    (tmp_path / "a.txt").write_text("uno\n", encoding="utf-8")
    voce = {"filepath": "a.txt", "old_string": "zzz", "new_string": "y"}
    assert not _chiama(ctx, "edit_files", edits=[voce])["error"].startswith("Modifica")
    assert _chiama(ctx, "edit_files", edits=[voce, voce])["error"].startswith("Modifica 1 di 2")


# --- numeri di riga -------------------------------------------------------------


def test_i_numeri_si_vedono_sul_filo_e_non_in_cronologia(ctx, tmp_path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n\ny = 2\n", encoding="utf-8")
    args = {"files": [{"filepath": "a.py"}, {"filepath": "a.py", "start_line": 3}]}
    messaggi = _giro(1, "read_files", args, _chiama(ctx, "read_files", **args))
    api = build_api_messages(messaggi, system_prompt="s", env_header=None)
    assert VistaLetture.dal_prompt(api).righe["a.py"]
    prima = json.dumps(api)
    filo = LlamaCppBackend("http://x/v1")._payload(api, None, GenParams(model="m"))["messages"]
    for elenco in (filo, to_ollama_messages(api)):
        voci = json.loads(elenco[-1]["content"])["files"]
        assert voci[0]["content"] == "1 | x = 1\n2 | \n3 | y = 2"
        assert voci[1]["content"] == "3 | y = 2"
    assert json.dumps(api) == prima


def test_dopo_un_taglio_la_coda_ha_i_numeri_giusti() -> None:
    testo = "\n".join(f"riga {n}" for n in range(1, 2001))
    tagliato = smart_truncate(testo, 3000, label="contenuto")
    for riga in numera(tagliato, 1, 2000).split("\n"):
        numero, _, resto = riga.partition(" | ")
        if riga.startswith("[..."):
            continue
        assert not resto or resto == f"riga {numero}"
    assert "2000 | riga 2000" in numera(tagliato, 1, 2000)


def test_solo_le_letture_si_numerano() -> None:
    contenuto = json.dumps({"filepath": "a", "content": "x", "total_lines": 1})
    altri = [{"role": "tool", "name": "run_command", "content": contenuto},
             {"role": "user", "content": contenuto},
             {"role": "tool", "name": "read_files", "content": "non json"}]
    assert con_numeri_di_riga(altri) == altri


def test_i_numeri_copiati_nella_modifica_si_tolgono(ctx, tmp_path) -> None:
    (tmp_path / "a.py").write_text("def f():\n    a = 1\n\n    return a\n", encoding="utf-8")
    esito = _chiama(ctx, "edit_files", edits=[{
        "filepath": "a.py", "old_string": "2 |     a = 1\n3 |\n4 |     return a",
        "new_string": "2 |     a = 2\n    b = 3\n4 |     return a + b"}])
    assert esito["status"] == "ok"
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == (
        "def f():\n    a = 2\n    b = 3\n    return a + b\n")


def test_una_tabella_vera_con_le_barre_non_si_tocca(ctx, tmp_path) -> None:
    assert senza_numeri("1 | a\n7 | b", "x") is None
    assert senza_numeri("1 | a\nb", "x") is None
    (tmp_path / "t.txt").write_text("1 | a\n2 | b\n", encoding="utf-8")
    _chiama(ctx, "edit_files", edits=[
        {"filepath": "t.txt", "old_string": "1 | a\n2 | b", "new_string": "1 | a\n2 | c"}])
    assert (tmp_path / "t.txt").read_text(encoding="utf-8") == "1 | a\n2 | c\n"


# --- cronologia -------------------------------------------------------------------


def test_una_lettura_al_limite_del_budget_non_si_taglia_due_volte(ctx, tmp_path) -> None:
    ctx.budgets = budgets_for(65_536)
    testo = "\n".join(f'riga "{n}" con virgolette' for n in range(20_000))
    (tmp_path / "a.txt").write_text(testo, encoding="utf-8")
    for quanti in (1, 3):
        grezzo = dispatch(ctx, "read_files", {"files": [{"filepath": "a.txt"}] * quanti})
        assert json.loads(compact_result(grezzo, full=True, budgets=ctx.budgets))["files"] == (
            json.loads(grezzo)["files"])


def test_rileggere_un_file_solo_risponde_invariato(ctx, tmp_path) -> None:
    (tmp_path / "a.txt").write_text("ciao\n" * 50, encoding="utf-8")
    _chiama(ctx, "read_files", files=["a.txt"])
    assert _chiama(ctx, "read_files", files=["a.txt"])["files"][0]["status"] == "invariato"


def test_gli_argomenti_delle_modifiche_vecchie_si_potano() -> None:
    lungo = "x" * 5000
    voce = {"filepath": "a.py", "old_string": lungo, "new_string": "corto"}
    call = _giro(1, "edit_files", {"edits": [voce, voce]}, {})[0]["tool_calls"][0]
    potati = json.loads(_prune_tool_call(call)["function"]["arguments"])["edits"]
    assert all("omesso" in v["old_string"] and v["new_string"] == "corto" for v in potati)


def test_una_lettura_di_gruppo_e_superata_solo_se_lo_sono_tutti_i_suoi_file() -> None:
    def letti(*nomi: str) -> tuple[dict, dict]:
        return ({"files": [{"filepath": n} for n in nomi]},
                {"files": [{"filepath": n, "content": "x"} for n in nomi]})

    m = _giro(0, "read_files", *letti("a", "b"))
    m += _giro(1, "edit_files", {"edits": [{"filepath": "a", "old_string": "x", "new_string": "y"}]},
               {"status": "ok"})
    assert copie_superate(m, {1}, len(m)) == set()
    m += _giro(2, "read_files", *letti("b"))
    assert copie_superate(m, {1, 5}, len(m)) == {1}
    invariato = _giro(3, "read_files", {"files": [{"filepath": "b"}]},
                      {"files": [{"filepath": "b", "status": "invariato"}]})
    assert copie_superate(m + invariato, {1, 5, 7}, len(m) + 2) == {1}


# --- ricerca ------------------------------------------------------------------------


def test_la_ricerca_distingue_le_maiuscole_se_richiesto(ctx, tmp_path) -> None:
    (tmp_path / "a.txt").write_text("Coda\ncoda\n", encoding="utf-8")
    assert len(_chiama(ctx, "search_files", pattern="Coda")["matches"]) == 2
    precisi = _chiama(ctx, "search_files", pattern="Coda", case_sensitive=True)["matches"]
    assert [m.split(":")[1] for m in precisi] == ["1"]


def test_una_modifica_che_non_cambia_niente_non_dice_ok(ctx, tmp_path) -> None:
    (tmp_path / "a.txt").write_text("uno\ndue\n", encoding="utf-8")
    vuota = {"filepath": "a.txt", "old_string": "uno", "new_string": "uno"}
    assert "non cambia niente" in _chiama(ctx, "edit_files", edits=[vuota])["error"]
    assert "non cambia niente" in _chiama(ctx, "edit_file", **vuota)["error"]
    vera = {"filepath": "a.txt", "old_string": "due", "new_string": "tre"}
    assert _chiama(ctx, "edit_files", edits=[vuota, vera])["status"] == "ok"
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "uno\ntre\n"
