"""Le impostazioni contro i limiti del server (``core/limiti.py``).

Il caso vero del 16/12/2026: harness a 1.048.576, Basalt a 131.072, risposta
massima 65.536, tetto assoluto tolto. Basalt rifiutava con 400 a 65.894 token
di prompt, mentre la compattazione al 75% aspettava ~98.000.
"""

from __future__ import annotations

from dataclasses import dataclass

from core import agent as agent_mod
from core import backend as backend_mod
from core import limiti
from core.config import GenParams


def test_caso_basalt_compatta_prima_del_muro():
    lim = limiti.analizza(
        num_ctx=1_048_576, max_tokens=65_536, soglia=0.75, tetto=0,
        finestra_server=131_072,
    )
    assert lim.finestra == 131_072
    assert lim.soglia_voluta == 98_304
    # prompt + risposta massima devono starci
    assert lim.soglia_effettiva + 65_536 <= 131_072
    assert lim.soglia_effettiva >= 131_072 - 65_536 - limiti.MARGINE_FINESTRA - 1
    chiavi = {a.chiave for a in lim.avvisi}
    assert chiavi == {"num_ctx", "compact_threshold"}


def test_niente_avvisi_quando_tutto_sta():
    lim = limiti.analizza(
        num_ctx=131_072, max_tokens=16_384, soglia=0.75, tetto=32_768,
        finestra_server=131_072,
    )
    assert lim.avvisi == []
    assert lim.tetto_effettivo == 32_768
    assert lim.soglia_effettiva == lim.soglia_voluta == 32_768


def test_tetto_che_scatta_gia_prima_resta_com_e():
    # 50.000 + 65.536 < 131.072: il tetto impostato basta.
    assert limiti.tetto_compattazione_effettivo(131_072, 65_536, 50_000) == 50_000
    # 0 = nessun tetto, e la percentuale basta: resta 0.
    assert limiti.tetto_compattazione_effettivo(131_072, 8_192, 0) == 0


def test_tetto_troppo_alto_viene_abbassato_e_la_colpa_e_del_tetto():
    lim = limiti.analizza(
        num_ctx=131_072, max_tokens=65_536, soglia=0.75, tetto=90_000,
        finestra_server=None,
    )
    assert [a.chiave for a in lim.avvisi] == ["compact_max_tokens"]
    assert lim.soglia_effettiva + 65_536 <= 131_072


def test_soglia_diversa_da_quella_di_serie():
    # Con soglia 0,9 il tetto va scalato: il trigger e' soglia * tetto / 0,75.
    tetto = limiti.tetto_compattazione_effettivo(131_072, 65_536, 0, soglia=0.9)
    assert limiti.soglia_in_token(131_072, tetto, 0.9) <= 131_072 - 65_536


def test_risposta_piu_grande_della_finestra_e_un_errore():
    lim = limiti.analizza(
        num_ctx=1_048_576, max_tokens=131_072, soglia=0.75, tetto=0,
        finestra_server=65_536,
    )
    gravi = [a for a in lim.avvisi if a.livello == "error"]
    assert [a.chiave for a in gravi] == ["max_tokens"]
    # la compattazione non scende sotto un quarto della finestra
    assert lim.soglia_effettiva >= 65_536 * limiti.MIN_FRAZIONE_PROMPT - 1


def test_compattazione_spenta_niente_avviso_sulla_soglia():
    lim = limiti.analizza(
        num_ctx=131_072, max_tokens=65_536, soglia=0.75, tetto=0,
        finestra_server=131_072, compact_history=False,
    )
    assert all(a.chiave != "compact_threshold" for a in lim.avvisi)


# --- fattore di stima fra un turno e l'altro ---------------------------------


def test_fattore_ripreso_dall_ultimo_passo():
    msgs = [
        {"role": "user", "content": "x"},
        {"role": "assistant", "think": {"fattore_stima": 1.12}},
        {"role": "tool", "content": "y"},
        {"role": "assistant", "think": {"fattore_stima": 1.173}},
        {"role": "user", "content": "come avvio il software"},
    ]
    assert agent_mod.fattore_dalla_cronologia(msgs) == 1.173


