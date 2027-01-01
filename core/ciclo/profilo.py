"""Il profilo dell'agente: quanto l'harness guida il modello.

Perche' esiste
--------------
Le reti di ``core/ciclo/reti.py`` sono nate per modelli che sbagliavano l'uso
dei tool: qwen2.5-coder:7b, poi i 27B densi. Ognuna risponde a un difetto
osservato, e su quei modelli si e' guadagnata il posto. Con Qwen4-35B-A3B su
Basalt (circa 350 tok/s) il quadro e' cambiato. La misura sui log del 06-15/12/2026
(10 conversazioni, 50 turni, 441 passi) dice:

* le reti sono scattate 23 volte in tutto;
* 13 erano solleciti di **verifica rossa** su comandi che non erano verifiche:
  ``pip install`` falliti e poi riusciti in un'altra forma, script
  ``python - <<EOF`` esplorativi, sonde su una libreria. Il modello ha speso
  passi a rilanciare comandi vecchi "per farli tornare verdi", in un caso
  scrivendo uno shim di ``curl`` pur di rifare un download identico;
* 2 erano il **watchdog del pensiero** a 2.004 e 3.001 token, cioe' 6-9
  secondi di generazione a quella velocita': in tutti e due i casi il passo
  successivo era l'azione giusta;
* 1 era ``senza_prova`` su una richiesta di sola analisi, in cui non scrivere
  niente era proprio il compito;
* le 3 di **copertura** erano giuste (funzioni nuove senza test) e il modello
  ha scritto i test ogni volta;
* spinta al passo 1, nota della delega e monitor di avanzamento: zero scatti.

Da qui due profili:

``guidato`` (di serie)
    Tutto come prima. Per i modelli piccoli o per chi non ha misurato.

``capace``
    Restano le reti **meccaniche** -- quelle che proteggono il disco o il
    protocollo e che non costano niente quando il modello lavora bene: guardia
    dei comandi, niente scritture su file mai letti, git ombra, troncamento,
    chiamate scritte come testo, copertura del codice nuovo, piano aperto,
    monitor di avanzamento. Si tolgono quelle **comportamentali** che i log
    mostrano a vuoto o sbagliate:

    - il registro delle verifiche conta solo cio' che misura il progetto
      (test, lint, type-check, build, script di test o di controllo): una
      sonda o un'installazione fallita non e' un rosso da riparare;
    - il watchdog del pensiero e' spento: resta il tetto di generazione, e il
      prompt non dice piu' che l'harness interrompe il ragionamento;
    - niente ``senza_prova``, niente spinta al primo passo, niente nota che
      chiede il piano, niente nota che ricorda la delega;
    - niente avviso quando rilegge o ripete una chiamata: senza, in 32 coppie di
      corse di glimmer-1.5, 7 meglio e 3 peggio a parita' di tempo
      (docs/esperimenti/WATCHDOG.md). Il monitor continua a contare: stallo,
      cambio di strada e chiusura restano.

    In piu' il livello di pensiero resta quello configurato per tutto il
    turno, il codice finito lo rilegge un revisore (``core/revisore.py``) e il
    server offre il tool ``lavoratore``.

    Il monitor di avanzamento resta con le sue soglie: nei log non e' mai
    scattato, quindi a un modello che lavora bene non costa niente.

Le scelte sono qui e non sparse in ``agent.py``: chi vuole sapere cosa cambia
fra i due profili legge questo file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

GUIDATO = "guidato"
CAPACE = "capace"
PROFILI = (GUIDATO, CAPACE)


@dataclass(frozen=True, slots=True)
class ProfiloAgente:
    """Le reti che un profilo accende. ``True`` = come nel profilo guidato."""

    nome: str
    # Reti "senza tool" comportamentali (``core/ciclo/reti.py``).
    spinta: bool = True
    senza_prova: bool = True
    # Note "dopo i tool".
    nota_piano: bool = True
    nota_delega: bool = True
    # L'avviso del monitor su riletture e chiamate ripetute.
    nota_rilettura: bool = True
    # Watchdog del pensiero (``agent._prepara``).
    watchdog_pensiero: bool = True
    # Il registro delle verifiche conta solo i comandi che misurano il progetto.
    solo_verifiche_vere: bool = False
    # Il revisore dei casi limite a fine turno (``core/revisore.py``). Spento
    # nel guidato: costa un sotto-turno, e serve a modelli che chiudono con i
    # test verdi, non a quelli che faticano ad arrivarci.
    revisore: bool = False
    # Il livello di pensiero configurato resta lo stesso per tutto il turno,
    # invece di scendere passo per passo. Il template di glimmer lo scrive nel
    # prompt di sistema: ogni cambio costa il ricalcolo di tutto il prompt
    # (20/12/2026: cache al 9%, prefill pari a un terzo del turno).
    livello_pensiero_fisso: bool = False

    @property
    def reti_spente(self) -> frozenset[str]:
        """Nomi delle funzioni ``rete_*`` da togliere da ``RETI_SENZA_TOOL``."""
        spente = set()
        if not self.spinta:
            spente.add("rete_spinta")
        if not self.senza_prova:
            spente.add("rete_senza_prova")
        return frozenset(spente)


PROFILO_GUIDATO = ProfiloAgente(nome=GUIDATO)
PROFILO_CAPACE = ProfiloAgente(
    nome=CAPACE,
    spinta=False,
    senza_prova=False,
    nota_piano=False,
    nota_delega=False,
    nota_rilettura=False,
    watchdog_pensiero=False,
    solo_verifiche_vere=True,
    revisore=True,
    livello_pensiero_fisso=True,
)

_PER_NOME = {GUIDATO: PROFILO_GUIDATO, CAPACE: PROFILO_CAPACE}


def risolvi(nome: object) -> ProfiloAgente:
    """Il profilo per nome. Un valore sconosciuto torna il guidato: fallisce chiuso."""
    if isinstance(nome, ProfiloAgente):
        return nome
    return _PER_NOME.get(str(nome or "").strip().lower(), PROFILO_GUIDATO)


# ---------------------------------------------------------------------------
# Cosa conta come verifica nel profilo capace
# ---------------------------------------------------------------------------

# Uno script il cui nome dice che controlla qualcosa: ``python test_api.py``,
# ``./scripts/check.sh``, ``node verify.js``, ``bash lint.sh``. Il nome e'
# l'unico segnale che distingue un controllo scritto apposta da una sonda.
_SCRIPT_DI_CONTROLLO = re.compile(
    r"(?:^|[\s/\\])(?:test_[\w.-]*|[\w.-]*_test|[\w.-]*_spec|tests?|"
    r"check[\w.-]*|verify[\w.-]*|verifica[\w.-]*|lint[\w.-]*)"
    r"\.(?:py|sh|js|mjs|cjs|ts|ps1|bat)\b",
    re.I,
)


def misura_il_progetto(comando: str) -> bool:
    """Il comando e' una verifica del progetto, non una sonda o un'installazione?

    Test runner, linter, type-checker e build (la regola di
    ``tools.looks_like_verification``) piu' gli script che si chiamano come un
    controllo. Un ``python -c``, un ``python - <<EOF``, un ``pip install``, un
    download: no -- se falliscono e' un'informazione, non un rosso del progetto.
    """
    # Import pigro: ``core.tools`` importa il pacchetto ``core.ciclo``.
    from ..tools import looks_like_verification

    from ..esito_shell import lancia_una_verifica, segmenti

    def nomina(testo: str) -> bool:
        return looks_like_verification(testo) or bool(_SCRIPT_DI_CONTROLLO.search(testo))

    testo = str(comando or "")
    if not nomina(testo):
        return False
    # Il nome del runner puo' stare solo nel testo (``python -c "import pytest"``,
    # ``rm test_x.py``): conta il programma che ogni pezzo della riga lancia.
    pezzi = segmenti(testo)
    return pezzi is None or any(nomina(" ".join(p)) and lancia_una_verifica(p) for p, _ in pezzi)


# Quello che un comando del revisore puo' avere attorno alla verifica: entrare
# in una cartella, filtrare l'output. Il 15/12/2026 il revisore ha cambiato un
# file del progetto con un comando che *conteneva* pytest: ``misura_il_progetto``
# cerca la verifica nel testo, quindi "pytest ...; sed -i ..." passava.
_SEPARATORI = re.compile(r"&&|\|\||;|\||\n")
_FILTRI_INNOCUI = re.compile(r"^(?:tail|head|grep|wc|sort|uniq|cat|echo|true|pwd|ls)\b")
_REDIREZIONI_INNOCUE = re.compile(r"\d?>&\d|\d?>\s*/dev/null")
_PERICOLI = re.compile(r"<<|\$\(|`|\btee\b|\bsed\s+-i|\b(?:cp|mv|rm|chmod|touch|truncate|dd)\s")


def comando_di_sola_verifica(comando: str) -> bool:
    """Una verifica e nient'altro: ogni pezzo della catena e' una verifica, un
    ``cd`` o un filtro dell'output, e nessuna redirezione scrive su file."""
    testo = str(comando or "")
    if _PERICOLI.search(testo) or ">" in _REDIREZIONI_INNOCUE.sub("", testo):
        return False
    pezzi = [p.strip() for p in _SEPARATORI.split(testo) if p.strip()]
    if not pezzi:
        return False
    verifiche = 0
    for pezzo in pezzi:
        if pezzo.startswith("cd ") or pezzo == "cd" or _FILTRI_INNOCUI.match(pezzo):
            continue
        if not misura_il_progetto(pezzo):
            return False
        verifiche += 1
    return verifiche > 0


# La frase del prompt che descrive il watchdog. Se il watchdog e' spento deve
# sparire: una frase del prompt che descrive l'harness deve essere vera.
FRASE_WATCHDOG = (
    " Il ragionamento di un passo ha un\n"
    "tetto: oltre, l'harness lo interrompe. Decidi la mossa prima di arrivarci."
)


def prompt_per_watchdog(prompt: str, watchdog: bool) -> str:
    """Il prompt senza la frase sul watchdog, quando il watchdog non c'e'."""
    if watchdog or FRASE_WATCHDOG not in prompt:
        return prompt
    return prompt.replace(FRASE_WATCHDOG, "")
