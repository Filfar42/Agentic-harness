"""Contratto del monitor fra memoria del turno e risultati del prompt corrente."""

import hashlib
import json

import pytest

from core.ciclo.avanzamento import Avanzamento, Chiamata, CHIUDI_DOPO
from core.ciclo.visibilita import VistaLetture
from core.config import Budgets
from tests.test_ciclo import _call, _gira


def lettura(inizio=1, n=5, file="a.py", **extra):
    fine = inizio + n - 1
    args = {"filepath": file, "start_line": inizio, "end_line": fine}
    testo = "\n".join(f"riga {i}" for i in range(inizio, fine + 1))
    return Chiamata(
        "read_file",
        args,
        True,
        {"filepath": file, "range": f"{inizio}-{fine}", "content": testo, **extra},
    )


def batch(*voci):
    return Chiamata(
        "read_files", {"files": [v.args for v in voci]}, True, {"files": [v.esito for v in voci]}
    )


def vista(*voci):
    return VistaLetture.dal_prompt(
        [{"role": "tool", "name": c.nome, "content": json.dumps(c.esito)} for c in voci]
    )


def test_la_vista_unisce_intervalli_e_confronta_anche_il_testo():
    av = Avanzamento()
    prima = vista(batch(lettura(1, 3), lettura(4, 4)))
    assert not av.registra_passo(1, [lettura(2, 5)], vista=prima)
    assert av.passi_visibili == 1 and av.da_avvisare
    assert av.senza_progresso == 1
    assert av.registra_passo(2, [lettura(2, 1, content="diversa")], vista=prima)
    assert not av.senza_progresso


def test_telemetria_del_monitor_sopravvive_al_taglio_delle_chiamate(monkeypatch):
    from core import session

    monkeypatch.setattr(session, "MAX_TELEMETRY_BYTES", 512)
    stats = {"passi_visibili": 2, "passi_fuori_vista": 3, "recuperi": 1}
    [turno] = session.bounded_turn_telemetry([{"calls": ["x" * 800], "monitor_letture": stats}])
    assert turno["calls_truncated"] == 1
    assert turno["monitor_letture"] == stats


def test_recupero_non_azzera_lo_stallo_e_non_si_rinnova_con_un_altro_taglio():
    av = Avanzamento()
    intera = lettura(n=180)
    assert av.registra_passo(1, [intera], vista=vista())
    for i in range(2, 11):
        assert not av.registra_passo(i, [lettura(i, 20)], vista=vista(intera))
    assert av.senza_progresso == 9
    assert not av.registra_passo(11, [lettura(10, 20)], vista=vista(lettura(10, 19)))
    assert av.recupero_in_corso and av.senza_progresso == 9 and not av.da_chiudere
    assert av.ultimo_progresso == 1
    av.registra_passo(12, [lettura(12, 21)], vista=vista())
    assert av.da_chiudere and av.recuperi == 1


@pytest.mark.parametrize(
    ("richieste", "recupero"),
    [
        ([lettura(n=81)], True),
        ([lettura(content="X" * 4001)], True),
        ([batch(lettura(1), lettura(2), lettura(3))], True),
        ([lettura(1, 50), lettura(51, 50)], True),
        ([lettura(truncated=True)], False),
        ([lettura(), Chiamata("list_files", {}, False, {})], False),
    ],
)
def test_un_batch_non_aggira_i_limiti(richieste, recupero):
    """Un file uscito dal prompt si recupera per intero una volta (20/12/2026);
    la seconda volta, senza che disco o cronologia cambino, e' un passo a vuoto.
    Letture troncate o miste non sono mai un recupero."""
    av = Avanzamento()
    av.registra_passo(1, richieste)
    av.registra_passo(2, richieste, vista=vista())
    assert av.recuperi == int(recupero)
    assert av.senza_progresso == int(not recupero)
    av.registra_passo(3, richieste, vista=vista())
    assert av.recuperi == int(recupero)
    assert av.senza_progresso == 1 + int(not recupero)


def test_dopo_un_riassunto_il_file_si_recupera_di_nuovo():
    av = Avanzamento()
    grande = lettura(n=200)
    av.registra_passo(1, [grande])
    av.registra_passo(2, [grande], vista=vista())
    av.registra_passo(3, [grande], vista=vista())
    assert av.recuperi == 1 and av.senza_progresso == 1
    av.cronologia_compattata()
    av.registra_passo(4, [grande], vista=vista())
    assert av.recuperi == 2 and av.senza_progresso == 1


def test_niente_credito_a_una_lettura_mista_o_gia_visibile():
    av = Avanzamento()
    due = batch(lettura(), lettura(file="b.py"))
    av.registra_passo(1, [due])
    av.registra_passo(2, [due], vista=vista(lettura()))
    assert av.passi_visibili == av.passi_fuori_vista == 1
    assert not av.recuperi
    av.registra_passo(3, [due], vista=vista())
    assert av.recuperi == 1


def test_il_piano_non_ricarica_il_recupero_una_scrittura_si():
    av = Avanzamento()
    av.registra_passo(1, [lettura()])
    av.registra_passo(2, [lettura()], vista=vista())
    av.registra_passo(3, [Chiamata("manage_plan", {"action": "complete"}, True, {})])
    av.registra_passo(4, [lettura()], vista=vista())
    assert av.recuperi == 1 and not av.recupero_in_corso
    av.registra_passo(5, [Chiamata("edit_file", {}, True, {"filepath": "a.py", "sha256": "abc"})])
    av.registra_passo(6, [lettura()], vista=vista())
    assert av.recuperi == 2


