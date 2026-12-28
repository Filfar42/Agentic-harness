"""System prompt e costruzione dell'environment header.

DIAGNOSI DEL PROMPT PRECEDENTE
------------------------------
Il vecchio system prompt conteneva questa direttiva:

    "CHAIN OF THOUGHT: Prima di eseguire qualsiasi operazione o dare una
     risposta, racchiudi il tuo ragionamento dentro i tag <think>..."

Su modelli instruct con function calling (Qwen2.5-coder, Llama 3.x, Mistral)
questa istruzione e' controproducente: obbliga il modello ad **aprire il canale
testuale** prima di poter agire. Una volta iniziato a generare testo, la
probabilita' di emettere il token speciale di tool call crolla, perche' il
template di chat mette i due canali in competizione. Il risultato osservato --
"i modelli non invocano i tool a meno che non vengano sollecitati" -- e' la
conseguenza diretta.

CORREZIONI APPLICATE
--------------------
1. Il ragionamento diventa **facoltativo e breve**, e viene esplicitamente
   dichiarato subordinato all'azione. Sui modelli con thinking nativo si usa
   invece il canale ``thinking`` di Ollama (parametro ``think=true``), che non
   compete con le tool call.
2. Si aggiunge una **tabella di trigger** esplicita: frase dell'utente ->
   tool da chiamare. E' la singola modifica con l'effetto maggiore sui modelli
   piccoli, che ragionano molto meglio per pattern-matching che per principi.
3. Si aggiunge un **environment header** con cwd, OS e albero del workspace.
   Senza contesto ambientale il modello non ha alcun motivo di chiamare
   ``list_files``: crede di sapere gia' cosa c'e'.
4. Si vieta esplicitamente di stampare JSON di tool call come testo, che era
   il comportamento che il vecchio parser regex di fallback cercava di salvare.
"""

from __future__ import annotations

from typing import Any

from .tools import platform_summary, workspace_snapshot

from .system_prompt import PROMPT_DI_SERIE_PRECEDENTI, SYSTEM_PROMPT, SYSTEM_PROMPT_LEAN


def pick_system_prompt(*, thinking: bool) -> str:
    """Prompt esteso o snello, secondo quello che il modello sa fare."""
    return SYSTEM_PROMPT_LEAN if thinking else SYSTEM_PROMPT


def is_stock_prompt(text: str) -> bool:
    """True se l'harness puo' scegliere il prompt da solo.

    Due casi: il testo e' **vuoto** -- cioe' nessuno ha chiesto niente di
    particolare -- oppure e' esattamente uno dei nostri.

    Il vuoto vale come "scegli tu" ed e' il gesto di ripristino: svuotare il
    campo nelle impostazioni rimette la scelta automatica. Serve, perche' qui
    c'e' una trappola silenziosa: il testo salvato nelle preferenze **vince
    sempre**, anche quando e' una copia di un nostro prompt di sei versioni
    fa. Quando il testo di riferimento cambia, quella copia smette di
    combaciare e diventa "personalizzato" senza che nessuno l'abbia
    personalizzato: da quel momento l'harness non sceglie piu' fra prompt
    esteso e snello, e ogni modifica fatta qui in ``prompts.py`` non arriva
    piu' al modello. Se ne accorge solo chi va a rileggere il campo.
    """
    testo = (text or "").strip()
    if not testo:
        return True
    # Anche le versioni di serie precedenti (``PROMPT_DI_SERIE_PRECEDENTI``):
    # una loro copia salvata e' esattamente la trappola descritta sopra.
    return testo in {
        SYSTEM_PROMPT.strip(), SYSTEM_PROMPT_LEAN.strip(),
        *(p.strip() for p in PROMPT_DI_SERIE_PRECEDENTI),
    }


# Clausola sul ragionamento, aggiunta SOLO quando il canale thinking nativo e'
# spento e serve la tendina del pensiero nella UI.
#
# Sta a parte perche' e' la parte del prompt che compete con il tool calling: su
# un modello instruct, ordinare di aprire il canale testuale prima di ogni
# azione abbassa la probabilita' che venga emesso il token di tool call. Qui il
# ragionamento e' dichiarato facoltativo e, soprattutto, superfluo proprio nel
# momento in cui serve una chiamata.
THINK_CLAUSE = """\

# Ragionamento (facoltativo)
Se una richiesta richiede di pianificare, puoi racchiudere qualche riga di \
ragionamento in <think>...</think> prima di rispondere. Quando invece la mossa \
successiva e' evidente, salta il ragionamento e chiama direttamente il tool: \
davanti a una chiamata a tool il pensiero non serve.\
"""


def build_system_prompt(base: str, *, native_think: bool) -> str:
    """Aggiunge la clausola sul pensiero solo se serve davvero.

    Con il canale ``thinking`` nativo attivo (qwen3, deepseek-r1) i tag
    ``<think>`` nel testo sono ridondanti: il modello ha gia' un canale
    separato, e chiederglieli due volte peggiora e basta.
    """
    if native_think or "<think>" in base:
        return base
    return base + THINK_CLAUSE


WEB_SEARCH_CLAUSE = """\

# Ricerca online (attiva per questo turno)
Hai a disposizione anche il tool ``web_search``: interroga un motore di \
ricerca e restituisce titolo, URL e snippet dei risultati. Usalo quando la \
risposta dipende da fatti attuali o esterni al workspace (notizie, versioni \
recenti, documentazione non presente nel progetto), con query brevi e \
specifiche; se citi un risultato indica l'URL. Non serve per cio' che sai \
gia' o che sta nel workspace: li' usi list_files/read_file come sempre.\
"""


def append_web_search_clause(base: str, *, enabled: bool) -> str:
    """Aggiunge la descrizione di web_search solo quando la modalita' e' attiva.

    Il vincolo dell'utente: con la ricerca online spenta il modello non deve
    neppure sapere che il tool esiste -- nessun schema tra i tools, nessuna
    riga nel prompt. Cosi' non ci prova una chiamata fantasma e non si pagano
    token per un tool indisponibile.
    """
    return base if not enabled else base + WEB_SEARCH_CLAUSE


