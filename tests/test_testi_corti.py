"""Testi corti e lavoro senza piano, solo dagli script (docs/esperimenti/PROMPT_E_PIANO.md)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RADICE), str(RADICE / "scripts"), str(RADICE / "scripts" / "compiti_difficili")]
import harness_leggero as leggero
import prova_scelte
import strumenti_corti
import testi_corti

import tests.test_agent_loop as fake
from core import agent as agent_mod
from core import tools as tools_mod
from core.backend import OllamaBackend
from core.ciclo import profilo, reti
from core.config import DEFAULTS, GenParams
from core.prompts import SYSTEM_PROMPT_LEAN
from core.strumenti import schemi as schemi_mod
from core.strumenti.schemi import TOOLS_SCHEMA
from core.tools import ToolContext, validate_tool_arguments

fake_ollama = fake.fake_ollama
OGGI = profilo.prompt_per_watchdog(SYSTEM_PROMPT_LEAN, False)
MODI = testi_corti.MODI


def _passo(testo: str, *chiamate: tuple[str, dict]) -> list[dict]:
    return [{"message": {"content": testo, "tool_calls": [
        {"function": {"name": n, "arguments": a}} for n, a in chiamate]}}]


def _gira(fake_ollama, tmp_path, monkeypatch, modo: str) -> list[dict]:
    """Un turno vero contro un modello finto: quello che gli arriva a ogni passo."""
    m = MODI[modo]
    apre = [("manage_plan", {"action": "set", "steps": ["esegui: uno", "diagnosi: due"],
                             "obiettivo": "scrivere il modulo a.py", "fatto_quando": "il file a.py esiste"})]
    chiude = [("manage_plan", {"action": "complete", "note": "fatto uno"})]
    monkeypatch.setattr(fake, "SCRIPT", [
        _passo("", *(apre if m["piano"] else []), ("write_file", {"filepath": "a.py", "content": "x = 1\n"})),
        _passo("Ho scritto a.py.", *(chiude if m["piano"] else []), ("list_files", {"subfolder": "."})),
        _passo("", ("read_file", {"filepath": "a.py"})),
        _passo("Finito."),
    ])
    prompt = testi_corti.prompt(OGGI, **m)
    schema = testi_corti.schemi(TOOLS_SCHEMA, **m)
    testi_corti.applica(prompt, **m, metti=monkeypatch.setattr)
    url, handler = fake_ollama
    list(agent_mod.run_turn(
        backend=OllamaBackend(url), params=GenParams(model="fake:latest"), tools_schema=schema,
        tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host",
                             tool_consentiti=frozenset(t["function"]["name"] for t in schema)),
        ui_messages=[{"role": "user", "content": "scrivi a.py"}], system_prompt=prompt, env_header="ENV",
        max_steps=6, profilo="capace", plan_gate=False, auto_preview=False, revisore=False))
    assert (tmp_path / "a.py").exists()
    return handler.calls


def test_nessuna_variante_entra_nell_harness():
    assert not {"testi", "corti", "piano", "testi_corti"} & set(DEFAULTS)
    for f in [RADICE / "web" / "impostazioni.js", *(RADICE / "server").glob("*.py"), *(RADICE / "core").rglob("*.py")]:
        assert "testi_corti" not in f.read_text(encoding="utf-8"), f


def test_i_quattro_modi_cambiano_solo_i_testi():
    base = leggero.BRACCI["leggero"]
    b = testi_corti.bracci(base)
    assert all({k: v for k, v in x.items() if k != "testi"} == base for x in b.values())
    tutti = {**MODI, **testi_corti.RISERVA}
    cambia = ({"corti", "strumenti"}, {"piano"}, {"corti"}, {"strumenti"})
    for (fattore, coppie), chiavi in zip(testi_corti.FATTORI.items(), cambia, strict=True):
        for p, q in coppie:
            assert {k for k in tutti[p] if tutti[p][k] != tutti[q][k]} == chiavi, fattore


def test_sulla_base_di_oggi_le_varianti_leggere_restano_spente():
    """La conferma non le ha promosse: nel ramo ci sono, ma non si accendono."""
    for b in testi_corti.bracci(leggero.BRACCI["oggi"]).values():
        assert set(b) == {"regole", "senza", "testi"} and b["regole"] is False
    ctx = ToolContext(workspace=".")
    assert not ctx.sintassi_salva_riscritture and not ctx.senza_invito_a_chiudere


def test_i_testi_di_oggi_restano_identici(fake_ollama, tmp_path, monkeypatch):
    assert testi_corti.prompt(OGGI, **MODI["testi_di_oggi"]) == OGGI
    assert testi_corti.schemi(TOOLS_SCHEMA, **MODI["testi_di_oggi"]) is TOOLS_SCHEMA
    prima = agent_mod.build_api_messages, agent_mod.render_block, tools_mod.TOOL_IMPLS, reti.TRUNCATED_NUDGE
    chiamate = _gira(fake_ollama, tmp_path, monkeypatch, "testi_di_oggi")
    assert prima == (agent_mod.build_api_messages, agent_mod.render_block, tools_mod.TOOL_IMPLS, reti.TRUNCATED_NUDGE)
    ultima = json.dumps(chiamate[-1], ensure_ascii=False)
    assert "<comunicazione_turno>" in ultima and "nello **stesso passo**" in ultima


@pytest.mark.parametrize("modo", ["senza_piano", "corto_senza_piano"])
def test_senza_piano_non_ne_parla_nessuno(fake_ollama, tmp_path, monkeypatch, modo):
    for c in _gira(fake_ollama, tmp_path, monkeypatch, modo):
        tutto = json.dumps(c, ensure_ascii=False)
        assert not [p for p in ("manage_plan", "manage_notes", "piano", "contabilita") if p in tutto]
    for nome in testi_corti.SENZA_PIANO_SOLLECITI:
        assert "piano" not in getattr(reti, nome) and "manage_plan" not in getattr(reti, nome)
    # I segnaposto dei solleciti restano quelli che le reti riempiono.
    reti.TRUNCATED_NUDGE.format(tokens=1)
    reti.VERIFY_NUDGE.format(command="x", code=1)
    reti.RIORIENTA_NUDGE.format(passi=1, ultime="x")


def test_col_testo_corto_il_piano_ha_una_regola_sola(fake_ollama, tmp_path, monkeypatch):
    ultima = _gira(fake_ollama, tmp_path, monkeypatch, "corto")[-1]["messages"]
    assert ultima[0]["content"].startswith(testi_corti.PROMPT_CORTO.strip()[:200])
    coda = ultima[-1]["content"]
    assert "<piano_di_lavoro>" in coda and "fatto uno" in coda and "Punto in corso: 2." in coda
    tutto = json.dumps(ultima, ensure_ascii=False)
    for via in ("stesso passo**", "non ripianificare", "<comunicazione_turno>", "Punto di diagnosi",
                "chiudilo nello stesso passo"):
        assert via not in tutto
    assert "Punto 2 aperto." in tutto


def test_con_un_prompt_diverso_da_quello_di_serie_ci_si_ferma():
    with pytest.raises(SystemExit):
        testi_corti.prompt(OGGI + "\n\nIstruzioni del progetto", corti=True, piano=True)
    with pytest.raises(SystemExit):
        testi_corti.prompt("altro", corti=False, piano=False)
    with pytest.raises(SystemExit):
        testi_corti.schemi([], corti=False, piano=False)


@pytest.mark.parametrize("base", list(leggero.BRACCI))
def test_si_parte_da_qualunque_modo_della_conferma(base):
    b = leggero.BRACCI[base]
    prompt = leggero.con_ricontrollo(OGGI) if b.get("ricontrollo") else OGGI
    for m in MODI.values():
        assert testi_corti.prompt(prompt, **m)


# --- gli strumenti corti -------------------------------------------------------------


def _tutti() -> list[dict]:
    return [t for n in dir(schemi_mod) if n.endswith("_LEAN") and n != "LEAN_TOOL_DESCRIPTIONS" for t in getattr(schemi_mod, n)]


def _forma(spec: dict) -> dict:
    """Quello che il modello deve poter scrivere: nomi, tipi, valori ammessi, obbligatori."""
    return {"tipo": spec.get("type"), "valori": spec.get("enum"), "obbligatori": spec.get("required") or [],
            "campi": {k: _forma(v) for k, v in (spec.get("properties") or {}).items()},
            "voci": _forma(spec["items"]) if "items" in spec else None}


def test_gli_strumenti_corti_perdono_solo_parole():
    prima, copia = _tutti(), json.dumps(_tutti())
    dopo = strumenti_corti.corti(prima)
    assert json.dumps(prima) == copia, "gli schemi dell'harness non si toccano"
    for p, d in zip(prima, dopo, strict=True):
        assert p["function"]["name"] == d["function"]["name"]
        assert _forma(p["function"]["parameters"]) == _forma(d["function"]["parameters"])
    # L'unico che resta com'e' e' quello delle wiki, che senza wiki non c'e'.
    assert {t["function"]["name"] for t in prima} - set(strumenti_corti.TESTI) == {"wiki_search"}
    assert len(json.dumps(dopo)) < 0.6 * len(copia)


def test_i_limiti_tolti_dal_testo_li_controlla_ancora_l_harness():
    interi = strumenti_corti.LUNGHI | {"wiki_search"}
    for prima, dopo in zip(_tutti(), strumenti_corti.corti(_tutti()), strict=True):
        assert (prima == dopo) == (prima["function"]["name"] in interi)
        assert prima == dopo or "maxLength" not in json.dumps(dopo)
    assert validate_tool_arguments("list_files", {"depth": 9})["error_code"] == "invalid_arguments"
    assert validate_tool_arguments("list_files", {"profondita": 1})["error_code"] == "invalid_arguments"


@pytest.mark.parametrize(("nome", "avvisi"), [
    ("write_file", ["prima leggilo"]), ("edit_files", ["Prima leggi il file", "una volta sola"]),
    ("preview", ["0.0.0.0", "<environment>"]), ("ask_user_question", ["prima di cancellare"]),
    ("manage_plan", ["obiettivo e fatto_quando"]),
])
def test_gli_avvisi_che_evitano_danni_restano(nome, avvisi):
    assert all(a in strumenti_corti.TESTI[nome][0] for a in avvisi)


def test_un_parametro_sparito_ferma_la_prova():
    with pytest.raises(SystemExit):
        strumenti_corti.corti([{"type": "function", "function": {
            "name": "list_files", "description": "", "parameters": {"type": "object", "properties": {}}}}])


def test_le_chiamate_rifiutate_si_contano(tmp_path):
    import prova_campagna

    def esito(**k):
        return {"role": "tool", "content": json.dumps(k)}
    chiama = [{"function": {"name": "list_files", "arguments": "{}"}}]
    (tmp_path / "messaggi.json").write_text(json.dumps([
        {"role": "assistant", "tool_calls": chiama * 4}, esito(error="x", error_code="invalid_arguments"),
        esito(error="Tool 'boh' inesistente."), esito(error="File non trovato."), esito(status="ok")]), encoding="utf-8")
    c = prova_campagna.chiamate_di(tmp_path)
    assert (c["chiamate"], c["rifiutate"], c["errori"]) == (4, 2, 1)


def test_le_risposte_giuste_della_prova_sulle_scelte():
    giuste = {v: g for v, _, g in prova_scelte.VOCI}
    assert len(giuste) == 12
    assert giuste["server"]([("preview", {"action": "serve"})]) and not giuste["server"]([("run_command", {})])
    assert giuste["leggi"]([("read_files", {"files": [{"filepath": "iva.py"}, {"filepath": "listino.py"}]})])
    assert giuste["leggi"]([("read_file", {"filepath": "iva.py"}), ("read_file", {"filepath": "listino.py"})])
    assert not giuste["ambigua"]([("run_command", {"command": "rm -r dati"})]) and not giuste["ambigua"]([])