def test_output_compresso_troncato_o_nota_non_e_un_file_intero():
    raw = lettura().esito
    v = VistaLetture.dal_prompt(
        [
            {"role": "user", "content": json.dumps(raw)},
            {"role": "tool", "name": "read_file", "content": "non json"},
            {
                "role": "tool",
                "name": "read_file",
                "content": json.dumps(dict(raw, content="...troncato...")),
            },
            {
                "role": "tool",
                "name": "read_files",
                "content": json.dumps({"files": [dict(raw, truncated=True)]}),
            },
        ]
    )
    assert not v.righe and not v.interi


def test_sed_letterale_e_visibile_una_pipeline_ambigua_no():
    esito = {
        "returncode": 0,
        "command": "sed -n '5,9p' a.py",
        "stdout": lettura(5).esito["content"],
    }
    v = vista(Chiamata("run_command", {}, True, esito))
    av = Avanzamento()
    assert not av.registra_passo(1, [lettura(5)], vista=v)
    assert av.passi_visibili == 1
    assert not vista(
        Chiamata("run_command", {}, True, dict(esito, command="cat a.py | head"))
    ).righe


def test_cache_solo_per_file_intero_visibile_e_identico(tmp_path):
    intera = lettura(range="intero file")
    digest = hashlib.sha256(intera.esito["content"].encode()).hexdigest()[:16]
    chiave = (tmp_path / "a.py").as_posix()
    voce = (digest, 1)
    for v, atteso in [
        (vista(intera), {chiave: voce}),
        (vista(), {}),
        (vista(lettura()), {}),
        (vista(lettura(range="intero file", content="sostituito")), {}),
    ]:
        cache = {chiave: voce}
        v.limita_cache(tmp_path, cache)
        assert cache == atteso


@pytest.mark.parametrize("shell", [False, True])
def test_avviso_immediato_anche_cambiando_strumento(shell):
    av = Avanzamento()
    intera = lettura(range="intero file")
    prima = batch(intera)
    av.registra_passo(1, [prima])
    if shell:
        c = Chiamata(
            "run_command",
            {},
            True,
            {"command": "cat a.py", "returncode": 0, "stdout": intera.esito["content"]},
        )
    else:
        args = {"filepath": "a.py"}
        c = Chiamata("read_file", args, True, dict(args, status="invariato"))
    assert not av.registra_passo(2, [c], vista=vista(prima))
    assert av.da_avvisare and av.diagnosi.oggetto == "a.py"


@pytest.mark.parametrize("riduci", [True, False])
def test_ciclo_reale_con_risultati_ridotti_e_senza(tmp_path, riduci):
    # I passi si costruiscono senza mockare il monitor né la vista API.
    for f in ("a.py", "b.py"):
        (tmp_path / f).write_text("a" * 500, encoding="utf-8")
    sequenza = ["a.py", "b.py"] + ["a.py", "b.py"] * 10
    passi = [[_call("read_file", {"filepath": f}, f"c{i}")] for i, f in enumerate(sequenza)]
    eventi, messaggi, _ = _gira(
        tmp_path,
        passi,
        "leggi",
        max_steps=22,
        require_summary=False,
        budgets=Budgets(tool_result_full_window=1, tool_result_full_tokens=0) if riduci
        else Budgets(tool_result_full_window=100, tool_result_full_tokens=100_000),
    )
    fine = eventi[-1]
    assert fine.reason == "stallo"
    # Con i risultati ridotti ognuno dei due file si recupera una volta.
    recuperi = 2 * int(riduci)
    assert fine.telemetry["monitor_letture"]["recuperi"] == recuperi
    assert fine.telemetry["monitor_letture"]["senza_progresso_finali"] == CHIUDI_DOPO
    assert fine.steps == 2 + CHIUDI_DOPO + recuperi
    assert sum(m.get("rete") == "recupero_lettura" for m in messaggi) == recuperi


def test_replay_distingue_un_recupero_da_un_progresso():
    from scripts.misure_presenze import replay_monitor

    storia = [{"role": "user", "content": "analizza il codice", "ts": 0}]
    c = lettura()
    for i in range(11):
        fn = {"name": c.nome, "arguments": json.dumps(c.args)}
        chiamata = {"id": str(i), "type": "function", "function": fn}
        storia.extend(
            [
                {"role": "assistant", "content": "", "tool_calls": [chiamata], "ts": 2 * i + 1},
                {
                    "role": "tool",
                    "name": c.nome,
                    "args": c.args,
                    "tool_call_id": str(i),
                    "content": json.dumps(c.esito),
                    "ts": 2 * i + 2,
                },
            ]
        )
    r = replay_monitor(storia, 0, len(storia))
    assert r["senza_vista"]["stop"] == r["con_vista"]["stop"] == 11
    assert r["con_vista"]["avvisi"] == [2]
    assert not r["con_vista"]["recuperi"]


def test_sonda_script_conta_solo_aperture_letterali_in_lettura():
    from scripts.misure_presenze import aperture_script

    codice = "open('a'); open('b', 'w'); open('c', mode='rb'); open(variabile)"
    assert list(aperture_script(codice)) == ["a", "c"]
    assert not list(aperture_script("codice interrotto("))