# Oltre queste righe di differenze la nota non conviene piu': si riscrive
# l'albero nell'environment (un ricalcolo del prefisso, una volta) invece di
# far leggere al modello un elenco lungo quanto l'albero stesso.
MAX_RIGHE_AGGIORNAMENTO = 40
TAG_AGGIORNAMENTO = "aggiornamento_workspace"


def _voci_albero(albero: str) -> dict[str, str]:
    """``percorso -> dimensione`` (vuota per le cartelle) dall'albero testuale.

    Legge il formato di ``tools.workspace_snapshot``: due spazi per livello,
    ``nome/`` per le cartelle, ``nome (1,234 B)`` per i file, righe fra
    parentesi quadre come pie' di pagina.
    """
    voci: dict[str, str] = {}
    pila: list[str] = []
    for riga in albero.splitlines():
        if not riga.strip() or riga.lstrip().startswith(("[", "(")):
            continue
        livello = (len(riga) - len(riga.lstrip(" "))) // 2
        nome = riga.strip()
        del pila[livello:]
        if nome.endswith("/"):
            pila.append(nome[:-1])
            voci["/".join(pila) + "/"] = ""
            continue
        dimensione = ""
        if nome.endswith(" B)") and " (" in nome:
            nome, _, dimensione = nome.rpartition(" (")
            dimensione = dimensione[:-1]
        voci["/".join([*pila, nome])] = dimensione
    return voci


def aggiornamento_albero(base: str, adesso: str) -> tuple[str, bool]:
    """Cosa e' cambiato nel workspace rispetto all'albero dell'environment.

    Ritorna ``(nota, rifai_base)``. La nota e' vuota se non e' cambiato
    niente; ``rifai_base`` e' vero quando le differenze sono troppe per una
    nota e conviene riscrivere l'albero nell'environment.

    Esiste per il KV cache. L'albero stava nell'environment ed era riletto a
    ogni turno, con le dimensioni dei file: basta che un turno scriva un file
    perche' al turno dopo l'environment -- fuso nel primo messaggio di sistema
    -- sia diverso, e il server ricalcoli **tutta** la conversazione dal
    secondo blocco in poi. Su una chat da 40.000 token, a ogni messaggio
    dell'utente. Con l'albero fermo e le differenze accodate in cronologia,
    il prefisso resta quello del turno prima.
    """
    if base == adesso:
        return "", False
    prima, dopo = _voci_albero(base), _voci_albero(adesso)
    nuovi = sorted(p for p in dopo if p not in prima)
    rimossi = sorted(p for p in prima if p not in dopo)
    cambiati = sorted(
        p for p in dopo
        if p in prima and dopo[p] != prima[p] and not p.endswith("/")
    )
    righe = (
        [f"+ {p}" + (f" ({dopo[p]})" if dopo[p] else "") for p in nuovi]
        + [f"- {p}" for p in rimossi]
        + [f"~ {p} ({prima[p]} -> {dopo[p]})" for p in cambiati]
    )
    if not righe:
        # Cambiato solo il pie' di pagina (per esempio l'elenco troncato):
        # niente da dire che il modello possa usare.
        return "", False
    if len(righe) > MAX_RIGHE_AGGIORNAMENTO:
        return "", True
    nota = (
        f"<{TAG_AGGIORNAMENTO}>\n"
        "Differenze del disco, all'inizio di questo turno, rispetto all'albero "
        "in <environment> (+ nuovo, - rimosso, ~ dimensione cambiata):\n"
        + "\n".join(righe)
        + f"\n</{TAG_AGGIORNAMENTO}>"
    )
    return nota, False


def build_env_header(
    workspace: str,
    *,
    tool_names: list[str] | None = None,
    sandbox: str = "host",
    preview_ports: tuple[int, int] | None = None,
    albero: str | None = None,
) -> str:
    """Contesto ambientale iniettato dopo il system prompt.

    Nota sul caching: questa stringa e' **deterministica** a parita' di
    workspace. Non contiene timestamp ne' contatori, cosi' il prefisso del
    prompt resta byte-identico fra i passi agentici e il KV cache di Ollama
    viene riutilizzato invece di essere ricalcolato ad ogni passo.
    """
    tools_line = ", ".join(tool_names or [])
    # L'intervallo delle porte va detto qui e non nella descrizione del tool:
    # dipende dalle impostazioni di questa installazione, e un modello che
    # deve indovinare la porta la sbaglia. Resta deterministico -- cambia solo
    # quando l'utente cambia impostazione -- quindi il KV cache regge.
    ports_line = (
        f"porte_per_anteprime: {preview_ports[0]}-{preview_ports[1]} "
        "(pubblicate su 127.0.0.1; un'applicazione deve ascoltare su 0.0.0.0 "
        "e su una di queste porte per essere visibile)\n"
        if preview_ports
        else ""
    )
    shell_line = (
        "shell: container Linux isolato, il workspace e' montato su /work "
        "(usa percorsi relativi; fuori da /work non c'e' niente)\n"
        if sandbox == "docker"
        else f"shell: diretta sulla macchina, working directory {workspace}\n"
    )
    # ``albero`` lo passa il server quando riusa quello dell'inizio della
    # conversazione (vedi ``aggiornamento_albero``): la frase qui sotto deve
    # valere in entrambi i casi, quindi parla della nota e non di "adesso".
    contenuto = albero if albero is not None else workspace_snapshot(workspace)
    return (
        "<environment>\n"
        f"working_directory: {workspace}\n"
        f"platform: {platform_summary()}\n"
        f"{shell_line}"
        f"{ports_line}"
        f"tool_disponibili: {tools_line}\n"
        "\ncontenuto_del_workspace (letto dal disco):\n"
        f"{contenuto}\n"
        "</environment>\n\n"
        "Questo e' lo stato del disco quando e' stato letto: e' gia' la "
        "risposta a \"cosa c'e' nel progetto\", quindi non serve list_files per "
        "saperlo. Se da allora il disco e' cambiato, all'inizio del turno trovi "
        f"in cronologia una nota <{TAG_AGGIORNAMENTO}> con le differenze. Usa "
        "list_files solo per scendere oltre i livelli mostrati, o per rileggere "
        "una cartella dopo averci scritto dentro. Conosci i nomi dei file, non "
        "il loro contenuto: quello richiede read_file."
    )



