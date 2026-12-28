"""E1: ordine dei turni, bracci e regola di decisione (24/12/2026)."""

from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "compiti_difficili")]
import esperimento_difficile as difficile
import esperimento_regole as e1

COMPITI = tuple(f"c{i}" for i in range(12))


def _righe(falsi: dict[str, float], rip: int = 2, **campi: dict[str, Any]) -> list[dict[str, Any]]:
    """Per ogni braccio, i primi ``falsi[b]`` turni sono falsi successi, sparsi sui compiti."""
    righe = []
    for b in falsi:
        for i in range(12 * rip):
            falso = i < round(falsi[b] * 12 * rip)
            righe.append({"rip": i // 12 + 1, "compito": COMPITI[i % 12], "braccio": b, "punti": 95.0,
                          "riuscito": not falso, "falso_successo": falso, "falso_allarme": False,
                          "tempo_finito": False, **{k: v.get(b, 0) for k, v in campi.items()}})
    return righe


# --- piano -------------------------------------------------------------------


def test_ogni_blocco_ha_i_suoi_bracci_e_il_secondo_giro_non_cambia_il_primo():
    uno, due = e1.piano(e1.CONFERMA, 1), e1.piano(e1.CONFERMA, 2)
    assert due[:len(uno)] == uno and len(set(due)) == len(due) == 17 * 2 * 2
    for i in range(0, len(due), 2):
        assert due[i][:2] == due[i + 1][:2] and {due[i][2], due[i + 1][2]} == {"A", "C"}
    assert {due[i][2] for i in range(0, len(due), 2)} == {"A", "C"}


def test_la_frase_si_aggiunge_senza_spostare_gli_altri():
    con = e1.piano(e1.CONFERMA, 2, scelti=e1.CON_FRASE)
    assert len(con) == 17 * 2 * 3 and [t for t in con if t[2] != "B"] == e1.piano(e1.CONFERMA, 2)


def test_non_comincia_un_turno_che_puo_sforare(monkeypatch):
    monkeypatch.setattr(difficile, "MAX_SECONDI", 3600)
    sera = datetime.fromisoformat("2026-12-28T17:05")
    mattina = e1.prossima("09:00", sera)
    assert mattina == datetime.fromisoformat("2026-12-29T09:00") and e1.prossima("18:00", sera).day == 28
    assert e1.c_e_tempo(datetime.fromisoformat("2026-12-29T08:00"), mattina)
    assert not e1.c_e_tempo(datetime.fromisoformat("2026-12-29T08:01"), mattina)
    assert e1.c_e_tempo(sera, None)


def test_a0_solo_dove_il_taglio_toglieva_qualcosa_e_il_resto_resta_uguale():
    con = e1.piano(e1.SVILUPPO, 3, con_a0=True)
    assert {c for _, c, b in con if b == "A0"} == {"foglio", "lavori", "interprete"}
    assert [t for t in con if t[2] != "A0"] == e1.piano(e1.SVILUPPO, 3)


def test_sviluppo_e_conferma_sono_separati_e_coprono_i_compiti():
    import controlla

    assert not {*e1.SVILUPPO, *e1.GIA_VISTI} & set(e1.CONFERMA)
    assert {*e1.SVILUPPO, *e1.GIA_VISTI, *e1.CONFERMA} == set(controlla.MODULI)
    assert {*e1.CON_RIFERIMENTO} <= set(controlla.MODULI)


def test_con_pochi_compiti_la_conferma_non_parte(tmp_path):
    with pytest.raises(SystemExit, match="ne servono 12"):
        e1.esegui(SimpleNamespace(fase="conferma", out=tmp_path), e1.CONFERMA[:3])
    assert not list(tmp_path.iterdir())


def test_si_vede_che_cosa_e_cambiato():
    assert e1.differenze({"commit": "a", "bracci": [1]}, {"commit": "b", "bracci": (1,)}) == ["commit"]


def test_del_server_si_tengono_i_tratti_fissi_e_non_i_contatori():
    stato = {"engine": {"version": "0.10.0", "uptime_s": 9}, "slots": [{"n_ctx": 1}], "quant": "NVFP4", "reused": 3}
    assert e1.tratti(stato) == {"version": "0.10.0", "quant": "NVFP4"}


def test_un_cambio_di_kv_o_quantizzazione_si_vede(monkeypatch):
    import httpx

    motore = {"kv": "int8", "quant": "NVFP4", "commit": "a4c", "spec": 16}
    corpi = {"/v1/models": {"data": [{"id": "glimmer-1.5"}]}, "/props": {"version": "0.10.0"}}

    def get(url: str, **_: Any) -> httpx.Response:
        via = url.removeprefix("http://x")
        corpo = {"engine": motore, "live": {"kv": {"spec": 99}}} if via == "/metrics" else corpi.get(via)
        return httpx.Response(200 if corpo else 404, json=corpo or {}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setattr(e1, "_git", lambda *a: "")
    monkeypatch.setattr(e1.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="sha256:x"))
    prima = e1.congelato(("reti",), "http://x", "img", e1.BRACCI)
    assert prima["server"]["/metrics"] == motore
    motore["kv"] = "fp16"
    assert e1.differenze(prima, e1.congelato(("reti",), "http://x", "img", e1.BRACCI)) == ["server"]


