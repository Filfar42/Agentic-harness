"""Le impostazioni contro i limiti veri del server.

Tre numeri dell'harness -- finestra (``num_ctx``), risposta massima
(``max_tokens``) e soglia di compattazione (``compact_threshold`` +
``compact_max_tokens``) -- si scelgono uno per uno, ma il server li deve
soddisfare **insieme**: il prompt e la risposta stanno nella stessa finestra,
e la finestra la fissa il server al lancio (``-c`` su llama-server,
``max-context`` su Basalt), non la richiesta.

Il caso che ha fatto nascere questo modulo, 16/12/2026: finestra impostata a
1.048.576, Basalt avviato a 131.072, risposta massima 65.536, tetto assoluto
tolto. La finestra si adeguava al server, ma la compattazione al 75% scattava
a ~98.000 token di prompt, e gia' a 65.894 Basalt rifiutava la richiesta
(``prompt + max tokens exceeds the context``). Nessuna delle tre impostazioni
era sbagliata da sola; insieme non erano soddisfacibili, e niente lo diceva.

Qui stanno due cose:

* ``tetto_compattazione_effettivo``: il tetto che il ciclo usa davvero, cioe'
  il minimo fra quello impostato e quello che lascia posto alla risposta;
* ``analizza``: lo stesso conto raccontato, per il menu, per la schermata di
  prontezza e per il log di avvio. Una funzione sola, cosi' cio' che si
  mostra e' cio' che il ciclo fa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import HISTORY_COMPACT_THRESHOLD

# La stima dei token non e' il tokenizer: un margine fra il prompt stimato e la
# parete. Vive qui perche' serve sia al tetto per passo (``agent``) sia alla
# soglia di compattazione effettiva; ``agent.MARGINE_FINESTRA`` e' questo.
MARGINE_FINESTRA = 768

# Sotto questa frazione della finestra la compattazione non si abbassa per far
# posto alla risposta: con una risposta massima grande quasi quanto la finestra
# si compatterebbe a ogni passo. Li' decide il tetto per passo, che restringe
# la risposta, e l'avviso dice di abbassare ``max_tokens``.
MIN_FRAZIONE_PROMPT = 0.25


def _tok(n: float) -> str:
    """Un numero di token all'italiana: 65.536."""
    return f"{int(n):,}".replace(",", ".")


def spazio_per_il_prompt(num_ctx: int, max_tokens: int) -> int:
    """Quanto puo' essere lungo il prompt lasciando intera la risposta massima."""
    if num_ctx <= 0:
        return 0
    if max_tokens <= 0:
        return num_ctx
    return max(int(num_ctx - max_tokens - MARGINE_FINESTRA), int(num_ctx * MIN_FRAZIONE_PROMPT))


def soglia_in_token(num_ctx: int, tetto: int, soglia: float) -> int:
    """A quanti token di prompt scatta la compattazione con questi valori.

    E' lo stesso conto di ``agent``: pressione = prompt / finestra efficace,
    e la finestra efficace e' ``min(num_ctx, tetto / 0,75)``.
    """
    if num_ctx <= 0:
        return 0
    finestra = num_ctx if tetto <= 0 else min(num_ctx, tetto / HISTORY_COMPACT_THRESHOLD)
    return int(finestra * soglia)


def tetto_compattazione_effettivo(
    num_ctx: int, max_tokens: int, tetto: int, soglia: float = HISTORY_COMPACT_THRESHOLD,
) -> int:
    """Il tetto da usare perche' la compattazione scatti **prima** del muro.

    Il muro e' ``num_ctx - max_tokens``: oltre, la richiesta o viene rifiutata
    (Basalt, 400) o parte con la risposta ristretta dal tetto per passo -- che
    con il pensiero alto vuol dire tagliata. Se il tetto impostato scatta gia'
    prima, resta com'e' (anche 0, "nessun tetto"); se no si abbassa quanto
    basta. ``num_ctx`` e' la finestra gia' adeguata al server.
    """
    if num_ctx <= 0 or soglia <= 0:
        return tetto
    spazio = spazio_per_il_prompt(num_ctx, max_tokens)
    if soglia_in_token(num_ctx, tetto, soglia) <= spazio:
        return tetto
    return max(1, int(spazio * HISTORY_COMPACT_THRESHOLD / soglia))


@dataclass
class Avviso:
    """Un valore che il server non puo' rispettare, o che ne cambia un altro."""

    chiave: str
    livello: str        # "warn" | "error"
    testo: str

    def come_dict(self) -> dict[str, Any]:
        return {"chiave": self.chiave, "livello": self.livello, "testo": self.testo}