def _human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def build_attachments_block(entries: list[dict] | None) -> str:
    """Elenco degli allegati della conversazione: nomi, non contenuti.

    Mettere qui il testo dei file sarebbe comodo per il modello e disastroso
    per la finestra di contesto: un CSV da poche centinaia di KB la satura da
    solo. L'agente vede che i file esistono e dove sono; se gli servono, li
    legge con ``read_file``, pagando i token solo quando c'e' un motivo.
    """
    if not entries:
        return ""
    lines = "\n".join(
        f"  - {e['path']} ({_human_size(int(e.get('size') or 0))})" for e in entries
    )
    return (
        "<allegati>\n"
        "File che l'utente ha allegato a questa conversazione:\n"
        f"{lines}\n"
        "</allegati>\n\n"
        "Sono gia' sul disco, dentro il workspace. Ne conosci nome e "
        "dimensione, non il contenuto: per leggerli usa read_file sul percorso "
        "indicato. Se la richiesta dell'utente riguarda uno di questi file, "
        "aprilo prima di rispondere invece di chiedere cosa contiene."
    )


# Iniettato una sola volta quando il modello produce testo che descrive
# un'azione senza chiamare alcun tool. Volutamente corto e imperativo.
TOOL_NUDGE = (
    "Hai risposto a parole, ma la richiesta riguarda il workspace e il testo "
    "non tocca il disco. Esegui adesso l'azione chiamando il tool appropriato "
    "(list_files, read_file, search_files, write_file, edit_file, run_command). "
    "Solo la chiamata, senza altro testo. Se davvero non serve nessun tool, "
    "dillo in una riga e spiega perche'."
)

# Iniettato quando il modello ha fatto la cosa giusta -- fermarsi e chiedere --
# ma l'ha fatta a parole. Il testo libero non arriva all'utente come domanda:
# resta nel flusso e il turno si chiude senza risposta. Il tool si', e mette
# davanti delle opzioni su cui l'utente puo' solo cliccare.
ASK_NUDGE = (
    "Hai fatto bene a fermarti: la richiesta non basta a decidere. Ma una "
    "domanda scritta a parole non arriva all'utente come domanda. Rifalla "
    "adesso chiamando ask_user_question, con le opzioni concrete fra cui vuoi "
    "che scelga. Solo la chiamata, senza altro testo."
)

# Iniettato quando il turno sta per chiudersi con una verifica verde che pero'
# non tocca il codice appena scritto. Il caso reale: funzione nuova, zero test,
# `pytest` su un altro file, "10 passed", "lavoro completato" -- e la funzione
# sul disco sbagliata su tutti i casi di riferimento.
COVERAGE_NUDGE = (
    "Fermo: hai aggiunto {symbols}, ma nessun file di test nomina questi "
    "simboli. La verifica che hai eseguito e' verde perche' misura altro "
    "codice, non quello che hai appena scritto: come prova che funzioni non "
    "vale niente. Scrivi adesso i test che lo esercitano davvero -- almeno un "
    "caso con un valore atteso esplicito, non solo un controllo di lunghezza o "
    "di tipo -- ed eseguili. Se sei convinto che non servano, dillo e spiega "
    "perche' invece di chiudere in silenzio."
)

# Controlli di chiusura anticipati (``core/agent.py``, ``_controlli_di_chiusura``).
# Arrivano quando il piano e' tutto chiuso e la verifica e' verde, cioe' nel
# momento in cui il modello sta per scrivere il riepilogo: prima, non dopo.
# Visto nel bench del 17/12/2026: riepilogo "tutto chiuso e verificato", poi la
# copertura e il revisore riaprivano il turno e l'utente vedeva il modello
# rimettersi a lavorare dopo aver detto di aver finito.
CONTROLLI_CHIUSURA_NOTA = (
    "<controlli_di_chiusura>\n"
    "Il piano e' tutto chiuso. Prima del riepilogo finale l'harness ha fatto i "
    "controlli di chiusura, e chiedono ancora lavoro:\n{voci}\n"
    "Correggi adesso e NON scrivere ancora il riepilogo finale. Quando chiudi, "
    "il riepilogo dica anche cosa hai corretto qui.\n"
    "</controlli_di_chiusura>"
)

# In coda a un sollecito che riapre il turno dopo una risposta che sembrava
# finale: quella risposta l'utente l'ha gia' letta.
RIAPERTA_SUFFISSO = (
    "\n\nLa tua risposta di prima l'utente l'ha gia' vista, segnata come "
    "provvisoria. Quando chiudi, apri la risposta finale con cosa hai corretto "
    "dopo di essa, poi il resto."
)

TEST_PARTENZA_NOTA = (
    "<test_sul_codice_di_partenza>\nL'harness ha fatto girare i test che hai "
    "scritto o cambiato in questo turno sul codice com'era all'inizio del turno, "
    "prima delle tue correzioni. Questi passano anche li':\n{test}\n"
    "Un test che passa sul codice vecchio non dimostra la correzione: non "
    "fallirebbe se il difetto tornasse. Per ognuno che doveva provare una "
    "correzione, fallo fallire sul caso corretto (un valore atteso esatto sul "
    "dato che prima veniva sbagliato). Se e' un test di regressione voluto, "
    "lascialo com'e'.\n</test_sul_codice_di_partenza>"
)

REVISIONE_NOTA = (
    "<revisione>\nUn revisore che non ha visto la conversazione ha "
    "scritto prove dei casi limite in .analisi/ e le ha eseguite. "
    "Queste falliscono:\n{rilievi}\nCorreggi quelli che sono "
    "difetti veri; se uno e' voluto, dillo nella risposta finale.\n"
    "</revisione>"
)