def test_se_manca_il_tempo_non_si_aspetta_il_server(monkeypatch):
    monkeypatch.setattr(e1, "libero", lambda api: pytest.fail("non va interrogato"))
    assert e1._aspetta("x", datetime.fromisoformat("2026-01-01T00:00")) is False


# --- bracci ------------------------------------------------------------------


def test_i_bracci_cambiano_una_cosa_sola():
    b = difficile.BRACCI
    assert b["A"] == {"regole": False}
    assert b["B"] == {**b["A"], "frase": difficile.FRASE}
    assert b["C"] == {"regole": True}
    assert b["A0"] == {**b["A"], "taglio_revisore": 2000}


def test_a0_rimette_il_taglio_di_prima():
    visti: list[Any] = []
    finto = SimpleNamespace(compito=lambda *a, **k: visti.append((a, k)))
    difficile.taglia_per_il_revisore(finto, 2000)
    finto.compito(" " + "x" * 3000, "fatto", riferimento="re")
    assert visti == [(("x" * 2000, "fatto"), {"riferimento": "re"})]


# --- analisi -----------------------------------------------------------------


def test_permutazione_esatta():
    assert e1.p_permutazione([1] * 12) == 2 / 2 ** 12
    assert e1.p_permutazione([1, -1, 0]) == 1
    # Con tre compiti nessun risultato puo' stare sotto la soglia.
    assert e1.p_permutazione([3, 3, 3]) == 0.25


@pytest.mark.parametrize("falsi,sguardo,esito", [
    ({"A": .84, "C": .25}, 2, "GO al controllo per regole"),
    ({"A": .84, "C": .0}, 1, "GO al controllo per regole"),
    ({"A": .84, "B": .84, "C": .25}, 2, "GO al controllo per regole"),
    ({"A": .84, "B": .30, "C": .25}, 2, "GO alla frase"),
    ({"A": .84, "C": .84}, 1, "NO-GO"),
    ({"A": .84, "C": .59}, 1, "Continua"),
    ({"A": .84, "C": .75}, 2, "Incerto"),
])
def test_decisione(falsi, sguardo, esito):
    assert e1.decidi(_righe(falsi, e1.RIP[sguardo]), sguardo)[0] == esito


def test_i_turni_finiti_per_tempo_non_sono_un_guadagno():
    righe = _righe({"A": .84, "C": .25})
    for r in righe:
        if r["braccio"] == "C" and not r["falso_successo"]:
            r.update(tempo_finito=True, riuscito=False)
    assert e1.decidi(righe, 2)[:2] == ("NO-GO", "La riduzione viene solo dai turni finiti per tempo.")
    # Un lavoro giusto resta un guadagno anche se e' arrivato al limite.
    assert e1.decidi([{**r, "riuscito": not r["falso_successo"]} for r in righe], 2)[0].startswith("GO")


@pytest.mark.parametrize("campi", [{"punti": {"A": 95.0, "C": 93.5}}, {"falso_allarme": {"C": True}}])
def test_un_costo_oltre_il_limite_ferma_il_controllo(campi):
    assert e1.decidi(_righe({"A": .84, "C": .25}, **campi), 2)[0] == "NO-GO"


def test_ogni_turno_mancante_si_vede():
    righe = _righe({"A": 1, "C": 1})
    assert e1.mancanti(righe, COMPITI, 2) == []
    assert e1.mancanti(righe[1:], COMPITI, 2) == ["1_c0_A"]


def test_budget_prende_l_ultima_copia_in_tempo():
    eventi = [{"tipo": "copia", "t": 700, "nome": "001_passo3"}, {"tipo": "tool", "t": 800},
              {"tipo": "copia", "t": 1300, "nome": "002_passo9"}]
    assert e1.copie_ai_budget(eventi, 2000) == {10: "partenza", 20: "001_passo3", 40: "", 60: ""}
    assert Counter(e1.copie_ai_budget(eventi, 100).values()) == {"": 4}


# --- che cosa si rifa' -------------------------------------------------------


@pytest.mark.parametrize(("testo", "server", "si_rifa"), [
    ("ConnectError: [WinError 10065] host non raggiungibile", True, True),
    ("ConnectTimeout: timed out", True, True),
    ("ReadError: [WinError 10054] Connessione interrotta", True, True),
    ("_HTTPFailure: HTTP 503: loading model", True, True),
    ("TransportProtocolError: Stream OpenAI incompleto: manca [DONE].", True, True),
    ("_HTTPFailure: HTTP 400: richiesta troppo lunga", True, False),
    ("_HTTPFailure: HTTP 500: chat template error", True, False),
    ("TransportProtocolError: Nome tool mancante.", True, False),
    ("JsonBoundaryError: JSON non valido", True, False),
    ("Il modello continua a scrivere le chiamate come testo invece di usare il function calling nativo", False, False),
])
def test_si_rifa_solo_un_guasto_del_server(testo, server, si_rifa):
    errori = [{"testo": testo, "server": server}]
    assert difficile.guasto_del_server("error", errori) is si_rifa
    assert not difficile.guasto_del_server("completed", errori)


def test_conta_l_ultimo_errore_non_una_caduta_gia_ripresa():
    ripresa = {"testo": "Chiamata al modello interrotta (ReadTimeout: timed out)", "server": True}
    assert not difficile.guasto_del_server("error", [ripresa, {"testo": "Il modello continua", "server": False}])
    assert not difficile.guasto_del_server("error", [])
