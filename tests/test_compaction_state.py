"""Checkpoint incrementali: lo stato aperto non dipende dal recupero lessicale."""

from __future__ import annotations

import copy
import json

import pytest

from core import agent, compaction
from core.config import GenParams, budgets_for
from tests.test_aux_inference import ControlledBackend
from tests.test_compattazione import FintoBackend, cronologia, scrittura


def _compatta(msgs, backend, **kwargs):
    return agent.compatta_cronologia(
        msgs, backend=backend, params=GenParams(num_ctx=8192), budgets=budgets_for(8192),
        strip_thinking=True, **kwargs,
    )


def _continua(msgs, inizio):
    for i in range(inizio, inizio + 14):
        msgs += scrittura(f"c{i}", f"new_{i}.py", "x" * 4000)


def _ultimo(msgs):
    return next(m for m in reversed(msgs) if m["role"] == "summary")


def test_stato_omesso_dal_nuovo_riassunto_sopravvive_a_tre_checkpoint():
    msgs = cronologia(14)
    msgs[1]["tool_calls"][0]["function"]["arguments"] = json.dumps({
        "filepath": "OLD_RAW_MARKER.py", "content": "x" * 4000,
    })
    be = FintoBackend(
        "FATTO: vecchio lavoro completato\nAPERTO: verificare CHECKSUM_ZIRCONE\n"
        "VINCOLI: preservare i terminatori CRLF",
    )
    assert _compatta(msgs, be)
    stato = _ultimo(msgs)["active_state"]
    be.testo = "FATTO: altri moduli creati"
    for inizio in (14, 28):
        _continua(msgs, inizio)
        assert _compatta(msgs, be)
        inviato = be.chiamate[-1][0][1]["content"]
        assert "CHECKSUM_ZIRCONE" in inviato and "CRLF" in inviato
        assert "OLD_RAW_MARKER" not in inviato
        # Senza archivio il riassunto precedente entra nel nuovo, o si perde.
        assert "vecchio lavoro completato" in be.chiamate[1][0][1]["content"]
        assert _ultimo(msgs)["active_state"] == stato
        api = agent.build_api_messages(msgs, system_prompt="SYS", env_header=None)
        assert "CHECKSUM_ZIRCONE" in json.dumps(api)


def test_aperto_risolto_testualmente_non_risorge_alla_compattazione_successiva():
    msgs = cronologia(14)
    be = FintoBackend("APERTO: verificare CHECKSUM_ZIRCONE")
    assert _compatta(msgs, be)
    _continua(msgs, 14)
    be.testo = "FATTO: verificare CHECKSUM_ZIRCONE\nAPERTO: nessuno"
    assert _compatta(msgs, be)
    assert _ultimo(msgs)["active_state"] == ""
    _continua(msgs, 28)
    be.testo = "FATTO: moduli creati"
    assert _compatta(msgs, be)
    assert "[STATO ATTIVO PRECEDENTE" not in be.chiamate[-1][0][1]["content"]
    assert _ultimo(msgs)["active_state"] == ""


def test_un_nuovo_aperto_non_cancella_quelli_omessi():
    stato = compaction.stato_attivo(
        "APERTO:\n- prima verifica\nVINCOLI: mantenere CRLF",
        "APERTO:\n- seconda verifica\n- prima verifica",
    )
    assert stato.count("prima verifica") == 1
    assert "seconda verifica" in stato and "mantenere CRLF" in stato


def test_vincoli_e_aperti_stanno_una_volta_sola_nel_messaggio():
    msgs = cronologia(14)
    be = FintoBackend(
        "FATTO:\n- modulo creato\nVINCOLI:\n- mantenere CRLF\n\nAPERTO:\n- verificare TLS\nSCOPERTO:\n- porta 8443",
    )
    assert _compatta(msgs, be)
    testo = _ultimo(msgs)["content"]
    assert testo.count("mantenere CRLF") == testo.count("verificare TLS") == 1
    assert testo.index("<stato_attivo>") < testo.index("mantenere CRLF")
    assert "modulo creato" in testo and "porta 8443" in testo
    # Al giro dopo lo stato si ritrova, anche dagli aperti che il modello non ripete.
    _continua(msgs, 14)
    be.testo = "FATTO:\n- altro modulo"
    assert _compatta(msgs, be)
    assert _ultimo(msgs)["content"].count("verificare TLS") == 1