# Iniettato quando il turno ha usato dei tool ma si e' chiuso senza una parola.
# Senza questo, con i modelli piccoli l'utente si ritrova davanti a delle
# tendine chiuse e nessuna spiegazione.
SUMMARY_NUDGE = (
    "Hai usato dei tool ma questo passo non ha prodotto niente: ne' una "
    "chiamata ne' una parola.\n"
    "**Se la richiesta non e' ancora soddisfatta per intero, non chiudere: "
    "riprendi da dove eri e fai la prossima azione.** Rileggi cosa ti era stato "
    "chiesto -- spesso una richiesta ha due meta' e ci si ferma dopo la prima.\n"
    "Se invece hai davvero finito, chiudi con un messaggio breve in questo "
    "formato, senza altre chiamate a tool:\n"
    "Fatto: solo i risultati confermati non ancora comunicati.\n"
    "Verifica: solo comando ed esito reale; se e' rosso dillo.\n"
    "Poi: solo i punti realmente aperti e la prima mossa. Ometti la voce se non ce ne sono.\n"
    "Ogni fatto compare una volta sola: niente cronologia, preamboli o parafrasi "
    "di testo gia' mostrato all'utente.\n"
)

# Iniettato quando il turno starebbe per chiudersi con una verifica rossa.
# E' il pezzo che trasforma il ciclo di self-correction da buona intenzione a
# comportamento: un modello piccolo, davanti a un test fallito, tende a
# riassumere e chiudere come se avesse finito.
VERIFY_NUDGE = (
    "Il comando `{command}` e' fallito (exit code {code}) e non l'hai ancora "
    "sistemato: il lavoro non e' finito.\n"
    "Rileggi lo stderr del risultato qui sopra, individua file e riga e correggi "
    "con edit_file (se non ricordi il contenuto esatto, prima read_file). "
    "Rilancia `{command}` **dopo** aver cambiato qualcosa: rieseguirlo identico "
    "senza una modifica in mezzo ti ridara' lo stesso rosso, e ti costa un passo.\n"
    "Se questo rosso e' il risultato che ti aspettavi -- un test scritto apposta "
    "per riprodurre un bug prima di correggerlo -- non ti blocca: il piano puo' "
    "andare avanti lo stesso, e la verifica resta segnata finche' non e' verde.\n"
    "Fallo adesso, con una chiamata a tool: non rispondere a parole."
)

# Le tre diagnosi dell'arbitro del progresso (``core/ciclo/avanzamento.py``):
# dopo ``AVVISA_DOPO`` passi di fila senza effetti nuovi, l'arbitro dice quale
# forma ha la serie. Fino al 07/12/2026 erano tre reti con un contatore
# ciascuno sul turno intero; i testi sono gli stessi, cambia chi decide quando
# sono veri. I primi caratteri restano quelli che ``scripts/analisi_sessioni``
# usa per riconoscerli.
#
# Oscillazione: un file torna a un contenuto che aveva gia' avuto nel turno.
OSCILLAZIONE_NUDGE = (
    "Il file `{file}` e' tornato a un contenuto che aveva gia' avuto in questo "
    "turno (ritorni: {quante}), e da allora non e' cambiato niente di "
    "verificabile: stai facendo e disfacendo la stessa modifica.\n"
    "Fermati prima di riscriverlo. Rileggi l'errore che ti ha fatto cambiare "
    "idea l'ultima volta, scegli UNA delle versioni e verificala con un "
    "comando. Se nessuna delle due passa, il problema non e' in quelle righe: "
    "leggi il file e la riga che il traceback indica."
)

# Stallo: la stessa chiamata fallita, senza modifiche in mezzo.
STALLO_NUDGE = (
    "Hai chiamato `{tool}` {quante} volte di fila con lo stesso esito e senza "
    "cambiare niente in mezzo: ripetere non lo sbloccera'.\n"
    "Scegline una: (1) leggi con read_file il file che l'errore indica e cambia "
    "il codice; (2) isola il problema con un comando piu' piccolo -- un singolo "
    "test, un import; (3) se la decisione spetta all'utente, chiedi con "
    "ask_user_question. Se non si applica nessuna delle tre, chiudi il turno "
    "dicendo cosa resta rosso e perche'."
)

# Iniettato quando lo stesso comando fallisce piu' volte allo stesso modo:
# ripeterlo non lo aggiustera', e senza questo l'agente cicla fino a esaurire
# i passi disponibili.
LOOP_NUDGE = (
    "Hai eseguito `{command}` {count} volte e continua a fallire nello stesso "
    "modo: ripeterlo non lo sistemera'.\n"
    "Cambia approccio: rileggi con read_file il file che l'errore indica per "
    "vedere com'e' davvero adesso, oppure isola il problema con un comando piu' "
    "piccolo (un singolo test, un import). Se il problema e' una scelta che "
    "spetta all'utente -- una dipendenza da installare, un requisito ambiguo -- "
    "chiedi con ask_user_question invece di insistere."
)

# Ripetizione: la stessa chiamata, con gli stessi argomenti, rifatta senza che
# niente sia cambiato in mezzo.
#
# E' il modo di guasto agentico piu' comune e l'unico che l'harness non
# copriva: ``VerificationTracker`` guarda i comandi che *falliscono*,
# ``esplorazioni_di_fila`` conta le esplorazioni ma non si accorge che sono la
# stessa. Una lettura che riesce e viene rifatta costa un passo e una seconda
# copia dello stesso file in contesto, e nessuno la vedeva.
RIPETIZIONE_NUDGE = (
    "Hai gia' chiamato `{tool}` con questi stessi argomenti {quante} volte "
    "senza che nel frattempo cambiasse niente, e il risultato e' stato lo "
    "stesso: e' ancora qui sopra nella conversazione, scorri indietro e usalo.\n"
    "Se ti serve qualcosa che quel risultato non conteneva, cambia la chiamata "
    "-- un altro file, un'altra porzione, un altro strumento -- oppure di' cosa "
    "manca invece di richiedere la stessa cosa."
)

