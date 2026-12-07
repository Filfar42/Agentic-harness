"""Ritaratura del 07/12/2026 su Qwen4-35B-A3B (llama-server, PC91).

Le misure stanno nei commenti accanto a ogni numero; qui si fissa cio' che
quei numeri devono continuare a garantire, e le frasi del prompt che la
ritaratura ha corretto.
"""

from __future__ import annotations

import json

from core import agent as agent_mod
from core import compaction, pensiero, prompts, regia_pensiero
from core import system_prompt as sp
from core.backend import StreamEvent
from core.config import DEFAULTS, GenParams
from core.plan import Plan, render_block
from core.textutils import chars_for_tokens
from core.tools import PLAN_TOOL, ToolContext, dispatch

# Il passo piu' lungo misurato sulle sette sessioni Qwen4, in caratteri di
# pensiero. Il watchdog dei passi successivi al primo non deve tagliarlo.
PENSIERO_MASSIMO_QWEN4 = 9_636


def test_il_tetto_dei_passi_successivi_sta_sopra_ogni_passo_qwen4():
    soglia = agent_mod.watchdog_chars_for_step(8192, 2)
    assert soglia == chars_for_tokens(agent_mod.THINK_CEILING_STEP)
    assert soglia > PENSIERO_MASSIMO_QWEN4
    # ...e resta ben sotto le fughe del 3.8 (40-60.000 caratteri).
    assert soglia < 20_000
    # Il primo passo continua ad avere piu' spazio degli altri.
    assert agent_mod.THINK_CEILING_FIRST > agent_mod.THINK_CEILING_STEP


def test_senza_tipo_il_budget_resta_il_tetto_storico():
    tabella = regia_pensiero.BUDGET_TOKEN[None]
    assert tabella[regia_pensiero.ESECUZIONE] == agent_mod.THINK_CEILING_STEP
    assert tabella[regia_pensiero.DECISIONE] == agent_mod.THINK_CEILING_FIRST


def test_riassunto_ed_estratto_hanno_spazio_per_le_risposte_misurate():
    # Compattazioni Qwen4: 561, 700 (tagliata), 700 (tagliata).
    assert compaction.MAX_TOKEN_RIASSUNTO >= 1000
    # Estratti Qwen4 riusciti fino a 473 token, tre tagliati a 500.
    assert pensiero.MAX_TOKEN_ESTRATTO >= 700
    assert pensiero.MAX_TOKEN_ESTRATTO < compaction.MAX_TOKEN_RIASSUNTO


# ---------------------------------------------------------------------------
# Riepilogo forzato: le chiamate scritte nel testo non arrivano all'utente
# ---------------------------------------------------------------------------

CHIAMATE_NEL_TESTO = (
    "<tool_call>\n<function=manage_plan>\n<parameter=action>\nstart\n"
    "</parameter>\n</function>\n</tool_call><tool_call>\n<function=run_command>\n"
    "<parameter=command>\npython -m py_compile x.py\n</parameter>\n</function>\n"
    "</tool_call>"
)


class _BackendCheContinuaNelTesto:
    """Chiama un tool a ogni passo; al riepilogo scrive chiamate come testo,
    come Qwen4 il 07/12/2026."""

    def __init__(self, riepilogo: str) -> None:
        self.riepilogo = riepilogo
        self.passi = 0

    def stream(self, messages, tools, params):
        if tools is None:
            yield StreamEvent("content", text=self.riepilogo)
            return
        self.passi += 1
        yield StreamEvent(
            "tool_call",
            tool_call={
                "id": f"c{self.passi}",
                "name": "list_files",
                "arguments": json.dumps({"subfolder": "."}),
            },
        )


def _turno(backend, tmp_path):
    msgs = [{"role": "user", "content": "guarda la cartella"}]
    list(
        agent_mod.run_turn(
            backend=backend,
            params=GenParams(model="fake", num_ctx=8192, max_tokens=2048, think="high"),
            tools_schema=[
                {"type": "function", "function": {"name": "list_files", "parameters": {}}}
            ],
            tool_ctx=ToolContext(workspace=str(tmp_path), sandbox="host"),
            ui_messages=msgs,
            system_prompt="SYS",
            env_header="ENV",
            max_steps=3,
            require_plan=False,
            enable_nudge=False,
        )
    )
    return msgs


def test_il_riepilogo_forzato_non_mostra_chiamate_scritte_nel_testo(tmp_path):
    msgs = _turno(
        _BackendCheContinuaNelTesto("Ho letto la cartella.\n" + CHIAMATE_NEL_TESTO), tmp_path
    )
    ultimo = msgs[-1]
    assert ultimo.get("forzato") is True
    assert ultimo["content"] == "Ho letto la cartella."
    assert "<tool_call>" not in ultimo["content"]


def test_un_riepilogo_fatto_solo_di_chiamate_vale_come_mancato(tmp_path):
    msgs = _turno(_BackendCheContinuaNelTesto(CHIAMATE_NEL_TESTO), tmp_path)
    assert not any(m.get("forzato") for m in msgs)


def test_il_prompt_del_riepilogo_dice_che_le_chiamate_non_partono():
    assert "non verrebbe" in prompts.PROMPT_RIEPILOGO_FINALE
    assert "eseguita" in prompts.PROMPT_RIEPILOGO_FINALE


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------


def test_il_prompt_non_promette_una_continuazione_che_llama_cpp_non_fa():
    """Su llama-server il pensiero oltre il tetto si interrompe e si butta:
    "agirai con cio' che hai gia' deciso" era falso proprio sul backend in uso."""
    assert "chiuso per te" not in sp.RAGIONAMENTO
    assert "l'harness lo interrompe" in sp.RAGIONAMENTO


