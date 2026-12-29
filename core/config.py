"""Default, parametri di generazione e budget di contesto.

Un solo posto per i valori predefiniti: ``DEFAULTS`` e' anche la specifica di
cosa e' un'impostazione valida -- ``core/settings.py`` ci fa il merge con quello
salvato su disco e scarta le chiavi che qui non esistono.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

APP_NAME = "Local Agent Harness"
# Unica fonte di verita' della versione. ``pyproject.toml`` deve riportare la
# stessa stringa: era rimasto a 2.11.0 mentre qui si era arrivati a 2.27, e
# nessuno se n'era accorto perche' niente li confrontava. Adesso lo fa un test
# (``tests/test_core.py::test_la_versione_e_la_stessa_in_pyproject``).
#
# Il numero si muove cosi': terza cifra per una correzione, seconda per una
# funzione nuova, prima per un cambio che rompe le sessioni salvate o le
# preferenze. 2.31.0 e' stato il merge del fork Qwen; 2.32.0 i passi del
# turno sul telefono; 2.33.0 Ctrl+C che spegne davvero e la sincronizzazione
# in diretta; 2.34.0 il workspace legato alla conversazione.
APP_VERSION = "2.41.0"

# --- percorsi di persistenza ------------------------------------------------
DATA_DIR = Path("chat_sessions")
MEMORY_FILE = Path("agent_memories.json")
# Skill valide sempre (accanto all'harness) e skill del progetto aperto, che
# viaggiano con il repo. Le seconde vincono sulle prime a parita' di nome.
SKILLS_DIR = Path("skills")
SKILLS_SUBDIR_WORKSPACE = ".agente/skills"
# Preferenze dell'utente fra un avvio e l'altro. Era l'unico pezzo di stato che
# non sopravviveva al riavvio: conversazioni e memorie erano gia' su disco.
SETTINGS_FILE = Path("agent_settings.json")

# --- budget di contesto -----------------------------------------------------
# Limiti di troncamento dei risultati dei tool. Sono la leva piu' efficace sul
# throughput: un `pytest -v` non troncato puo' da solo saturare num_ctx.
#
# I valori qui sotto sono la **taratura di riferimento per una finestra da
# 16k**, non delle costanti universali: sono nati quando l'harness girava su un
# 7B con 16384 token di contesto, e restano il default quando la finestra vera
# non e' nota. Con una finestra piu' grande vanno riscalati -- vedi
# ``budgets_for``. Tenerli fissi su una finestra da 64k significherebbe
# troncare un file a 12.000 caratteri avendo lo spazio per tenerlo intero: il
# modello lavorerebbe su un frammento senza sapere di averne uno, che e' il
# modo piu' silenzioso di sbagliare.
BASE_NUM_CTX = 16_384

TOOL_RESULT_MAX_CHARS = 6_000
READ_FILE_MAX_CHARS = 12_000
COMMAND_STDOUT_MAX_CHARS = 5_000
COMMAND_STDERR_MAX_CHARS = 3_000
LIST_FILES_MAX_ENTRIES = 300
SEARCH_MAX_MATCHES = 80

# Oltre questa percentuale di num_ctx la cronologia viene compattata.
#
# Sta qui e non in ``compaction`` perche' ``budgets_for`` deve conoscerla: i
# budget di troncamento e la soglia di compattazione sono due politiche sullo
# **stesso** parametro, e finche' vivevano in due moduli diversi divergevano.
# ``compaction.SOGLIA_DEFAULT`` e' un alias di questa, non una seconda copia.
HISTORY_COMPACT_THRESHOLD = 0.75
# Quanto contesto deve restare occupato *dopo* la compattazione. La distanza
# fra questa e la soglia e' cio' che impedisce di ricompattare al passo dopo.
CODA_COMPATTAZIONE = 0.35
# ...e comunque non oltre questi token, percentuale o no: la finestra e'
# cresciuta piu' in fretta della soglia e a 131k quella percentuale non e' piu'
# raggiungibile in pratica. Le misure che giustificano il numero stanno nel
# commento a ``compaction.TETTO_TOKEN_DEFAULT``, che legge questo valore.
COMPACT_MAX_TOKENS = 32_768
# I risultati dei tool piu' vecchi di N passi vengono ridotti a un sommario.
TOOL_RESULT_FULL_WINDOW = 3

# Estremi dello scalatore. Sotto: una finestra da 8k non deve ereditare budget
# pensati per 16k, o il primo read_file la riempie da sola.
#
# Sopra, il tetto vero non e' piu' questo numero: da quando ``context_scale``
# misura la finestra **efficace**, la scala non puo' superare
# ``finestra_efficace / BASE_NUM_CTX`` = 2,67 con la taratura di serie, e
# MAX_BUDGET_SCALE resta come limite di sicurezza per il caso in cui qualcuno
# alzi COMPACT_MAX_TOKENS.
MIN_BUDGET_SCALE = 0.5
MAX_BUDGET_SCALE = 8.0

# Tetto superiore alla finestra dei risultati integrali.
#
# Tenerne piu' di uno intero e' la difesa piu' efficace contro il costo *vero*
# della compattazione: ogni risultato compattato riscrive un messaggio in mezzo
# alla cronologia, il prefisso diverge da quello del passo precedente e il KV
# cache va ricalcolato da li' in poi. Su una finestra larga la compattazione e'
# un risparmio di token pagato con un ricalcolo di prompt: conviene non farla.
#
# Ma quanti tenerne non e' piu' una funzione libera della finestra: e' cio' che
# resta della quota dopo aver deciso quanto puo' essere lungo un singolo
# risultato (vedi ``budgets_for``). La quota si spende **prima** sulla
# lunghezza, perche' e' la ragione per cui ``budgets_for`` esiste: "troncare un
# file a 12.000 caratteri avendo lo spazio per tenerlo intero" e' il modo piu'
# silenzioso di sbagliare, e viene prima di tenerne dodici a meta'. Quello che
# si perde nel troncamento finisce comunque in ``.deposito/``.
MAX_TOOL_RESULT_FULL_WINDOW = 16

# Quanta parte della soglia di compattazione possono occupare, da soli, i
# risultati che ci si impegna a tenere integrali.
#
# E' l'invariante che mancava fra questo modulo e ``compaction``. Le due
# politiche misuravano finestre diverse: ``budgets_for`` scalava linearmente su
# ``num_ctx``, ``finestra_efficace`` tagliava al tetto assoluto, e sopra i 32k
# divergevano. Misurato: a num_ctx 131.072 il codice si impegnava a tenere
# integrali fino a 384.000 token di risultati in una finestra che compatta a
# 32.767 -- fattore 11,7 -- e la compattazione scattava al **terzo passo su
# dodici**. La curva non era monotona: il punto migliore era 32k, e da li' in
# poi allargare la finestra peggiorava il contesto, che e' il contrario di
# quello che si ottiene comprando un modello da 128k.
#
# 0,75 non e' un numero nuovo: e' il rapporto che la taratura a 16k gia'
# produce (3 x 3.000 = 9.000 token su una soglia di 12.288). Con questo valore
# il comportamento a 16k e a 32k resta identico a prima -- che e' quello che i
# test verificano -- e cambiano solo le finestre sopra il tetto.
QUOTA_RISULTATI_INTEGRALI = 0.75

# Meno di tre risultati integrali e il modello perde il filo fra due letture:
# e' il pavimento dell'invariante, non un obiettivo.
MIN_RISULTATI_INTEGRALI = 3

# Quanta parte della quota puo' riempirsi prima che la finestra dei risultati
# integrali scorra (vedi ``agent.risultati_integrali``). E' un baratto fra due
# costi, e il numero viene da ``scripts/sonda_prefisso.py`` su due sessioni
# sintetiche da 40 passi a num_ctx 131.072 (compattazione non simulata):
#
#     frazione  token ricalcolati  token inviati  passi con ricalcolo
#       0 (prima)     ~246.000        ~492.000          37
#       0,5           ~165.000        ~573.000          14
#       0,75          ~121.000        ~640.000           8
#       1             ~87.000         ~735.000           4
#
# I ricalcolati costano prefill vero (secondi per passo su un 27B); gli
# inviati in piu' sono in cache e costano poco in locale, ma avvicinano la
# soglia di compattazione e su un endpoint a pagamento si pagano. 0,5 prende
# un terzo del risparmio al prezzo di un sesto di contesto in piu'. Chi gira
# solo in locale con finestre larghe puo' alzarla; a 0 torna il comportamento
# di prima (la finestra scorre a ogni passo).
ISTERESI_RISULTATI = 0.5



def finestra_efficace(num_ctx: int, tetto: int = COMPACT_MAX_TOKENS) -> int:
    """La finestra su cui si decide di compattare, che non e' quella vera.

    Soglia e coda sono in rapporto fra loro -- 0,75 e 0,35 -- e vanno mosse
    insieme: abbassare solo la prima farebbe compattare per ritrovarsi pieni al
    passo dopo, perche' la coda tenuta sarebbe piu' grande della soglia che
    l'ha fatta scattare. Invece di correggerle una per una si restringe la
    finestra su cui entrambe si calcolano, e i rapporti restano quelli tarati.

    Con tetto 32.768 e soglia 0,75 la finestra efficace e' 43.690: si compatta
    a 32.768 token e ne restano circa 15.300.

    La finestra **vera** resta quella per il controllo di sfondamento
    (``drop_oldest_turns``), che e' un problema diverso: li' si tratta di non
    farsi rifiutare la richiesta dal server, e ``num_ctx`` e' l'unico numero
    che conta.

    Vive qui e non in ``compaction`` perche' ``budgets_for`` deve chiamarla:
    finche' stavano in due moduli diversi, le due funzioni che devono essere
    d'accordo non si conoscevano.
    """
    if num_ctx <= 0:
        return 0
    if tetto <= 0:
        return num_ctx
    return min(num_ctx, int(tetto / HISTORY_COMPACT_THRESHOLD))


@dataclass(frozen=True, slots=True)
class Budgets:
    """Limiti di troncamento per una specifica finestra di contesto.

    Esiste per un motivo preciso: i budget non sono una preferenza dell'utente
    ma una funzione della finestra. Passarli come oggetto invece di leggerli
    da costanti di modulo permette a ``tools.py`` e ``agent.py`` di lavorare
    con la finestra *reale* del turno in corso, senza doversi accordare su una
    variabile globale che cambierebbe sotto i piedi a due turni concorrenti --
    e nell'harness i turni concorrenti esistono davvero (``RUNNERS``).
    """

    tool_result_max_chars: int = TOOL_RESULT_MAX_CHARS
    read_file_max_chars: int = READ_FILE_MAX_CHARS
    command_stdout_max_chars: int = COMMAND_STDOUT_MAX_CHARS
    command_stderr_max_chars: int = COMMAND_STDERR_MAX_CHARS
    list_files_max_entries: int = LIST_FILES_MAX_ENTRIES
    search_max_matches: int = SEARCH_MAX_MATCHES
    tool_result_full_window: int = TOOL_RESULT_FULL_WINDOW
    # Quanti token possono occupare, insieme, i risultati tenuti integrali
    # prima che la finestra scorra. Zero vuol dire "solo il conteggio": e' il
    # comportamento storico, e resta quello di chi costruisce un ``Budgets`` a
    # mano (i test, il figlio della delega). ``budgets_for`` lo valorizza con
    # la stessa quota da cui ricava ``tool_result_full_window``: vedi
    # ``agent.risultati_integrali`` per perche' la finestra non deve scorrere
    # a ogni passo.
    tool_result_full_tokens: int = 0
    scale: float = 1.0


def context_scale(num_ctx: int, tetto_compattazione: int = COMPACT_MAX_TOKENS) -> float:
    """Quanto e' piu' larga la finestra rispetto alla taratura di riferimento.

    Scala **lineare** di proposito. La tentazione e' di crescere sublineare
    ("un file da 48.000 caratteri e' comunque troppo"), ma i rapporti scelti a
    16k -- un read_file vale circa un quinto della finestra, uno stdout circa
    un decimo -- sono gli stessi rapporti che si vogliono a 64k. Il numero
    assoluto e' cambiato perche' e' cambiata la finestra, non perche' e'
    cambiato il compito.

    Si misura sulla finestra **efficace** e non su ``num_ctx``: sopra il tetto
    assoluto la finestra su cui si compatta smette di crescere, e scalare i
    budget su un numero piu' grande di quello significa tarare i risultati per
    uno spazio che non c'e'.
    """
    if num_ctx <= 0:
        return 1.0
    raw = float(finestra_efficace(num_ctx, tetto_compattazione)) / float(BASE_NUM_CTX)
    return max(MIN_BUDGET_SCALE, min(MAX_BUDGET_SCALE, raw))


def budgets_for(num_ctx: int, tetto_compattazione: int = COMPACT_MAX_TOKENS) -> Budgets:
    """Budget di troncamento adatti alla finestra su cui si compatta davvero.

    L'invariante che governa questa funzione e' uno solo, ed e' quello che
    mancava: **i risultati che ci si impegna a tenere integrali non possono da
    soli superare la quota della soglia che li fa compattare.** Vedi
    ``QUOTA_RISULTATI_INTEGRALI`` per il perche' e per i numeri misurati.
    """
    scale = context_scale(num_ctx, tetto_compattazione)
    finestra = finestra_efficace(num_ctx, tetto_compattazione) or BASE_NUM_CTX
    soglia = int(finestra * HISTORY_COMPACT_THRESHOLD)
    quota = int(soglia * QUOTA_RISULTATI_INTEGRALI)

    # Il tetto per singolo risultato e' il minore fra "quanto lo scalerebbe la
    # finestra" e "quanto ne stanno MIN_RISULTATI_INTEGRALI dentro la quota":
    # un solo read_file non deve poter riempire da solo lo spazio riservato a
    # tutti quelli che si tengono interi.
    read_chars = min(
        int(READ_FILE_MAX_CHARS * scale),
        chars_per_token(quota // MIN_RISULTATI_INTEGRALI),
    )
    integrali = min(
        MAX_TOOL_RESULT_FULL_WINDOW,
        max(MIN_RISULTATI_INTEGRALI, quota // max(int(read_chars / 3.6), 1)),
    )

    return Budgets(
        tool_result_max_chars=min(int(TOOL_RESULT_MAX_CHARS * scale), read_chars // 2),
        read_file_max_chars=read_chars,
        command_stdout_max_chars=int(COMMAND_STDOUT_MAX_CHARS * scale),
        command_stderr_max_chars=int(COMMAND_STDERR_MAX_CHARS * scale),
        # Le liste crescono piu' piano dei testi: 300 file gia' bastano a
        # capire com'e' fatto un progetto, e la voce 301 informa molto meno del
        # 301-esimo carattere di un errore.
        list_files_max_entries=int(LIST_FILES_MAX_ENTRIES * min(scale, 3.0)),
        search_max_matches=int(SEARCH_MAX_MATCHES * min(scale, 3.0)),
        tool_result_full_window=integrali,
        tool_result_full_tokens=int(quota * ISTERESI_RISULTATI),
        scale=scale,

    )


def chars_per_token(token: int) -> int:
    """Stessa conversione (3,6 caratteri/token) usata da ``textutils``.

    Duplicata qui e non importata perche' ``config`` non deve dipendere da
    nessun altro modulo del pacchetto: e' quello che tutti importano.
    """
    return max(0, int(float(token) * 3.6))

# Valore di ``num_gpu`` che vuol dire "lascia decidere a Ollama": e' il massimo
# del campo nelle impostazioni ed era il default, quindi le preferenze gia'
# salvate passano da sole al comportamento automatico.
NUM_GPU_AUTO = 999


@dataclass(slots=True)
class GenParams:
    """Parametri di generazione passati al backend."""

    model: str = "qwen2.5-coder:7b"
    temperature: float = 0.2
    top_p: float = 0.9
    # I modelli Qwen recenti raccomandano esplicitamente top_k=20 e una
    # presence_penalty non nulla. Non inviarli non significa "usa i default del
    # modello": significa lasciare quelli di Ollama (top_k 40), che per una
    # MoE con canale di pensiero sono un'altra cosa.
    top_k: int = 40
    presence_penalty: float = 0.0
    # Il default di Ollama e' 1.1: a quel valore penalizza ogni ripetizione,
    # comprese quelle delle parole comuni e degli identificatori. 1.0 e' il
    # neutro e viene inviato esplicitamente, per non ereditare il default
    # del server o del Modelfile quando l'utente ha scelto di disattivarlo.
    #
    # Il campo si chiama repetition_penalty perche' e' cosi' che lo chiamano
    # l'impostazione, l'interfaccia e la letteratura (vLLM, HF). Sul filo
    # nativo di Ollama la chiave e' un'altra -- ``repeat_penalty`` -- e
    # sbagliarla non da' errore: Ollama scarta in silenzio le opzioni che non
    # conosce, e la manopola sembra funzionare senza fare niente. La
    # traduzione avviene in ``ollama_options`` ed e' coperta da un test.
    repetition_penalty: float = 1.0
    max_tokens: int = 2048
    num_ctx: int = 16384
    num_gpu: int = 999
    keep_alive: str = "30m"
    # False | True | "low" | "medium" | "high" | "max". Ollama accetta sia il
    # booleano sia il livello; il livello permette di pagare il pensiero lungo
    # solo quando serve davvero.
    think: bool | str = False
    seed: int | None = None
    stop: list[str] = field(default_factory=list)

    def ollama_options(self) -> dict[str, Any]:
        """Blocco ``options`` per ``POST /api/chat`` di Ollama.

        Sono questi i parametri che ``/v1/chat/completions`` ignora in
        silenzio: e' il motivo per cui il transport nativo non e' opzionale.
        """
        opts: dict[str, Any] = {
            "temperature": float(self.temperature),
            "top_p": float(self.top_p),
            "top_k": int(self.top_k),
            "num_ctx": int(self.num_ctx),
            "num_predict": int(self.max_tokens),
        }
        # 999 (il massimo del campo) o un negativo = "decide Ollama". Mandare
        # 999 a un modello piu' grande della VRAM (Qwen4-35B-A3B Q4_K_M, 35 GB
        # su una scheda da 32) obbliga Ollama a tentare tutto in GPU invece di
        # scaricare da solo una parte in RAM: il caricamento fallisce per
        # memoria. Omesso, Ollama mette in GPU tutto quello che ci sta, che e'
        # gia' "tutti gli strati" quando il modello entra.
        if 0 <= int(self.num_gpu) < NUM_GPU_AUTO:
            opts["num_gpu"] = int(self.num_gpu)
        if self.presence_penalty:
            opts["presence_penalty"] = float(self.presence_penalty)
        # Qui il nome cambia: fuori e' repetition_penalty, sul filo di Ollama
        # e' repeat_penalty. Vedi il commento sul campo.
        opts["repeat_penalty"] = float(self.repetition_penalty)
        if self.seed is not None:
            opts["seed"] = int(self.seed)
        if self.stop:
            opts["stop"] = list(self.stop)
        return opts

    # I livelli che Ollama accetta come stringa. Fuori da questi, ``think`` e'
    # un interruttore: mandare una stringa qualsiasi fa rispondere 400 al
    # server, e il turno muore per un valore di configurazione.
    LIVELLI_PENSIERO = ("low", "medium", "high", "max")
    # Come si scrive "acceso" nelle impostazioni scritte a mano.
    ACCESO = ("si", "sì", "true", "on", "1")

    @property
    def think_payload(self) -> bool | str | None:
        """Valore da mettere in ``think``, o None per ometterlo del tutto.

        Il ``None`` non e' un dettaglio: ``build_payload`` omette il campo, e
        omettere non e' la stessa cosa di ``think: false`` -- il secondo lo
        spegne anche su un modello che lo terrebbe acceso per conto suo.

        Una stringa che non e' un livello ne' un interruttore riconosciuto --
        ``think: "forse"`` in un file scritto a mano -- torna ``None`` e non
        ``False``: lascia al server la scelta predefinita. I booleani e gli
        interruttori testuali riconosciuti conservano invece l'intenzione
        esplicita, compreso lo spegnimento.
        """
        if isinstance(self.think, str):
            livello = self.think.strip().lower()
            if livello in self.LIVELLI_PENSIERO:
                return livello
            if livello in ("false", "off", "no", "0"):
                return False
            return True if livello in self.ACCESO else None
        return self.think if isinstance(self.think, bool) else None


DEFAULTS: dict[str, Any] = {
    # connessione
    "api_base": "http://localhost:11434",
    # Vuoto di proposito: Ollama non chiede autenticazione e OpenAICompatBackend
    # ripiega da solo su "not-needed". Il vecchio default "ollama" finiva in un
    # campo password e faceva scattare l'allarme "credenziale compromessa" di
    # Chrome, perche' e' una stringa presente negli archivi di data breach.
    "api_key": "",
    "model_name": "qwen2.5-coder:7b",
    # auto | ollama | openai | llamacpp.
    # 'llamacpp' e' llama-server: compatibile OpenAI, ma il contesto lo fissa
    # -c al lancio e i sampler hanno altri nomi. 'auto' lo riconosce da /props.
    "transport": "auto",
    # Ollama < 0.8.0 non emette tool call quando stream=true: la richiesta
    # riesce, il testo arriva, ma le tool_calls no. 'auto' rileva la versione
    # del server e sceglie da solo.
    "stream_tools": "auto",  # auto | sempre | mai
    # Secondi di **silenzio** tollerati dal server (prefill compreso): non la
    # durata massima di una generazione, che ha un tetto a parte nel transport.
    "timeout_seconds": 180,
    # Solo llama-server lanciato con ``-np 2`` o piu': lo slot riservato alle
    # chiamate di servizio (compattazione, estratto del pensiero, riepilogo,
    # delega, ricerca nella wiki). La conversazione usa un altro slot, e il suo
    # KV cache non viene spostato da quelle chiamate. -1 = spento.
    "slot_servizio": -1,
    # generazione

    "temperature": 0.2,
    "top_p": 0.9,
    # Qwen 3.x raccomanda top_k 20; 40 e' il default di Ollama.
    "top_k": 40,
    "presence_penalty": 0.0,
    # 1.0 e' il neutro: Ollama da solo lascierebbe il suo default (1.1), che
    # penalizza anche le ripetizioni delle parole comuni.
    "repetition_penalty": 1.0,
    "max_tokens": 2048,
    "num_ctx": 16384,
    "num_gpu": 999,
    "keep_alive": "30m",
    # VRAM totale della scheda che esegue il modello, in MB. Serve **solo**
    # quando Ollama gira su un'altra macchina: li' `nvidia-smi` non e'
    # raggiungibile e l'unico dato che l'API espone e' quanto occupano i
    # modelli caricati (`/api/ps`), non quanto e' grande la scheda. Con questo
    # numero dichiarato una volta, il profilo consigliato torna a proporre un
    # contesto sensato invece di ripiegare sul minimo.
    # 0 = non dichiarata (endpoint locale, o si preferisce non stimare).
    "gpu_total_vram_mb": 0,
    # auto | si | no | low | medium | high | max.
    # 'auto' rileva la capability "thinking" del modello (qwen3.x, deepseek-r1)
    # e accende il canale nativo solo dove esiste davvero. I livelli li accetta
    # Ollama dalle versioni recenti: 'max' per progettare, 'low' per le
    # modifiche meccaniche, dove il pensiero lungo e' solo tempo di GPU buttato.
    "native_think": "auto",
    # Passi per turno. Era 12, tarato su un 27B denso a 30-60 s per passo. Con
    # Qwen4-35B-A3B un passo dura 6 s di mediana (p90 23 s) e 5 turni su 23 si
    # sono fermati a 12 con punti del piano ancora aperti (07/12/2026).
    "max_agent_loops": 24,
    # workspace
    "workspace_dir": os.getcwd(),
    # Cartelle su cui si e' lavorato di recente, la piu' fresca in testa e la
    # corrente inclusa. Serve alla tendina in alto a sinistra: chi alterna due
    # o tre progetti non deve ripassare dal selettore di sistema per tornare
    # indietro. Tenuta corta di proposito -- oltre la mezza dozzina non e' piu'
    # un elenco di scorciatoie ma una cronologia da leggere.
    "recent_workspaces": [],
    # Progetti registrati: cartelle con un nome, le loro chat e una memoria
    # (``core/progetto.py``). La sezione "Progetti" della colonna sinistra li
    # elenca. Lista di dict {path, nome}: l'identita' vera sta nel
    # ``.progetto.json`` della cartella, qui solo i percorsi conosciuti -- che
    # sono l'unica cosa che non si puo' ricavare. Fino al 26/09/2026 si
    # chiamava ``vaults``: ``core/settings.py`` rinomina la chiave al caricamento.
    "progetti": [],
    # Chiave d'accesso dell'interfaccia mobile. Vuota = non ancora generata:
    # al primo avvio con --mobile se ne fa una e si scrive qui.
    #
    # Sta nelle preferenze, e non in una variabile d'ambiente creata ad ogni
    # avvio, per una ragione sola: l'indirizzo del telefono contiene la chiave,
    # e un indirizzo che cambia ogni volta non si puo' installare come app --
    # l'icona sulla schermata home punterebbe a un link scaduto dal riavvio
    # successivo. Una chiave stabile e' quello che rende il ponte una app.
    "mobile_token": "",
    # Spegne il guard-rail dei comandi distruttivi di ``run_command``. Si
    # chiamava ``confirm_commands``: un nome che diceva il contrario di quello
    # che faceva (``True`` non chiedeva conferma, toglieva il filtro), e che
    # invitava ad accenderlo "per sicurezza". ``core/settings.py`` rinomina la
    # chiave vecchia alla lettura.
    "consenti_comandi_distruttivi": False,
    # Dove girano i comandi di run_command.
    #   docker = container che monta solo il workspace su /work (predefinito)
    #   host   = esecuzione diretta: l'agente vede tutto il disco
    # Il default e' 'docker' perche' una funzione di sicurezza deve fallire
    # chiusa: meglio un comando che non parte di uno che gira senza recinto.
    "sandbox": "docker",
    "docker_image": "python:3.12-slim",
    "sandbox_network": True,
    # --- Sculta (modellazione 3D, core/sculta.py) ---
    # Il tool compare al modello solo se la CLI si trova: sculta_cmd se
    # scritto, altrimenti ``sculta`` sul PATH, altrimenti ``npx -y sculta-3d``.
    "sculta_enabled": True,
    "sculta_cmd": "",
    # --- anteprime ---
    # Il pannello si apre da solo quando l'agente scrive un file con una resa
    # visiva (.md, .html, .svg, immagini, .pdf). Sui file di codice no: dieci
    # write_file di fila sarebbero dieci anteprime che nessuno ha chiesto.
    # All'avvio l'harness prova ad accendere Docker da solo, e alla scelta di
    # un workspace nuovo costruisce l'immagine se manca. Sono le due attese che
    # l'utente scopriva a meta' del primo turno, sotto forma di errore.
    "docker_autostart": True,
    "image_autobuild": True,
    "preview_enabled": True,
    # Porte pubblicate dal container verso 127.0.0.1, per far vedere nel
    # browser le applicazioni che l'agente avvia. E' una concessione sulla
    # tenuta della sandbox -- misurata: solo questa macchina, solo questo
    # intervallo -- quindi si puo' spegnere.
    "preview_ports_enabled": True,
    "preview_port_base": 8200,
    "preview_port_count": 4,
    # Porta di partenza del server che serve le anteprime di pagine. E' un
    # secondo server, minuscolo, su un'origine diversa da quella dell'harness:
    # e' cio' che permette all'iframe di avere `allow-same-origin` -- e quindi
    # localStorage, moduli ES e fetch -- senza che la pagina scritta dal
    # modello possa leggere le risposte delle nostre rotte. Si accende alla
    # prima anteprima e prova le dieci porte successive se quella e' occupata.
    # 0 = spento: le pagine tornano nell'iframe con origine opaca di prima.
    "preview_host_port": 8124,
    # Una pagina che parla con un backend spento non e' un'anteprima, e'
    # un'anteprima che mente. Se il progetto ne dichiara uno (Flask, FastAPI,
    # Django, Vite, package.json), l'harness lo avvia prima di mostrare.
    "preview_autostart_backend": True,
    # Quanto l'harness guida il modello. "guidato": tutte le reti, come sono
    # nate per i modelli piccoli. "capace": restano le reti meccaniche (disco,
    # protocollo, copertura, avanzamento), si spengono quelle comportamentali
    # che sui log di Qwen4 del 06-15/12/2026 scattavano a vuoto -- verifiche
    # rosse su sonde e installazioni, watchdog del pensiero, "fatto" senza
    # scritture. Le misure e l'elenco stanno in ``core/ciclo/profilo.py``.
    "profilo_agente": "guidato",
    # Il tool ``script``: il modello scrive un programma Python che chiama
    # read/write/edit/search/run come funzioni, gira nella sandbox, e nel
    # contesto torna solo cio' che stampa. Vedi ``core/strumenti/script.py``.
    "tool_script": True,
    # Il revisore dei casi limite: a fine turno, se il modello ha scritto
    # codice e ha una verifica verde, un sotto-turno senza la conversazione
    # cerca i casi che i test non coprono. Solo nel profilo "capace".
    # Vedi ``core/revisore.py``.
    "revisore": True,
    # A chiusura, le regole della richiesta che nessun test prova tornano al
    # modello; se la richiesta prende a modello un programma che nella sandbox
    # c'e', i valori attesi si chiedono a lui. Solo nel profilo "capace" e per
    # richieste lunghe. Spento finche' E1 non dice se serve
    # (docs/esperimenti/E1_REGOLE_E_PROGRAMMA_VERO.md). Vedi ``core/ciclo/regole.py``.
    "controllo_regole": False,
    # A che livello ragiona il revisore. "" = come sempre: pensiero spento, che
    # per glimmer su Basalt vuol dire il livello minimo (8 su 512). Un livello
    # della scala lo impone. Vuoto finche' la prova non dice se trova di piu'
    # (docs/esperimenti/CAMPAGNA_GLIMMER.md).
    "livello_revisore": "",
    # ``processo`` (server e worker in background con un nome) e ``simboli``
    # (definizioni, usi, elenco). Vedi ``core/strumenti/processi.py`` e
    # ``core/strumenti/simboli.py``.
    "strumenti_ricchi": True,
    # Dopo ogni scrittura di un .py, ruff sulle sole regole dei difetti certi
    # (sintassi, nomi non definiti). Tace se ruff non c'e'.
    "diagnostica_scritture": True,
    # Il tool ``lavoratore``: sotto-turni che scrivono dentro un perimetro di
    # file (``core/lavoratore.py``). Solo nel profilo "capace".
    "lavoratori": True,
    # Oltre qualche secondo ``run_command`` lascia il comando in background e
    # il modello prosegue; l'esito arriva come notifica. Spento di serie per
    # confrontare i benchmark. Vedi ``core/strumenti/attesa.py``.
    "comandi_in_background": False,
    # ``prova_patch``: confronta 1-3 modifiche su copie Docker prima di applicarle.
    # Spento di serie: sui benchmark del 19-20/12/2026 Qwen non lo ha mai scelto
    # da solo (0 turni su 10) e lo schema costa token a ogni passo. Vedi
    # ``docs/research/BENCHMARK_QWEN_PROVA_PATCH.md``.
    "prova_patch": False,
    # Controprove automatiche: dopo una modifica Python una sonda generata dal
    # modello gira su una copia Docker. Spente di serie: nessun guadagno misurato
    # e falsi positivi con le sonde libere (``docs/research/BENCHMARK_CONTROPROVE.md``).
    "controprove_automatiche": False,
    # efficienza
    # Se la richiesta ha piu' obiettivi e il modello lavora senza un piano,
    # l'harness glielo chiede. Vedi core/plan.py per il perche'.
    "require_plan": True,
    # Su un piano lungo il turno si ferma e te lo mostra prima di cominciare:
    # correggerlo costa dieci secondi, valutare trenta passi no.
    "plan_gate": True,
    # Il primo manage_plan del turno pretende il compito riscritto dal modello:
    # obiettivo, quando e' fatto, cosa e' ambiguo. Il 07/12/2026 Qwen4 ha letto
    # "fai un stl con sculta" come "scrivi un generatore STL in Python" e
    # l'utente ha dovuto chiederlo di nuovo: un "fatto quando" scritto avrebbe
    # nominato sculta. Vedi ``core/plan.py``, ``Plan.contratto``.
    "riformula_compito": True,
    # Interrompe un ragionamento che supera il 55% del budget di generazione
    # senza aver chiamato nessun tool. E' la difesa contro il modo di fallire
    # piu' costoso osservato: ottomila token di pensiero e zero azioni.
    "think_watchdog": True,
    # Monitor di avanzamento (``core/ciclo/avanzamento.py``): conta i passi
    # senza nessun effetto verificabile (una lettura nuova, una scrittura che
    # cambia il file, un test che passa, un punto del piano chiuso). A 6 lo
    # dice al modello e gli concede di chiudere spiegando cosa blocca; a 10
    # chiude il turno con un riepilogo invece di arrivare al tetto dei passi.
    "monitor_avanzamento": True,
    "strip_think_from_context": True,
    # Prefisso stabile per i server che non sanno riavvolgere la cache
    # (modelli ibridi: Basalt con glimmer-1.5). Misura del 20/12/2026: cache al
    # 9%, prefill pari a un terzo del turno. (Tenere la coda in cronologia
    # riusava la cache ma gonfiava il prompt fino a 226k token: scartato.)
    # ``livello_pensiero_fisso``: niente modulazione del livello di pensiero
    # passo per passo. Il template di glimmer scrive il livello nel prompt di
    # sistema: ogni cambio di livello costa il ricalcolo di tutto il prompt.
    "livello_pensiero_fisso": False,
    # Il ragionamento dei passi di **questo turno** torna al modello nel campo
    # ``reasoning_content``, dove il template di glimmer lo rimette al suo posto
    # (un messaggio "to=self"). E' un'altra cosa da ``strip_think_from_context``
    # spento, che lo lascia dentro il testo visibile. Nelle corse di dicembre
    # 2026 il 64% del ragionamento stava in passi senza scritture e spariva
    # prima di servire. Spento finche' la prova non dice se conviene
    # (docs/esperimenti/CAMPAGNA_GLIMMER.md).
    "rendi_pensiero": False,
    # Ai controlli di chiusura i test nuovi girano sul codice di inizio turno
    # (copia Docker usa e getta): quelli che passano lo stesso non provano le
    # correzioni e il modello lo sa prima del riepilogo. Benchmark estremo del
    # 20/12/2026: 10-11 difetti su 31 senza un test che li scoprisse.
    "test_sul_codice_di_partenza": False,
    "compact_old_tool_results": True,
    # Quando il contesto si riempie, il tratto vecchio viene riassunto da una
    # chiamata dedicata e tolto dalla vista del modello -- nella chat resta.
    # Costa una generazione e un ricalcolo del KV cache, per questo la soglia
    # e' alta: sotto non succede niente.
    "compact_history": True,
    # Prima del riassunto, la compattazione selettiva (``core/selezione.py``,
    # l'idea di fast-jev-compaction): si tolgono o si accorciano le chiamate
    # vecchie, il testo resta parola per parola, e se basta il riassunto non
    # si fa. spenta | laya (un ``laya-serve`` locale a ``laya_url`` decide
    # chiamata per chiamata; se non risponde, decidono le regole). "regole"
    # resta accettato ma non e' nella UI: sul replay del 26/09 evitava 0-2
    # riassunti su 24-27 tentativi -- da sole le regole non bastano.
    "compattazione_selettiva": "spenta",
    "laya_url": "http://127.0.0.1:8000/v1/systemone",
    # "multilingual": la conversazione e' in italiano. Di serie il checkpoint
    # inglese legge 512 token e questo 1.024 (fino a 8.192 con ``max_len``,
    # che pero' ``laya-serve`` non passa: vedi ``core/selezione.py``).
    "laya_modello": "multilingual",
    "compact_threshold": HISTORY_COMPACT_THRESHOLD,
    # Tetto in token: si compatta al piu' tardi qui, anche se la percentuale
    # sopra non e' stata raggiunta. Serve perche' la finestra e' cresciuta piu'
    # in fretta della soglia -- vedi ``compaction.TETTO_TOKEN_DEFAULT`` per i
    # numeri misurati. 0 = nessun tetto, torna al solo comportamento a
    # percentuale.
    "compact_max_tokens": COMPACT_MAX_TOKENS,
    # Ogni tratto compattato viene anche salvato in `<workspace>/.memoria/`,
    # cosi' com'e' e per sempre. Serve a due cose: il riassunto smette di
    # essere riassunto una seconda volta alla compattazione dopo, e il contesto
    # ne tiene solo una riga d'indice invece del testo.
    "libreria_concetti": True,
    # Alla chiusura di un punto di piano, il ragionamento dei passi che gli
    # sono appartenuti viene distillato in SCOPERTO/SCARTATO e archiviato in
    # `.memoria/`. Costa una chiamata per punto chiuso; scrive nella stessa
    # cartella della libreria, quindi senza `libreria_concetti` l'estratto
    # verrebbe scritto e mai riletto -- percio' l'harness lo esegue solo con
    # entrambe attive. Vedi `core/pensiero.py`.
    "estratto_pensiero": True,
    # A fine turno, nei progetti, l'harness aggiorna da solo la memoria del
    # progetto: un passo in piu' in coda alla conversazione (senza pensiero,
    # cache riusata) che torna aggiunte, correzioni e voci da togliere. Solo
    # dopo i turni che hanno lavorato: scritto file, lanciato comandi o chiuso
    # punti del piano. Vedi ``core/memoria_progetto.py``.
    "memoria_progetto": True,
    # I risultati troppo lunghi (stdout/stderr di run_command, elenchi di
    # search_files) vengono scritti interi in `<workspace>/.deposito/` prima
    # di essere troncati, e il risultato ne porta il percorso. Il costo in
    # contesto non cambia di un token: cambia che la coda tagliata smette di
    # essere perduta. Vedi `core/deposito.py`.
    "deposito_risultati": True,
    "deposito_max_mb": 64,
    # Git ombra: dopo ogni passo che ha toccato il workspace l'harness fa un
    # commit in un repository nascosto (``chat_sessions/.ombra/``, mai nel
    # progetto e mai nel suo `.git`). Serve all'undo vero, a sapere cosa e'
    # cambiato fra un turno e l'altro e a misurare il progresso sul diff.
    # Vedi ``core/ombra.py``.
    "git_ombra": True,
    # L'esploratore della delega sa a ogni passo quanti gliene restano, e
    # l'esito di ogni esplorazione resta scritto in `.memoria/.deleghe.json`.
    # Da quei fatti si ricavano al volo due frasi: l'avviso al figlio quando in
    # questo workspace le esplorazioni finiscono spesso i passi, e un esempio
    # vero di domanda ben posta in coda al sollecito. Vedi `core/spec_delega.py`.
    "spec_delega": True,
    "auto_env_header": True,
    # UI
    "theme_mode": "light",  # light | dark
    "show_right_panel": True,
    "show_left_sidebar": True,
    "expand_thoughts": True,
    # runtime
    "agent_running": False,
    "pending_prompt": None,
    "last_usage": {},
}


def resolve_tristate(value: Any, detected: bool | None) -> bool:
    """Traduce un'impostazione ``auto | si | no`` in un booleano.

    Con ``auto`` vince quello che il server dichiara del modello; se non lo
    sa dire, si sceglie il comportamento prudente (disattivato).
    """
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    if text in {"si", "sì", "yes", "true", "on", "1"}:
        return True
    if text in {"no", "false", "off", "0"}:
        return False
    return bool(detected)


THINK_LEVELS = ("low", "medium", "high", "max")

# A che livello si traduce ``native_think: auto`` quando il modello dichiara di
# saper ragionare. **Un livello e non ``True``**: `agent.think_for_step` scende
# di uno scalino col punto di piano aperto e di due dal terzo passo, ma sa
# farlo solo su una scala -- davanti a un booleano lascia tutto com'e'. Con
# ``auto`` quella modulazione era percio' inerte, e in silenzio.
#
# 'high' e non 'medium' perche' 'auto' vuol dire "fai tu": il primo passo di
# ogni turno deve restare quello che decide, ed e' da li' che gli scalini
# scendono. Chi vuole partire piu' basso sceglie il livello a mano.
THINK_AUTO_LEVEL = "high"


def resolve_think(value: Any, detected: bool | None) -> bool | str:
    """Come ``resolve_tristate``, ma conserva il livello di pensiero.

    Un livello esplicito e' un'informazione in piu' rispetto a "acceso":
    schiacciarlo su ``True`` butterebbe via proprio la manopola che serve a
    non pagare un ragionamento lungo per una modifica meccanica.
    """
    text = str(value or "").strip().lower()
    if text in THINK_LEVELS:
        return text
    return resolve_tristate(value, detected)