# Iniettato quando il modello rilegge righe che ha gia' visto (e che non sono
# cambiate), di solito dopo una compattazione: la cronologia e' stata riassunta
# e prova a rimettersi tutto in contesto prima di scrivere. Con file grandi il
# contesto si riempie di nuovo prima della scrittura e il giro ricomincia
# (benchmark del 16/12/2026: 300 passi cosi').
RILETTURA_NUDGE = (
    "Stai rileggendo righe di `{file}` che hai gia' letto in questo turno e che "
    "non sono cambiate ({quante} volte). Se lo fai perche' la cronologia e' stata "
    "riassunta, rileggere tutto prima di scrivere non funziona: il contesto si "
    "riempie di nuovo e il riassunto successivo te lo toglie ancora.\n"
    "Scrivi adesso, a pezzi: crea il file con la parte che sai gia' fare (per "
    "esempio i test di un solo modulo), eseguilo, poi aggiungi il resto con "
    "edit_file. Per ogni pezzo leggi solo le righe che servono a quel pezzo "
    "(search_files per trovarle). Le decisioni prese prima della "
    "compattazione sono nel riassunto e in .memoria/: non rifarle."
)

# Variante del riepilogo per un turno che si chiude comunque in rosso:
# il riepilogo deve dire la verita', non arrotondare.
FAILED_SUMMARY_NUDGE = (
    "Chiudi adesso con un messaggio breve, e sii esplicito sul fatto che la "
    "verifica NON passa. Queste sono rimaste rosse:\n"
    "{verifiche}\n"
    "Fatto: solo i risultati confermati non ancora comunicati.\n"
    "Verifica: solo comando ed esito reale; se e' rosso dillo.\n"
    "Poi: solo i punti rimasti aperti e la prima mossa.\n"
    "Ogni fatto compare una volta sola: niente cronologia o parafrasi del "
    "testo gia' mostrato.\n"
    "Solo testo, nessuna nuova chiamata a tool."
)

# Iniettato quando il modello stampa una tool call come testo JSON.
JSON_LEAK_NUDGE = (
    "Hai stampato una chiamata a tool come testo JSON: cosi' non viene eseguita. "
    "Riemetti la stessa chiamata usando il meccanismo nativo di function calling."
)

# Iniettato quando la generazione e' stata tagliata dal tetto di num_predict.
#
# E' il caso che l'harness non sapeva riconoscere, e che sui modelli di
# ragionamento e' il piu' frequente di tutti: il modello pianifica l'intero
# compito nel canale di pensiero, finisce i token e chiude il turno senza aver
# emesso nulla. L'harness lo scambiava per "ha risposto a parole" e gli
# rispondeva "esegui l'azione", che davanti a una risposta *vuota* non vuol
# dire niente. Qui invece gli si dice la cosa vera: non hai finito di pensare,
# hai finito i token.
RISPOSTA_TAGLIATA_NUDGE = (
    "La tua risposta si e' fermata a meta': hai finito i token generabili in un "
    "passo. Se restava lavoro da fare, fallo adesso con una chiamata a tool. Se "
    "era il messaggio finale, riscrivilo intero e piu' corto."
)

SUPERATA_NUDGE = (
    "L'ultima verifica verde (`{comando}`) non vale per il codice di adesso: "
    "{perche}. Rilanciala con run_command prima di chiudere. Se e' troppo lenta "
    "lancia i test dei file cambiati. Se non si puo' eseguire, scrivi nella "
    "risposta finale che il codice attuale non e' verificato."
)

INDEBOLITI_NUDGE = (
    "La suite era rossa ed e' tornata verde, ma nel frattempo i test che c'erano "
    "prima del tuo lavoro hanno perso qualcosa:\n{elenco}\n"
    "Se l'utente non te l'ha chiesto, ripristinali e correggi il codice. Se la "
    "richiesta cambia davvero la specifica, lasciali e dillo nella risposta "
    "finale, test per test."
)

TRUNCATED_NUDGE = (
    "Il tuo ragionamento e' stato **troncato**: hai esaurito i token generabili "
    "in un passo ({tokens}) prima di arrivare a un'azione, quindi non e' "
    "arrivato niente ne' a me ne' all'utente.\n"
    "Non e' un problema di quanto sei bravo a pianificare: e' che stai "
    "pianificando troppo in una volta. Il turno ha piu' passi, e quello che "
    "decidi adesso lo ritrovi scritto al passo dopo.\n"
    "Adesso: niente ragionamento lungo. Decidi la **prossima singola azione** "
    "ed emetti la tool call, oppure -- se il compito ha piu' punti -- scrivi "
    "prima il piano con manage_plan e fermati li'."
)

# Iniettato quando il watchdog ha chiuso lo stream a meta' ragionamento.
#
# Differenza dal precedente: qui il taglio l'abbiamo fatto noi, prima che lo
# facesse num_predict, quindi il modello ha ancora budget per agire. Il tono
# cambia di conseguenza -- non "e' andata male", ma "ti ho fermato apposta".
THINK_WATCHDOG_NUDGE = (
    "Ti ho interrotto: eri a {tokens} token di ragionamento senza aver ancora "
    "chiamato un tool. A quel ritmo il budget finisce prima dell'azione e il "
    "turno si chiude a vuoto -- e' gia' successo.\n"
    "Il ragionamento serve a scegliere la mossa successiva, non a risolvere "
    "tutto il compito in testa. Quello che stavi pianificando non va perso se "
    "lo scrivi: usa manage_plan.\n"
    "Adesso fai una cosa sola, subito: il piano con manage_plan se il compito "
    "ha piu' punti, altrimenti la prima tool call concreta. Poche righe di "
    "pensiero, non di piu'."
)

# Iniettato quando la richiesta ha piu' azioni e il modello e' partito a
# lavorare senza un piano.
PLAN_NUDGE = (
    "Questa richiesta contiene piu' azioni distinte e non hai un piano.\n"
    "Scrivilo adesso con manage_plan action='set': 3-8 punti, uno per "
    "obiettivo verificabile, nell'ordine in cui li affronterai, e accanto "
    "obiettivo e fatto_quando: il compito riscritto con parole tue. Non e' "
    "burocrazia: e' l'unico posto dove lo stato del lavoro sopravvive: il tuo "
    "ragionamento viene scartato dal contesto ad ogni turno, il piano no. "
    "Serve anche all'utente, che lo vede aggiornarsi mentre lavori.\n"
    "Solo la chiamata a manage_plan, senza altro testo: il primo punto si apre "
    "da solo. Da li' in poi ogni action='complete' apre il successivo, quindi "
    "chiudi ogni punto NELLO STESSO PASSO dell'ultima azione che lo conclude "
    "-- una chiamata in piu' in quel passo, non un passo in piu'."
)

