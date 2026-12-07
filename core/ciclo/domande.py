"""Le domande all'utente: il turno si sospende e riprende con la risposta."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from typing import Any

from ..strumenti.nomi import ASK_USER_TOOL


# ---------------------------------------------------------------------------
# Domande all'utente: sospensione e ripresa
# ---------------------------------------------------------------------------


def pending_question(ui_messages: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    """La domanda in attesa di risposta, se il turno e' sospeso.

    E' l'unico stato che serve per riprendere: essendo scritto dentro
    ``ui_messages``, viene salvato su disco e sopravvive al riavvio dell'app o
    al passaggio a un'altra conversazione e ritorno.
    """
    if not ui_messages:
        return None
    last = ui_messages[-1]
    if last.get("role") == "pending_question":
        return last
    return None


def resume_with_answer(
    ui_messages: list[dict[str, Any]], answer: str | list[str]
) -> bool:
    """Converte la domanda in sospeso nel risultato del tool.

    Dopo questa chiamata basta rilanciare :func:`run_turn`: la risposta e' gia'
    in cronologia come risultato di ``ask_user_question`` e il modello riparte
    da li'.
    """
    question = pending_question(ui_messages)
    if question is None:
        return False

    if isinstance(answer, list):
        text = ", ".join(str(a).strip() for a in answer if str(a).strip())
    else:
        text = str(answer).strip()
    if not text:
        return False

    ui_messages.pop()
    if question.get("kind") == GATE_PIANO:
        # Il cancello sul piano non nasce da una chiamata del modello: non c'e'
        # nessuna tool_call scoperta da chiudere, e inventarle un risultato
        # lascerebbe in cronologia un tool_call_id che nessuno ha mai emesso --
        # cosa che diversi chat template rifiutano. La risposta rientra come
        # messaggio dell'utente, che e' quello che e'.
        ui_messages.append(
            {
                "role": "user",
                # La marca resta sul messaggio di risposta: al turno successivo
                # la domanda in sospeso non c'e' piu', ed e' l'unico modo di
                # sapere che il cancello si e' gia' aperto una volta.
                "kind": GATE_PIANO,
                "content": (
                    f"Ho letto il piano. {text}\n"
                    "Se ti ho chiesto una correzione, riscrivilo con "
                    "manage_plan action='set' prima di lavorare; altrimenti "
                    "vai avanti senza ripianificare."
                ),
                "ts": time.time(),
            }
        )
        return True
    ui_messages.append(
        {
            "role": "tool",
            "tool_call_id": question.get("tool_call_id", ""),
            "name": ASK_USER_TOOL,
            "content": json.dumps(
                {"user_answer": text, "question": question.get("question", "")},
                ensure_ascii=False,
            ),
            "args": {"question": question.get("question", "")},
            "duration_s": 0.0,
            "ok": True,
            "answered": True,
            "ts": time.time(),
        }
    )
    return True


# Marca la domanda che apre il cancello sul piano. Serve alla ripresa, che deve
# trattarla diversamente da una ask_user_question vera.
GATE_PIANO = "gate_piano"

# Da quanti punti in su il piano vale una lettura prima di partire. Sotto, il
# lavoro e' abbastanza corto che rifarlo costa meno che interromperlo; sopra,
# un piano storto si paga per venti o trenta passi, e correggerlo adesso costa
# dieci secondi. La soglia sta qui e non nelle impostazioni perche' non e' una
# preferenza: e' il punto in cui l'aritmetica cambia segno.
PUNTI_PER_IL_CANCELLO = 6