def test_fattore_senza_storia_e_assurdo_tagliato():
    assert agent_mod.fattore_dalla_cronologia([]) is None
    assert agent_mod.fattore_dalla_cronologia(
        [{"role": "assistant", "think": {"fattore_stima": 9.0}}]
    ) == agent_mod.FATTORE_STIMA_MAX


def test_col_fattore_ripreso_il_primo_passo_non_sfonda():
    """Il primo passo del turno che e' fallito: 56.110 stimati, 65.894 veri."""
    stimati = 56_110
    fattore = 1.173
    # Con fattore 1 il tetto restava 65.536 e il server rifiutava.
    msgs = [{"role": "user", "content": "x" * int(stimati * 3.6)}]
    stima = agent_mod.estimate_messages_tokens(msgs)
    tetto_1, _ = agent_mod.tetto_per_la_finestra(msgs, 131_072, 65_536, fattore=1.0)
    tetto_f, _ = agent_mod.tetto_per_la_finestra(msgs, 131_072, 65_536, fattore=fattore)
    assert tetto_f < tetto_1
    assert stima * fattore + tetto_f <= 131_072


# --- il 400 di Basalt e di llama-server ---------------------------------------

BASALT = (
    '{"error":{"message":"request exceeds the context window: prompt (65894 tokens) '
    '+ max tokens (65536) exceeds the context (131072); requests are never truncated. '
    'Send a smaller max_tokens (at most 65170 here), or start the server with '
    '--fit-max-tokens"}}'
)
LLAMA = (
    '{"error":{"code":400,"message":"the request exceeds the available context size",'
    '"type":"exceed_context_size_error","n_prompt_tokens":70000,"n_ctx":131072}}'
)


def test_spazio_dal_rifiuto():
    assert backend_mod.spazio_dal_rifiuto(BASALT) == 65_170
    assert backend_mod.spazio_dal_rifiuto(LLAMA) == 61_071
    assert backend_mod.spazio_dal_rifiuto('{"error":"model not found"}') is None
    assert backend_mod.spazio_dal_rifiuto("") is None


@dataclass
class _Ok:
    pass


def test_il_backend_riprova_con_la_risposta_ristretta(monkeypatch):
    be = backend_mod.OpenAICompatBackend("http://x", api_key="", timeout_s=5.0)
    inviati: list[int] = []

    def tentativo(payload, should_stop, deadline):
        inviati.append(payload["max_tokens"])
        if payload["max_tokens"] > 65_170:
            raise backend_mod._HTTPFailure(400, BASALT)
        yield _Ok()

    monkeypatch.setattr(be, "_openai_attempt", tentativo)
    monkeypatch.setattr(be, "_impara_livelli", lambda *a, **k: False)
    eventi = list(be._tentativo([{"role": "user", "content": "x"}], None,
                                GenParams(model="m", max_tokens=65_536), None, 0.0))
    assert inviati == [65_536, 65_170]
    assert len(eventi) == 1


def test_il_backend_non_riprova_all_infinito(monkeypatch):
    be = backend_mod.OpenAICompatBackend("http://x", api_key="", timeout_s=5.0)
    inviati: list[int] = []

    def tentativo(payload, should_stop, deadline):
        inviati.append(payload["max_tokens"])
        raise backend_mod._HTTPFailure(400, BASALT.replace("65170", "100"))
        yield  # pragma: no cover

    monkeypatch.setattr(be, "_openai_attempt", tentativo)
    monkeypatch.setattr(be, "_impara_livelli", lambda *a, **k: False)
    try:
        list(be._tentativo([], None, GenParams(model="m", max_tokens=65_536), None, 0.0))
    except backend_mod._HTTPFailure:
        pass
    else:  # pragma: no cover
        raise AssertionError("doveva arrivare l'errore")
    # 100 e' sotto il minimo utile: nessun secondo giro
    assert inviati == [65_536]