# Il turno ha esaurito i passi senza scrivere una parola. Non e' un sollecito:
# e' il prompt di sistema di **una chiamata sola e senza tool**, perche' un
# sollecito avrebbe bisogno di un passo successivo e non ce n'e' piu' uno.
#
# Perche' serve: `SUMMARY_NUDGE` copre il turno che si chiude da solo, e ha in
# guardia `step < max_steps` — cioe' non copre il turno esaurito, che e'
# esattamente quello lungo e faticoso in cui l'utente ha piu' bisogno di sapere
# cos'e' successo. Misurato il 23/08/2026: la sessione 20260820_112642 ha
# prodotto 21 passi, 46 risultati di tool, 124.877 caratteri di ragionamento e
# **zero caratteri di risposta**, mai. L'utente ha visto delle tendine aprirsi
# e chiudersi, e nient'altro.
PROMPT_RIEPILOGO_FINALE = """\
I passi a disposizione per questo turno sono finiti. Non puoi piu' chiamare \
tool: quello che hai davanti e' tutto quello che avrai.

Scrivi ORA all'utente, in italiano, cosa e' successo. E' l'unica cosa che \
vedra' di questo turno: senza, resta davanti a delle tendine chiuse.

Tre cose, brevi, in questo ordine:
1. **Cosa hai fatto davvero**, con i file toccati. Solo azioni riuscite: se un \
comando e' fallito dillo con l'errore, non contarlo fra le cose fatte.
2. **Dove ti sei fermato** e perche' -- i passi finiti non sono una scusa, \
sono un fatto: di' a che punto era il lavoro.
3. **La prossima mossa**, una riga: cosa dovresti fare al turno dopo.

Ogni fatto compare una volta sola e in una sola delle tre sezioni. Niente \
preamboli, scuse, cronologia, parafrasi di testo gia' mostrato o elenchi di \
intenzioni. Non promettere di fare qualcosa adesso: adesso e' finita. \
Scrivi solo testo per l'utente: una chiamata a tool scritta qui non verrebbe \
eseguita.\
"""

# Iniettato quando il modello sta esplorando a mano da parecchi passi senza
# aver mai delegato. Misurato il 23/08/2026: l'esplorazione fatta dal padre --
# read_file, search_files, list_files -- vale il 46% dei token di risultato che
# restano in contesto per sempre, mentre `esplora` compare in 4 sessioni su 24.
# Il tool c'e' e funziona: quello che manca e' che qualcuno lo nomini nel
# momento in cui servirebbe.
DELEGA_NUDGE = (
    "Sono {quante} letture di fila senza scrivere niente: stai esplorando. "
    "Ogni file che apri resta nel tuo contesto per tutto il resto del lavoro, "
    "anche quando ti e' servito una volta sola.\n"
    "Se quello che ti manca e' ancora una domanda -- 'dove sta X', 'chi usa "
    "Y', 'come si lancia Z' -- passala a `esplora`: legge lui, e a te torna "
    "solo la risposta. Se invece hai gia' trovato quello che cercavi, vai "
    "avanti e ignora questo messaggio."
)

# Coda al sollecito quando in questo workspace una delega ha gia' funzionato.
# Un esempio vero vale piu' di tre righe di istruzioni sulla forma giusta, e
# costa venti token nel punto in cui il modello sta gia' leggendo il sollecito:
# fuori di qui sarebbe un elenco in coda al contesto pagato a ogni passo per
# essere letto una volta ogni tanto. Il testo si ricava dai fatti al momento
# (vedi ``core/spec_delega.py``): se l'evidenza sparisce, la frase sparisce.
DELEGA_ESEMPIO = (
    "\nIn questo workspace ha funzionato una domanda cosi': «{domanda}»."
)

# Variante del riepilogo quando c'e' un piano: il riassunto non si fa a
# memoria, si legge da quello che e' stato dichiarato punto per punto.
PLAN_SUMMARY_NUDGE = (
    "Chiudi adesso il turno con un messaggio breve, costruito **sul piano** "
    "({summary}):\n"
    "Fatto: solo i risultati confermati dei punti chiusi non ancora comunicati.\n"
    "Verifica: solo comando ed esito reale; se e' rosso dillo.\n"
    "Poi: solo i punti rimasti aperti e la prima mossa. Ometti la voce se non ce ne sono.\n"
    "Non dichiarare fatto un punto che nel piano non risulta chiuso. "
    "Ogni fatto compare una volta sola: niente cronologia o parafrasi del "
    "testo gia' mostrato. "
    "Solo testo, nessuna nuova chiamata a tool."
)


# ---------------------------------------------------------------------------
# Reti nuove del 25/09/2026 (vedi ``core/ciclo/reti.py``)
# ---------------------------------------------------------------------------

# La chiamata e' finita nel canale testuale. Non e' "hai risposto a parole" --
# il modello ha provato a chiamare il tool, nel posto sbagliato -- e dirgli la
# cosa sbagliata e' il modo per ottenere la mossa sbagliata. Osservato: col
# sollecito generico il modello rispondeva "Fatto." senza aver toccato il file.
CANALE_NUDGE = (
    "La chiamata a {tool} e' finita nel testo della risposta, scritta come "
    "JSON: cosi' non e' stata eseguita e non ha prodotto nessun effetto.\n"
    "Riemettila adesso con il meccanismo nativo di function calling, con gli "
    "stessi argomenti e senza testo attorno."
)