def test_senza_stato_aperto_il_riassunto_resta_intero():
    testo = "FATTO: tutto\nAPERTO: nessuno"
    assert testo in compaction.render_messaggio(testo, [], stato=compaction.stato_attivo(testo))


def test_formati_markdown_e_intestazioni_conservano_lo_stato():
    testo = (
        "**SCOPERTO:** una cosa gia' nota\n**APERTO:**\n- verificare TLS\n"
        "### VINCOLI\n- non cambiare ABI\nFATTO: concluso altro lavoro\n"
    )
    stato = compaction.stato_attivo(testo)
    assert "verificare TLS" in stato and "non cambiare ABI" in stato
    assert "concluso altro" not in stato and "gia' nota" not in stato


def test_uno_stato_troppo_lungo_si_abbrevia_e_lo_dice():
    msgs = cronologia(14)
    dettaglio = "VINCOLI:\n" + "\n".join(f"- vincolo {i}: " + "x" * 100 for i in range(60))
    assert _compatta(msgs, FintoBackend(dettaglio))
    stato = _ultimo(msgs)["active_state"]
    assert len(stato) <= compaction.MAX_STATO_ATTIVO_CHARS
    *punti, avviso = stato.splitlines()
    assert "Stato abbreviato" in avviso
    assert all(p == "VINCOLI:" or p.endswith("x" * 100) for p in punti), "i punti tenuti sono interi"


def test_i_vincoli_lunghi_di_glimmer_ci_stanno():
    """2.619 caratteri: prima, senza archivio, la compattazione rinunciava."""
    msgs = cronologia(14)
    assert _compatta(msgs, FintoBackend("VINCOLI:\n" + "\n".join("- " + "v" * 85 for _ in range(30))))
    assert "abbreviato" not in _ultimo(msgs)["active_state"]


def test_un_vecchio_riassunto_senza_voci_entra_nel_nuovo():
    msgs = cronologia(14)
    be = FintoBackend()
    assert _compatta(msgs, be)
    # Un riassunto cosi' oggi viene rifiutato, ma le sessioni salvate possono averlo.
    _ultimo(msgs).update(content="Ricorda LEGACY_PENDING_MARKER prima della consegna.", active_state="")
    _continua(msgs, 14)
    be.testo = "FATTO: nuovo lavoro"
    assert _compatta(msgs, be)
    assert "LEGACY_PENDING_MARKER" in be.chiamate[-1][0][1]["content"]


@pytest.mark.parametrize("ending", ["cancel", "close_cancel"])
def test_stop_durante_riassunto_non_modifica_la_cronologia(ending):
    msgs = cronologia(14)
    prima = copy.deepcopy(msgs)
    be = ControlledBackend(ending)
    def stop():
        return be.stopped
    assert _compatta(msgs, be, should_stop=stop) is None
    assert msgs == prima
    assert be.calls[0][3] is stop and be.closed


def test_stop_gia_richiesto_non_avvia_compattazione():
    be = ControlledBackend()
    assert _compatta(cronologia(14), be, should_stop=lambda: True) is None
    assert not be.calls


def test_risposte_umane_effettive_restano_specifica_testuale():
    messaggi = [
        {"role": "user", "content": "crea il report"},
        {"role": "tool", "name": "ask_user_question", "answered": True,
         "content": json.dumps({"question": "quale formato?", "user_answer": "Solo JSON, niente CSV"})},
        {"role": "tool", "name": "ask_user_question",
         "content": json.dumps({"user_answer": "risposta inventata"})},
    ]
    assert compaction.richieste_utente(messaggi) == ["crea il report", "Solo JSON, niente CSV"]


def test_esito_breve_non_taglia_json_ne_handle_lunghi():
    handle = ".deposito/" + "sorgente_" * 60 + ".txt"
    originale = {
        "esito": "FALLITO", "returncode": 1, "stdout_deposito": handle,
        "stderr_deposito": handle.replace(".txt", "-err.txt"), "sha256": "f" * 64,
        "error": "problema " * 1000, "stderr": "diagnostica " * 1000,
    }
    breve = json.loads(compaction._esito_breve(json.dumps(originale)))
    for key in ("esito", "returncode", "stdout_deposito", "stderr_deposito", "sha256"):
        assert breve[key] == originale[key]
    assert "problema" in breve["error"] and len(breve["error"]) < 400
    assert len(breve["stderr"]) <= 300