def test_il_prompt_dice_che_piu_edit_sullo_stesso_file_stanno_in_un_passo():
    assert "edit_file sullo\nstesso file" in sp.PROTOCOLLO
    assert "in ordine" in sp.PROTOCOLLO


def test_il_prompt_dice_che_una_risposta_senza_chiamate_chiude_il_turno():
    assert "senza\ntool call di norma chiude il turno" in sp.COMUNICAZIONE
    assert "annunciata resta non fatta" in sp.COMUNICAZIONE


def test_le_copie_salvate_del_prompt_di_ieri_restano_di_serie():
    for vecchio in (sp._LEAN_2_38_MODULI, sp._ESTESO_2_38_MODULI):
        assert vecchio != sp.SYSTEM_PROMPT_LEAN and vecchio != sp.SYSTEM_PROMPT
        assert prompts.is_stock_prompt(vecchio)


# ---------------------------------------------------------------------------
# Il compito riscritto all'apertura del piano (``riformula_compito``)
# ---------------------------------------------------------------------------


OBIETTIVO = "STL della torre diroccata prodotto con il tool sculta"
FATTO = "torre.stl scritto da sculta e aperto nell'anteprima"


def _ctx(tmp_path, acceso=True):
    return ToolContext(workspace=str(tmp_path), sandbox="host", riformula_compito=acceso)


def _piano(ctx, **argomenti):
    return json.loads(dispatch(ctx, PLAN_TOOL, {"action": "set", "steps": ["esegui: torre"], **argomenti}))


def test_il_primo_set_del_turno_senza_compito_e_rifiutato(tmp_path):
    ctx = _ctx(tmp_path)
    esito = _piano(ctx)
    assert "error" in esito
    assert "obiettivo" in esito["error"] and "fatto_quando" in esito["error"]
    assert ctx.plan.steps == [], "il piano non va toccato"
    # Un compito di tre parole non e' una riformulazione.
    assert "error" in _piano(ctx, obiettivo="la torre", fatto_quando=FATTO)


def test_con_il_compito_il_piano_si_apre_e_il_compito_resta_in_coda(tmp_path):
    ctx = _ctx(tmp_path)
    esito = _piano(ctx, obiettivo=OBIETTIVO, fatto_quando=FATTO, ambiguita="dimensioni non dette: 10 cm")
    assert "error" not in esito
    assert ctx.plan.contratto["obiettivo"] == OBIETTIVO
    blocco = render_block(ctx.plan)
    assert blocco.startswith("<compito>")
    assert f"Obiettivo: {OBIETTIVO}" in blocco and f"Fatto quando: {FATTO}" in blocco
    assert "Ambiguo: dimensioni non dette" in blocco
    # Un secondo set nello stesso turno non lo richiede di nuovo.
    assert "error" not in _piano(ctx)
    assert ctx.plan.contratto["obiettivo"] == OBIETTIVO


def test_un_add_che_riapre_un_piano_chiuso_vale_come_richiesta_nuova(tmp_path):
    ctx = _ctx(tmp_path)
    _piano(ctx, obiettivo=OBIETTIVO, fatto_quando=FATTO)
    dispatch(ctx, PLAN_TOOL, {"action": "complete", "note": "fatto e verificato"})
    nuovo_turno = _ctx(tmp_path)
    nuovo_turno.plan = ctx.plan
    esito = json.loads(dispatch(nuovo_turno, PLAN_TOOL, {"action": "add", "steps": ["esegui: sfera"]}))
    assert "error" in esito
    esito = json.loads(dispatch(nuovo_turno, PLAN_TOOL, {
        "action": "add", "steps": ["esegui: sfera"],
        "obiettivo": "sfera disegnata quando la mano fa il gesto del tre",
        "fatto_quando": "test sintetico di is_sfera verde",
    }))
    assert "error" not in esito
    assert nuovo_turno.plan.contratto["obiettivo"].startswith("sfera")


def test_un_add_su_un_piano_aperto_non_chiede_niente(tmp_path):
    ctx = _ctx(tmp_path)
    _piano(ctx, obiettivo=OBIETTIVO, fatto_quando=FATTO)
    ripresa = _ctx(tmp_path)        # "continua": turno nuovo, piano aperto
    ripresa.plan = ctx.plan
    esito = json.loads(dispatch(ripresa, PLAN_TOOL, {"action": "add", "steps": ["esegui: altro"]}))
    assert "error" not in esito
    assert ripresa.plan.contratto["obiettivo"] == OBIETTIVO


def test_spento_non_chiede_niente_e_toglie_il_compito_vecchio(tmp_path):
    ctx = _ctx(tmp_path, acceso=False)
    ctx.plan.contratto = {"obiettivo": OBIETTIVO, "fatto_quando": FATTO}
    assert "error" not in _piano(ctx)
    assert ctx.plan.contratto == {}
    assert "<compito>" not in render_block(ctx.plan)


def test_il_compito_sopravvive_al_disco():
    piano = Plan.from_list([{"id": "1", "text": "torre"}], {"obiettivo": OBIETTIVO, "x": "no"})
    assert piano.contratto == {"obiettivo": OBIETTIVO}
    assert Plan.from_list([], "non un dizionario").contratto == {}


def test_il_server_accende_la_riformulazione_dall_impostazione():
    assert DEFAULTS["riformula_compito"] is True


def test_i_passi_per_turno_di_serie():
    assert DEFAULTS["max_agent_loops"] == 24