# La chiamata e' stata tagliata dal tetto dei token prima di chiudersi. Fino al
# 28/12/2026 passava per una chiamata "scritta come testo": il modello la
# rifaceva uguale, si ritagliava allo stesso punto e il turno finiva in errore.
TAGLIATA_NUDGE = (
    "La chiamata a `{tool}` non e' stata eseguita: era troppo lunga ({caratteri} "
    "caratteri) e il limite di token l'ha tagliata prima della fine.{giro}\n"
    "Non riscriverla uguale: si taglierebbe di nuovo. Falla molto piu' corta. Se ti "
    "servono molti casi o dati, non elencarli: generali con cicli, "
    "`itertools.product` o `random`. Se e' un file lungo, scrivine adesso solo la "
    "prima parte, completa e funzionante, e aggiungi il resto con chiamate successive."
)
TAGLIATA_GIRO = (
    " Eri finito in un giro: la parte finale ripete sempre `{pezzo}`."
)

# Il modello ha scritto da se' un <tool_response>. Sono i risultati che
# l'harness scrive dopo l'esecuzione: inventarli vuol dire ragionare su un
# esito che non esiste.
TOOL_RESPONSE_NUDGE = (
    "Hai scritto tu un <tool_response>: i risultati dei tool li scrive solo "
    "l'harness, dopo averli eseguiti. Non e' stato eseguito niente e quel "
    "risultato non esiste. Chiama il tool con il function calling e aspetta "
    "il suo risultato vero."
)

# Risposta finale con il piano ancora aperto: la "vittoria dichiarata troppo
# presto" dei compiti lunghi. Le tre uscite sono le stesse del resto
# dell'harness: continuare, saltare con una nota, chiedere.
PIANO_APERTO_NUDGE = (
    "Il piano ha ancora {quanti} punti aperti ({elenco}), e la risposta che hai "
    "scritto chiude il turno come se il lavoro fosse finito.\n"
    "Se c'e' ancora lavoro, fai adesso la prossima azione del punto {punto}. Se "
    "un punto non serve piu', chiudilo con manage_plan action='skip' e una nota "
    "che dica perche'. Se ti serve una decisione dell'utente, chiedila con "
    "ask_user_question."
)

# "Fatto" su una richiesta di modifica, e in questo turno nessuna scrittura
# riuscita. Il fatto e' verificabile dall'harness, quindi si dice il fatto.
SENZA_PROVA_NUDGE = (
    "Dichiari il lavoro fatto, ma in questo turno non c'e' nessuna scrittura "
    "riuscita: sul disco non e' cambiato niente.\n"
    "Se la modifica serve, falla adesso con edit_file o write_file. Se invece "
    "non serve, dillo in una riga e spiega perche'."
)

# Il monitor di avanzamento (``core/ciclo/avanzamento.py``): per troppi passi
# non e' successo niente di verificabile. Si dicono i fatti e le tre uscite;
# da qui una chiusura onesta non viene piu' rimandata indietro.
RIORIENTA_NUDGE = (
    "Negli ultimi {passi} passi non e' cambiato niente di verificabile: nessun "
    "file nuovo letto, nessuna scrittura andata a segno, nessuna verifica "
    "passata, nessun punto del piano chiuso.\n"
    "Ultime chiamate: {ultime}.\n"
    "Continuare cosi' consuma i passi senza avvicinarti al risultato. Scegli "
    "adesso una di queste tre:\n"
    "1. cambia approccio: riscrivi il piano con manage_plan action='set' "
    "partendo da cio' che hai scoperto;\n"
    "2. se ti manca una decisione o un'informazione che ha solo l'utente, "
    "chiedila con ask_user_question;\n"
    "3. se sei bloccato, chiudi il turno dicendo cosa blocca e cosa hai gia' "
    "provato."
)

# Il riepilogo forzato quando il turno lo ha chiuso il monitor, non il tetto
# dei passi. La frase del riepilogo normale ("i passi sono finiti") qui
# sarebbe falsa -- e una frase falsa diventa una convinzione.
PROMPT_RIEPILOGO_STALLO = """\
L'harness ha fermato questo turno: per troppi passi di fila non e' cambiato \
niente di verificabile. Non puoi piu' chiamare tool.

Scrivi ORA all'utente, in italiano, cosa e' successo. Tre cose, brevi:
1. **Cosa hai fatto davvero**, con i file toccati. Solo azioni riuscite.
2. **Dove sei bloccato**, e cosa hai gia' provato senza esito: e' la parte \
che serve all'utente per sbloccarti.
3. **Cosa ti servirebbe** per andare avanti, in una riga.

Ogni fatto compare una volta sola. Niente preamboli, scuse o promesse.\
"""


def render_verifiche_aperte(pendenti: list[Any]) -> str:
    """Le verifiche rosse, in coda al contesto: il cammino critico non si perde.

    Stanno anche in cronologia, ma in mezzo, e dopo una compattazione solo nel
    riassunto. In coda sono l'ultima cosa che il modello legge prima di agire
    (*lost in the middle*), e costano una riga per verifica.
    """
    if not pendenti:
        return ""
    righe = [
        f"- `{getattr(v, 'comando', '?')}`: rossa (exit {getattr(v, 'returncode', '?')}, "
        f"{getattr(v, 'tentativi', 0)} tentativ{'o' if getattr(v, 'tentativi', 0) == 1 else 'i'})"
        for v in pendenti[:4]
    ]
    return "<verifiche_aperte>\n" + "\n".join(righe) + "\n</verifiche_aperte>"


def render_promemoria_batch(passi: int) -> str:
    """Dopo piu' passi con una sola lettura: le chiamate indipendenti vanno insieme."""
    return (
        "<avanzamento>\n"
        f"Negli ultimi {passi} passi hai letto un file alla volta. Se te ne "
        "servono altri, chiedili tutti in questo passo: le chiamate indipendenti "
        "partono insieme e risparmi un passo per ciascuna.\n"
        "</avanzamento>"
    )


