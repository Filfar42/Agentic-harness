"""E1: ordine dei turni, bracci e regola di decisione (24/12/2026)."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / "compiti_difficili")]
import esperimento_difficile as difficile
import esperimento_regole as e1

COMPITI = tuple(f"c{i}" for i in range(12))


def _righe(falsi: dict[str, float], rip: int = 3, **campi: dict[str, Any]) -> list[dict[str, Any]]:
    """Per ogni braccio, i primi ``falsi[b]`` turni sono falsi successi, sparsi sui compiti."""
    righe = []
    for b in e1.BRACCI:
        for i in range(12 * rip):
            falso = i < round(falsi[b] * 12 * rip)
            righe.append({"rip": i // 12 + 1, "compito": COMPITI[i % 12], "braccio": b, "punti": 95.0,
                          "riuscito": not falso, "falso_successo": falso, "falso_allarme": False,
                          "tempo_finito": False, **{k: v.get(b, 0) for k, v in campi.items()}})
    return righe


# --- piano -------------------------------------------------------------------


def test_ogni_blocco_ha_tutti_i_bracci_e_l_estensione_non_cambia_i_primi():
    tre, cinque = e1.piano(e1.SVILUPPO, 3), e1.piano(e1.SVILUPPO, 5)
    assert cinque[:len(tre)] == tre and len(set(cinque)) == len(cinque) == 7 * 5 * 3
    for i in range(0, len(tre), 3):
        blocco = tre[i:i + 3]
        assert len({t[:2] for t in blocco}) == 1 and {t[2] for t in blocco} == set(e1.BRACCI)
    assert len({tuple(t[2] for t in tre[i:i + 3]) for i in range(0, len(tre), 3)}) > 1


def test_a0_solo_dove_il_taglio_toglieva_qualcosa_e_il_resto_resta_uguale():
    con = e1.piano(e1.SVILUPPO, 3, con_a0=True)
    assert {c for _, c, b in con if b == "A0"} == {"foglio", "lavori", "interprete"}
    assert [t for t in con if t[2] != "A0"] == e1.piano(e1.SVILUPPO, 3)


def test_sviluppo_e_conferma_sono_separati_e_coprono_i_compiti():
    import controlla

    assert not set(e1.SVILUPPO) & set(e1.CONFERMA)
    assert {*e1.SVILUPPO, *e1.CONFERMA} == set(controlla.MODULI)
    assert {*e1.CON_RIFERIMENTO} <= set(controlla.MODULI)


def test_con_pochi_compiti_la_conferma_non_parte(tmp_path):
    with pytest.raises(SystemExit, match="ne servono 12"):
        e1.esegui(SimpleNamespace(fase="conferma", out=tmp_path), e1.CONFERMA[:3])
    assert not list(tmp_path.iterdir())


def test_si_vede_che_cosa_e_cambiato():
    assert e1.differenze({"commit": "a", "bracci": [1]}, {"commit": "b", "bracci": (1,)}) == ["commit"]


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


def test_holm():
    assert e1.holm([0.01, 0.04]) == [0.02, 0.04]
    assert e1.holm([0.03, 0.02]) == [0.04, 0.04]


@pytest.mark.parametrize("falsi,sguardo,esito", [
    ({"A": .84, "B": .84, "C": .25}, 1, "GO al controllo per regole"),
    ({"A": .84, "B": .30, "C": .25}, 1, "GO alla frase"),
    ({"A": .84, "B": .84, "C": .84}, 1, "NO-GO"),
    ({"A": .84, "B": .84, "C": .75}, 1, "Incerto"),
    ({"A": .84, "B": .84, "C": .75}, 2, "Incerto"),
])
def test_decisione(falsi, sguardo, esito):
    avuto, perche, _ = e1.decidi(_righe(falsi, e1.RIP[sguardo]), sguardo)
    assert avuto == esito
    assert ("sola estensione" in perche) is (esito == "Incerto" and sguardo == 1)


def test_i_turni_finiti_per_tempo_non_sono_un_guadagno():
    righe = _righe({"A": .84, "B": .84, "C": .25})
    for r in righe:
        r["tempo_finito"] = r["braccio"] == "C" and not r["falso_successo"]
    assert e1.decidi(righe, 1)[:2] == ("NO-GO", "La riduzione viene solo dai turni finiti per tempo.")


@pytest.mark.parametrize("campi", [{"punti": {"A": 95.0, "B": 95.0, "C": 93.5}}, {"falso_allarme": {"C": True}}])
def test_un_costo_oltre_il_limite_ferma_il_controllo(campi):
    assert e1.decidi(_righe({"A": .84, "B": .84, "C": .25}, **campi), 1)[0] == "NO-GO"


def test_ogni_turno_mancante_si_vede():
    righe = _righe({"A": 1, "B": 1, "C": 1})
    assert e1.mancanti(righe, COMPITI, 3) == []
    assert e1.mancanti(righe[1:], COMPITI, 3) == ["1_c0_A"]


def test_budget_prende_l_ultima_copia_in_tempo():
    eventi = [{"tipo": "copia", "t": 700, "nome": "001_passo3"}, {"tipo": "tool", "t": 800},
              {"tipo": "copia", "t": 1300, "nome": "002_passo9"}]
    assert e1.copie_ai_budget(eventi, 2000) == {10: "partenza", 20: "001_passo3", 40: "", 60: ""}
    assert Counter(e1.copie_ai_budget(eventi, 100).values()) == {"": 4}
