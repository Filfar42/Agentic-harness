"""Lo stato di un turno, in un oggetto solo.

Stava in una trentina di variabili locali di ``run_turn``: flag ``*_nudged``,
contatori, il budget di servizio, la fase del pensiero, la stima dei token.
Funzionava, ma per sapere se due reti potevano scattare nello stesso passo
bisognava leggere mille righe, e l'unico modo di provarne l'interazione era
far girare un turno intero. Qui lo stato e' un dato: le reti di sicurezza
(``core/ciclo/reti.py``) lo leggono, il ciclo lo aggiorna, e alla fine del
turno se ne fa un'istantanea per il turno dopo (``core/ciclo/ripresa.py``).

I due rilevatori di forma che stavano qui -- ``RipetizioniTool`` e
``RitorniDeiFile`` -- dal 07/12/2026 sono diagnosi dell'arbitro del progresso
(``core/ciclo/avanzamento.py``): contavano la forma delle chiamate per conto
loro, e scattavano anche con del lavoro vero in mezzo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .avanzamento import Avanzamento

# I tool con cui si guarda e basta. Un passo fatto solo di questi e' una mossa
# di esplorazione, e l'esplorazione e' esattamente cio' che si puo' delegare.
TOOL_ESPLORATIVI = ("read_file", "read_files", "search_files", "list_files")


@dataclass
class StatoTurno:
    """Tutto quello che il ciclo ricorda dentro un turno.

    I nomi delle reti in ``scatti`` sono quelli di ``core/ciclo/reti.py``; i
    nomi in ``solleciti`` sono quelli della telemetria (``usage["nudges"]``),
    che restano quelli di sempre perche' li leggono gli script di analisi.
    """

    max_passi: int
    max_passi_di_servizio: int
    passi_di_servizio: int = 0
    servizio_esaurito: bool = False
    # Quante volte ogni rete e' scattata (per i limiti) e con che nome e'
    # stata contata (per la telemetria). Due dizionari perche' una rete puo'
    # contare con nomi diversi: la verifica rossa conta ``verify`` o ``loop``.
    scatti: dict[str, int] = field(default_factory=dict)
    solleciti: dict[str, int] = field(default_factory=dict)
    tools_used: bool = False
    # Scritture riuscite nel turno (write_file/edit_file): la prova che la
    # rete ``senza_prova`` cerca prima di accettare "fatto".
    scritture_riuscite: int = 0
    # --- conteggi dopo i tool --------------------------------------------
    esplorazioni_di_fila: int = 0
    # Passi di fila con una sola lettura: il segnale del promemoria di batch.
    letture_singole_di_fila: int = 0
    gate_mostrato: bool = False
    # Il revisore dei casi limite gira al massimo una volta per turno.
    revisione_fatta: bool = False
    # "", "nessun_rilievo", "rilievi" o "non_conclusa".
    revisione_esito: str = ""
    # I controlli di chiusura anticipati (piano chiuso e verde) girano una
    # volta sola: dopo, restano le reti a valle della risposta.
    controlli_chiusura_fatti: bool = False
    multi_step: bool = False
    # --- generazione ------------------------------------------------------
    watchdog_fires: int = 0
    riprese_stream: int = 0
    avvisato_finestra: bool = False
    fattore_stima: float = 1.0
    compattazione_ferma_fino_a: int = 0
    phase_key: tuple[str, str] | None = None
    phase_step: int = 0
    retry_reasoning: bool = False
    # --- avanzamento ------------------------------------------------------
    avanzamento: Avanzamento = field(default_factory=Avanzamento)
    # Il monitor ha offerto l'uscita ("chiudi dicendo cosa blocca"): da qui una
    # risposta che chiude non viene piu' rimandata indietro dalle reti che
    # pretendono lavoro in piu' (verifica rossa, piano aperto, copertura).
    # Senza, l'harness offriva un'uscita e poi la murava.
    uscita_concessa: bool = False

    # --- budget di servizio ------------------------------------------------
    @property
    def servizio_disponibile(self) -> bool:
        return self.passi_di_servizio < self.max_passi_di_servizio

    def conta(self, nome: str) -> None:
        """Un sollecito in piu' nella telemetria."""
        self.solleciti[nome] = self.solleciti.get(nome, 0) + 1

    def scattata(self, rete: str) -> int:
        return self.scatti.get(rete, 0)

    def segna(self, rete: str) -> None:
        self.scatti[rete] = self.scatti.get(rete, 0) + 1

    # --- istantanea per il turno dopo -------------------------------------
    def istantanea(self, *, motivo: str, passi: int, verifiche: Any = None) -> dict[str, Any]:
        """Cio' che del turno vale la pena passare al turno successivo.

        Solo **fatti** ricostruiti dall'harness (esiti, impronte, conteggi),
        mai testo del modello: e' il criterio del progetto su cosa si puo'
        conservare, e quello della letteratura sui passaggi di consegne
        ("stato verificabile a macchina, non prosa").
        """
        falliti = [
            {"tool": nome, "argomenti": _breve(argomenti), "volte": volte}
            for nome, argomenti, volte in self.avanzamento.falliti_ripetuti()
        ]
        pendenti = []
        if verifiche is not None:
            pendenti = [v.to_dict() for v in getattr(verifiche, "pendenti", [])]
        return {
            "versione": 1,
            "motivo": motivo,
            "passi": passi,
            "verifiche_rosse": pendenti,
            "falliti": falliti[:8],
            "scritti": sorted(self.avanzamento.file_scritti())[:20],
            "solleciti": dict(self.solleciti),
            "senza_progresso": self.avanzamento.senza_progresso,
        }


def _breve(argomenti: Any, limite: int = 120) -> str:
    """Gli argomenti di una chiamata in una riga leggibile."""
    if isinstance(argomenti, str):
        try:
            dati = json.loads(argomenti)
        except (TypeError, ValueError):
            return str(argomenti)[:limite]
    else:
        dati = argomenti
    if isinstance(dati, dict):
        pezzi = []
        for chiave, valore in dati.items():
            testo = valore if isinstance(valore, str) else json.dumps(valore, ensure_ascii=False)
            if len(testo) > 60:
                testo = testo[:57] + "..."
            pezzi.append(f"{chiave}={testo}")
        return " ".join(pezzi)[:limite]
    return str(dati)[:limite]