def render_ripresa(checkpoint: dict[str, Any], piano_aperto: list[str]) -> str:
    """La nota di consegna fra un turno interrotto e il "continua" dell'utente.

    La scrive l'harness con i fatti che ha registrato -- esiti, impronte,
    conteggi -- e non il modello: un riassunto in prosa puo' dimenticare
    proprio il rosso o la strada gia' fallita, un elenco di fatti no.
    """
    motivi = {
        "max_steps": "i passi del turno sono finiti",
        "stallo": "l'harness l'ha fermato per mancanza di progresso",
        "stopped": "l'utente l'ha interrotto",
        "finestra_piena": "la finestra di contesto era piena",
        "reasoning_budget": "e' finito il budget dei recuperi",
        "error": "si e' chiuso con un errore",
    }
    righe = [
        "<ripresa>",
        f"Il turno precedente si e' fermato al passo {checkpoint.get('passi', '?')}: "
        f"{motivi.get(str(checkpoint.get('motivo')), str(checkpoint.get('motivo')))}.",
    ]
    if piano_aperto:
        righe.append("Punti del piano ancora aperti: " + "; ".join(piano_aperto[:5]) + ".")
    rosse = checkpoint.get("verifiche_rosse") or []
    if rosse:
        righe.append("Verifiche ancora rosse (sono di nuovo nel registro di questo turno):")
        righe.extend(
            f"- `{v.get('comando')}` (exit {v.get('returncode')}, {v.get('tentativi')} tentativi)"
            for v in rosse[:4]
        )
    falliti = checkpoint.get("falliti") or []
    if falliti:
        righe.append("Chiamate gia' fallite piu' volte, da non ripetere uguali:")
        righe.extend(f"- {f.get('tool')} {f.get('argomenti')} ({f.get('volte')} volte)"
                     for f in falliti[:5])
    scritti = checkpoint.get("scritti") or []
    if scritti:
        righe.append("File scritti nel turno precedente: " + ", ".join(scritti[:10]) + ".")
    righe.append("</ripresa>")
    return "\n".join(righe)


# ---------------------------------------------------------------------------
# Estratto del pensiero alla chiusura di un punto di piano
# ---------------------------------------------------------------------------
# Misurato il 23/08/2026 su quattro sessioni qwen3.8: 2.427.071 caratteri
# pensati contro 108.970 di risposte -- 22 a 1 -- e tutto buttato a fine passo
# (`strip_think_from_context`). Dentro non c'e' ripetizione (8-grammi ripetuti
# 0,5%, somiglianza fra blocchi consecutivi 0,15): il modello **delibera**, e
# quella deliberazione contiene fatti verificati che nessun altro posto
# registra. Il 10,1% e' ripensamento ('wait', 'actually') e il 5,9%
# auto-istruzioni: e' quello che va lasciato indietro.
#
# Perche' alla chiusura di un punto e non ad ogni passo: `manage_plan
# action='complete'` **pretende** gia' una nota e ne ha ottenute 23 su 24 in
# tre sessioni, mentre `manage_notes`, che la propone e basta, e' stato usato 0
# volte su 42 conversazioni. Il rito batte l'invito: l'estratto si attacca al
# rito che gia' funziona, e costa una chiamata per punto invece che per passo.
#
# In italiano, e non e' un dettaglio di gusto: 344 blocchi su 350 pensano in
# inglese mentre i punti di piano sono in italiano, e `libreria.precarico`
# ripesca incrociando **lessicalmente** le parole del punto aperto con i titoli
# delle voci. Un estratto in inglese scriverebbe una libreria che nessun
# precarico sa piu' ritrovare.
PROMPT_ESTRATTO_PENSIERO = """\
Ricevi il ragionamento grezzo di un agente di programmazione lungo un solo \
punto di lavoro, che adesso e' chiuso. Quel ragionamento sta per essere \
cancellato: e' l'unico posto in cui sono passati certi fatti.

Tieni solo cio' che sarebbe costoso riscoprire. In italiano, senza preamboli, \
in punti elenco brevi, sotto queste due voci (salta quella vuota):
SCOPERTO: fatti tecnici verificati -- errori veri con il loro testo, versioni, \
percorsi, firme di funzione, comandi che funzionano, vincoli dell'ambiente.
SCARTATO: strade provate che non hanno funzionato, e perche'. Servono a non \
rifarle.

Butta senza pieta': i ripensamenti ('aspetta', 'in realta''), le \
auto-istruzioni ('dovrei...'), i piani su cosa fare dopo, le riformulazioni \
della richiesta, e tutto cio' che e' gia' evidente dal testo del punto.

Regole: solo cose presenti nel ragionamento, mai dedotte e mai completate a \
intuito. Un'ipotesi che il ragionamento non ha verificato non e' uno SCOPERTO: \
o la ometti, o scrivi che era un'ipotesi. Se non resta niente che valga la \
pena conservare, rispondi esattamente NIENTE e nient'altro.\
"""


# ---------------------------------------------------------------------------
# Quanto costa davvero il blocco fisso
# ---------------------------------------------------------------------------


def costi_del_prefisso() -> dict[str, int]:
    """Il peso in token di prompt e schemi, misurato adesso.

    I numeri stavano nei commenti -- "il prompt snello occupa 612 token", "gli
    schemi ~1.790" -- ed erano sbagliati di 4,9x e 2,4x: erano veri quando
    qualcuno li ha misurati, e sono invecchiati in silenzio mentre i testi
    crescevano. Un numero che si ricalcola non puo' mentire, e un test puo'
    controllare che il rapporto fra i due percorsi sia ancora quello che
    giustifica la scelta automatica.

    Importa i tool qui dentro e non in testa al modulo perche' ``tools``
    importa ``prompts``: il giro si chiude solo a runtime.
    """
    import json

    from .textutils import estimate_tokens
    from .tools import TOOLS_SCHEMA, TOOLS_SCHEMA_LEAN

    def _schema(s: list) -> int:
        return estimate_tokens(json.dumps(s, ensure_ascii=False))

    return {
        "prompt_esteso": estimate_tokens(SYSTEM_PROMPT),
        "prompt_snello": estimate_tokens(SYSTEM_PROMPT_LEAN),
        "schemi_estesi": _schema(TOOLS_SCHEMA),
        "schemi_snelli": _schema(TOOLS_SCHEMA_LEAN),
    }