@dataclass
class Limiti:
    """Le impostazioni come il ciclo le usera' davvero, e perche'."""

    finestra_server: int | None
    finestra: int
    max_tokens: int
    soglia_voluta: int          # token di prompt a cui si compatterebbe da impostazioni
    soglia_effettiva: int       # token di prompt a cui si compatta davvero
    tetto_effettivo: int
    avvisi: list[Avviso] = field(default_factory=list)

    def come_dict(self) -> dict[str, Any]:
        return {
            "finestra_server": self.finestra_server,
            "finestra": self.finestra,
            "max_tokens": self.max_tokens,
            "soglia_voluta": self.soglia_voluta,
            "soglia_effettiva": self.soglia_effettiva,
            "tetto_effettivo": self.tetto_effettivo,
            "avvisi": [a.come_dict() for a in self.avvisi],
        }

    def riassunto(self) -> str:
        """Una riga per il log e per la schermata di prontezza."""
        return " ".join(a.testo for a in self.avvisi)


def analizza(
    *,
    num_ctx: int,
    max_tokens: int,
    soglia: float,
    tetto: int,
    finestra_server: int | None = None,
    compact_history: bool = True,
) -> Limiti:
    """Confronta le impostazioni con la finestra del server e dice cosa cambia."""
    avvisi: list[Avviso] = []
    finestra = int(num_ctx)
    if finestra_server and finestra_server > 0 and num_ctx > finestra_server:
        finestra = int(finestra_server)
        avvisi.append(Avviso(
            "num_ctx", "warn",
            f"Il server ha una finestra di {_tok(finestra_server)} token: "
            f"{_tok(num_ctx)} non si possono avere. L'harness usa {_tok(finestra_server)}; "
            "per averne di piu' va rilanciato il server con una finestra piu' grande.",
        ))

    if max_tokens >= finestra > 0:
        avvisi.append(Avviso(
            "max_tokens", "error",
            f"Una risposta da {_tok(max_tokens)} token non sta in una finestra da "
            f"{_tok(finestra)}: non resterebbe posto per il prompt. Ogni passo la "
            "restringera' a quello che resta; abbassala almeno sotto la meta' della finestra.",
        ))
    elif finestra > 0 and max_tokens > finestra // 2:
        avvisi.append(Avviso(
            "max_tokens", "warn",
            f"Una risposta da {_tok(max_tokens)} token occupa piu' di meta' della finestra "
            f"({_tok(finestra)}): al prompt ne restano {_tok(spazio_per_il_prompt(finestra, max_tokens))}.",
        ))

    voluta = soglia_in_token(finestra, tetto, soglia)
    tetto_eff = tetto_compattazione_effettivo(finestra, max_tokens, tetto, soglia)
    effettiva = soglia_in_token(finestra, tetto_eff, soglia)
    if compact_history and effettiva < voluta:
        # La voce responsabile e' quella che fissa la soglia voluta: il tetto
        # se c'e' ed e' lui a decidere, altrimenti la percentuale.
        chiave = (
            "compact_max_tokens"
            if tetto > 0 and tetto / HISTORY_COMPACT_THRESHOLD < finestra
            else "compact_threshold"
        )
        avvisi.append(Avviso(
            chiave, "warn",
            f"Con questi valori il riassunto scatterebbe a {_tok(voluta)} token di prompt, "
            f"ma {_tok(voluta)} + {_tok(max_tokens)} di risposta non stanno nei "
            f"{_tok(finestra)} della finestra. L'harness riassume a {_tok(effettiva)}.",
        ))
    return Limiti(
        finestra_server=int(finestra_server) if finestra_server else None,
        finestra=finestra,
        max_tokens=int(max_tokens),
        soglia_voluta=voluta,
        soglia_effettiva=effettiva,
        tetto_effettivo=tetto_eff,
        avvisi=avvisi,
    )


def da_impostazioni(settings: dict[str, Any], finestra_server: int | None) -> Limiti:
    """``analizza`` sulle impostazioni salvate."""
    return analizza(
        num_ctx=int(settings.get("num_ctx") or 0),
        max_tokens=int(settings.get("max_tokens") or 0),
        soglia=float(settings.get("compact_threshold") or HISTORY_COMPACT_THRESHOLD),
        tetto=int(settings.get("compact_max_tokens") or 0),
        finestra_server=finestra_server,
        compact_history=bool(settings.get("compact_history", True)),
    )
