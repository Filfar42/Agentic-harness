"""Gli schemi di function calling: completi, snelli e condizionali.

Novecento righe di testo per il modello. Separate dalle implementazioni
perche' cambiano per ragioni diverse: uno schema si ritocca per come il
modello lo legge, un tool per cosa fa sul disco.

I nomi e i tipi dei parametri sono il contratto con il modello e con
``validate_tool_arguments``: non si toccano per accorciare.
"""

from __future__ import annotations

from typing import Any

from .. import sculta as sculta_mod
from .nomi import (
    ASK_USER_TOOL,
    DELEGA_TOOL,
    NOTES_TOOL,
    PLAN_TOOL,
    PREVIEW_TOOL,
    SCULTA_TOOL,
    WEB_FETCH_TOOL,
    WEB_SEARCH_TOOL,
    WIKI_SEARCH_TOOL,
)
from .script import SCRIPT_TOOL


# ---------------------------------------------------------------------------
# Schemi di function calling
# ---------------------------------------------------------------------------

_SCHEMA_DI_BASE: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": (
                "Elenca l'albero di file e cartelle del workspace. USALO PER PRIMO "
                "ogni volta che devi orientarti nel progetto, prima di leggere o "
                "scrivere qualsiasi file, e ogni volta che l'utente nomina un file "
                "di cui non conosci il percorso esatto. Con 'pattern' cerca invece i "
                "file per nome a qualunque profondita'. Ignora automaticamente "
                ".git, node_modules, .venv e le cartelle di build."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "subfolder": {
                        "type": "string",
                        "description": "Sottocartella relativa alla radice. Default '.' (radice).",
                    },
                    "depth": {
                        "type": "integer",
                        "description": "Livelli di profondita' da esplorare, 1-4. Default 2.",
                    },
                    "pattern": {
                        "type": "string",
                        "description": (
                            "Modello di nome file, es. 'test_*.py' o '*.csv'. Se "
                            "lo passi non ricevi l'albero ma solo i percorsi che "
                            "corrispondono, cercati a qualunque profondita' e "
                            "ordinati dal piu' recente. E' il modo giusto di "
                            "rispondere a 'dove sono i test' senza esplorare a mano."
                        ),
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Legge il contenuto testuale di un file del workspace. OBBLIGATORIO "
                "prima di modificare un file esistente: non indovinare mai il "
                "contenuto. Per file grandi passa start_line/end_line per leggere "
                "solo la porzione che ti serve invece dell'intero file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Percorso relativo, sintassi POSIX (es. 'src/api/main.py').",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "Prima riga da leggere, 1-based. Opzionale.",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Ultima riga da leggere, inclusa. Opzionale.",
                    },
                },
                "required": ["filepath"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Crea un file nuovo o ne sostituisce integralmente il contenuto. "
                "USALO quando l'utente chiede di creare, generare o riscrivere un "
                "file: scrivi il codice direttamente qui, NON incollarlo come testo "
                "in chat. Per una modifica puntuale a un file esistente preferisci "
                "edit_files, che consuma molti meno token. "
                "ATTENZIONE: se il file esiste gia' e non l'hai ancora letto in "
                "questa conversazione, la chiamata viene rifiutata -- prima "
                "read_files, per non cancellare lavoro che non hai visto."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Percorso relativo del file da creare o sovrascrivere.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Contenuto completo del file. Nessun segnaposto, nessun '...'.",
                    },
                },
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": (
                "Sostituisce un frammento esatto di testo dentro un file esistente. "
                "E' il tool DA PREFERIRE per correggere un bug, rinominare un "
                "simbolo o aggiungere una funzione a un file gia' scritto. "
                "old_string deve comparire una volta sola: se non e' unico, "
                "includi righe di contesto attorno -- oppure passa "
                "replace_all=true se le volevi cambiare tutte."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Percorso relativo del file."},
                    "old_string": {
                        "type": "string",
                        "description": "Testo esatto da sostituire, indentazione inclusa.",
                    },
                    "new_string": {
                        "type": "string",
                        "description": "Testo sostitutivo. Stringa vuota per cancellare.",
                    },
                    "replace_all": {
                        "type": "boolean",
                        "description": (
                            "true per cambiare TUTTE le occorrenze invece di "
                            "pretenderne una sola. E' il modo di fare una "
                            "rinomina in una chiamata invece che in otto."
                        ),
                    },
                },
                "required": ["filepath", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_files",
            "description": (
                "Modifica file esistenti: una o piu' sostituzioni in una "
                "chiamata, anche su file diversi, applicate tutte o nessuna. "
                "Ogni old_string va copiata esatta dal file, indentazione "
                "inclusa e senza i numeri di riga della lettura, e deve "
                "comparire una volta sola: se serve allargala con le righe "
                "attorno. Se una non si puo' fare (testo non trovato, ambiguo, "
                "sintassi rotta) il disco resta com'era e l'errore dice quale. "
                "Piu' voci sullo stesso file si applicano in ordine, e ognuna "
                "vede il risultato della precedente."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "edits": {
                        "type": "array",
                        "description": "Le sostituzioni, nell'ordine in cui applicarle. Al massimo 32.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "filepath": {"type": "string", "description": "Percorso relativo del file."},
                                "old_string": {
                                    "type": "string",
                                    "description": "Testo esatto da sostituire, indentazione inclusa.",
                                },
                                "new_string": {"type": "string", "description": "Testo sostitutivo."},
                                "replace_all": {
                                    "type": "boolean",
                                    "description": "true per sostituire tutte le occorrenze. Default false.",
                                },
                            },
                            "required": ["filepath", "old_string", "new_string"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["edits"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_files",
            "description": (
                "Legge il testo di uno o piu' file del workspace, fino a 8 per "
                "chiamata: chiedi insieme quelli che ti servono. OBBLIGATORIO "
                "prima di modificare un file esistente: non indovinare mai il "
                "contenuto. Ogni riga arriva col suo numero ('12 | testo'): il "
                "numero non fa parte del file, non copiarlo nelle modifiche. Il "
                "limite di lunghezza si divide fra i file: per un file lungo "
                "chiedi un intervallo di righe."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "files": {
                        "type": "array",
                        "description": "I file da leggere. Al massimo 8.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "filepath": {"type": "string", "description": "Percorso relativo."},
                                "start_line": {"type": "integer", "description": "Prima riga, 1-based."},
                                "end_line": {"type": "integer", "description": "Ultima riga, inclusa."},
                            },
                            "required": ["filepath"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["files"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": (
                "Cerca una espressione regolare in tutti i file del workspace "
                "(equivale a 'grep -rn'). USALO quando devi trovare dove e' "
                "definita o usata una funzione, una classe, una costante o una "
                "stringa, invece di leggere i file uno a uno. Se ti serve solo sapere "
                "in QUALI file sta, passa output_mode='files': stessa "
                "risposta, una frazione del contesto."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": (
                            "Regex o testo letterale da cercare. Maiuscole e "
                            "minuscole sono uguali, salvo case_sensitive."
                        ),
                    },
                    "glob": {
                        "type": "string",
                        "description": (
                            "Filtro sui file, es. '*.py' (sul nome, a ogni "
                            "profondita') o 'pkg/*.py' (con la / vale sul percorso "
                            "relativo a subfolder). Default '*'."
                        ),
                    },
                    "subfolder": {
                        "type": "string",
                        "description": "Sottocartella da cui partire. Default '.'.",
                    },
                    "output_mode": {
                        "type": "string",
                        "enum": ["files", "count", "content"],
                        "description": (
                            "Quanto ti torna indietro. 'files': solo i percorsi "
                            "che contengono qualcosa -- USALO quando la domanda e' "
                            "*dove* sta una cosa, costa una frazione degli altri. "
                            "'count': percorso e quante volte. 'content' (default): "
                            "le righe che corrispondono."
                        ),
                    },
                    "case_sensitive": {
                        "type": "boolean",
                        "description": (
                            "true per distinguere maiuscole e minuscole. Default false."
                        ),
                    },
                    "context_lines": {
                        "type": "integer",
                        "description": (
                            "Righe da mostrare sopra e sotto ogni corrispondenza, "
                            "0-4. Solo con output_mode='content'."
                        ),
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Esegue un comando di shell nella radice del workspace e ne "
                "restituisce stdout, stderr ed exit code. Il comando gira in un "
                "container Linux isolato in cui il workspace e' montato su /work: "
                "usa percorsi relativi, non percorsi Windows, e non tentare di "
                "uscire dalla cartella (fuori non c'e' nulla). USALO PER "
                "VERIFICARE il tuo lavoro dopo ogni modifica: 'python -m py_compile "
                "file.py', 'pytest -q', 'npm test', 'ruff check .', 'git status'. "
                "Un task di scrittura codice non e' completo finche' un comando di "
                "verifica non e' passato."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Comando completo da eseguire nella shell.",
                    },
                    "timeout_sec": {
                        "type": "integer",
                        "description": "Timeout in secondi. Opzionale, default dalle impostazioni.",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": PREVIEW_TOOL,
            "description": (
                "Mostra qualcosa nel pannello di anteprima dell'utente. "
                "action='file' con path per far vedere un documento del "
                "workspace (markdown, HTML, SVG, PDF, immagini, o codice come "
                "testo): utile quando quello che hai prodotto si capisce meglio "
                "guardandolo che leggendone il nome. Su una pagina HTML basta "
                "questo e basta una volta: l'harness serve tutta la sua "
                "cartella (quindi CSS, script e immagini si vedono) e, se il "
                "progetto dichiara un backend (Flask, FastAPI, Django, Vite, "
                "package.json), lo avvia da solo -- non serve un action='serve' "
                "dopo. "
                "action='serve' per avviare un'applicazione o uno script che "
                "resta in esecuzione (server web, dashboard, demo) e mostrarla "
                "dal vivo: USA QUESTO E NON run_command, perche' run_command ha "
                "un timeout e ucciderebbe il processo dopo pochi secondi. Il "
                "comando deve mettersi in ascolto su 0.0.0.0 -- dentro un "
                "container 127.0.0.1 non e' raggiungibile da fuori -- e sulla "
                "porta che passi in 'port'. "
"action='gui' con command per un programma che apre una FINESTRA "
                "(tkinter, pygame, Qt, matplotlib interattivo): l'harness gli "
                "mette attorno uno schermo e lo fa vedere nel pannello, dove "
                "l'utente ci puo' anche cliccare dentro. Scrivi il comando "
                "normale, senza occuparti di X o di DISPLAY. "
                "action='terminal' apre una shell dentro la sandbox nel "
                "pannello: serve all'UTENTE, per guardare o provare a mano; tu "
                "continua a usare run_command. "
                "action='logs' per rileggere l'output del processo, "
                "action='stop' per fermarlo."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["file", "serve", "gui", "terminal", "logs", "stop"],
                        "description": "Cosa fare.",
                    },
                    "path": {
                        "type": "string",
                        "description": (
                            "Solo per action='file': percorso del file relativo "
                            "alla radice del workspace."
                        ),
                    },
                    "command": {
                        "type": "string",
                        "description": (
                            "Per action='serve': comando che avvia "
                            "l'applicazione, gia' legato a 0.0.0.0 (es. "
                            "`python -m http.server 8200 --bind 0.0.0.0`, "
                            "`uvicorn app:app --host 0.0.0.0 --port 8200`). "
                            "Per action='gui': il programma con la finestra, "
                            "scritto come lo lanceresti da terminale (es. "
                            "`python gioco.py`)."
                        ),
                    },
                    "port": {
                        "type": "integer",
                        "description": (
                            "Solo per action='serve': la porta su cui "
                            "l'applicazione ascolta. Deve stare nell'intervallo "
                            "pubblicato dal container, indicato nel blocco "
                            "<environment>."
                        ),
                    },
                    "url_path": {
                        "type": "string",
                        "description": (
                            "Percorso da aprire nell'anteprima, se non e' la "
                            "radice (es. '/docs')."
                        ),
                    },
                    # Era gia' in ``_ALLOWED_ARGS`` e gia' letto da
                    # ``tool_preview``, ma non dichiarato qui: una manopola che
                    # esisteva e che il modello non poteva girare. Con un
                    # server lento a partire l'unica cosa che poteva fare era
                    # riprovare -- cioe' spendere un altro passo per aspettare
                    # gli stessi dodici secondi.
                    "wait_s": {
                        "type": "integer",
                        "description": (
                            "Secondi di attesa perche' la porta risponda "
                            "(default 12, massimo 60). Alzalo solo se sai che "
                            "quel server ci mette di piu' a partire."
                        ),
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": PLAN_TOOL,
            "description": (
                "Piano di lavoro visibile all'utente, che sopravvive fra i "
                "turni. CHIAMALO PER PRIMO, prima di qualunque altra cosa, "
                "quando la richiesta contiene piu' di una azione (elenchi "
                "numerati, 'step', piu' verbi all'imperativo): action='set' "
                "con 3-8 punti, uno per obiettivo verificabile, non uno per "
                "comando. Il primo punto si apre da solo, e ogni "
                "action='complete' (o 'skip') apre il successivo: non serve "
                "chiamare 'start' se non per saltare a un punto fuori "
                "sequenza. Chiudi il punto NELLO STESSO PASSO dell'ultima "
                "azione che lo conclude: e' una chiamata in piu' in quel "
                "passo, non un passo in piu'. Rivedere il piano a meta' "
                "lavoro e' normale: con action='set' passa SOLO cio' che resta "
                "da fare -- i punti gia' fatti o saltati restano nel piano coi "
                "loro numeri e non si possono ne' riscrivere ne' cancellare, "
                "quindi non serve rielencarli (se lo fai vengono ignorati). Il "
                "piano ti viene rimostrato ad ogni passo, quindi non devi "
                "ricordartelo ne' ripianificare: leggilo e fai la mossa "
                "successiva. Ogni punto comincia col suo TIPO, che decide "
                "quanto ragionerai su quel punto: 'esegui: ...' (modifica o "
                "comando gia' deciso), 'indaga: ...' (leggere e capire), "
                "'diagnosi: ...' (qualcosa e' rotto e non sai perche'), "
                "'progetta: ...' (scegliere un approccio). Nei punti di "
                "diagnosi usa action='ipotesi' per tenere il registro delle "
                "prove."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["set", "start", "complete", "skip", "add", "ipotesi", "show"],
                        "description": "Operazione da eseguire sul piano.",
                    },
                    "steps": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Solo per action='set': i punti ANCORA DA FARE, in "
                            "ordine. Ogni punto e' un obiettivo con un esito "
                            "verificabile (es. 'far passare i 4 test di "
                            "test_dag_executor.py'), non un comando, e comincia "
                            "col tipo: 'esegui: ', 'indaga: ', 'diagnosi: ' o "
                            "'progetta: '. Quelli gia' chiusi non vanno "
                            "rimessi: restano da soli."
                        ),
                    },
                    "step_id": {
                        "type": "string",
                        "description": (
                            "Numero del punto su cui agire, per start, "
                            "complete e skip. Puoi ometterlo: senza, vale il "
                            "punto attualmente in corso."
                        ),
                    },
                    "note": {
                        "type": "string",
                        "description": (
                            "Con action='ipotesi': una riga 'ipotesi -> prova -> "
                            "esito' (riscriverla con la stessa ipotesi ne "
                            "aggiorna l'esito). "
                            "Esito in una riga, per complete e skip "
                            "(es. '4 test verdi' oppure 'saltato: manca "
                            "pytest-asyncio nella sandbox')."
                        ),
                    },
                    "ignore_red": {
                        "type": "boolean",
                        "description": (
                            "Solo per action='complete': imposta a true se la "
                            "verifica rossa attuale non e' pertinente al codice "
                            "(es. vincolo o dipendenza di ambiente non disponibile)."
                        ),
                    },
                    "obiettivo": {
                        "type": "string",
                        "description": (
                            "Aprendo il piano: la richiesta con parole tue e i "
                            "vincoli nominati (tool, file, formato)."
                        ),
                    },
                    "fatto_quando": {
                        "type": "string",
                        "description": "Il controllo che dira' che e' finito.",
                    },
                    "ambiguita": {
                        "type": "string",
                        "description": "Cosa la richiesta non dice.",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_memory",
            "description": (
                "Gestisce la memoria a lungo termine, che sopravvive fra le "
                "sessioni. Chiamalo con action='add' NON APPENA scopri un fatto "
                "stabile: comando di test del progetto, framework adottato, "
                "preferenza di stile dell'utente, vincolo architetturale. "
                "action='remove' per informazioni diventate obsolete, "
                "action='list' per rileggerle."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["add", "remove", "list"],
                        "description": "Operazione da eseguire.",
                    },
                    "content": {
                        "type": "string",
                        "description": (
                            "Fatto da memorizzare, una frase sola e autoconsistente "
                            "(es. 'I test si lanciano con: uv run pytest -q'). "
                            "Per 'remove' passa il testo o l'id della memoria."
                        ),
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": DELEGA_TOOL,
            "description": (
                "Manda un esploratore a rispondere a una domanda sul "
                "workspace. Lui apre i file, cerca e ragiona; a te torna SOLO "
                "la sua risposta, e tutto quello che ha letto non entra mai "
                "nel tuo contesto. USALO quando per rispondere servirebbe "
                "aprire piu' file di quanti te ne servano davvero: 'dove e' "
                "definita X e chi la usa', 'questo progetto come lancia i "
                "test', 'esiste gia' qualcosa che fa Y'. Non usarlo per una "
                "cosa che sai gia' o che si risolve con una read_files sola: "
                "costa un giro di modello. L'esploratore non puo' scrivere ne' "
                "eseguire comandi, e non vede questa conversazione."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "compito": {
                        "type": "string",
                        "description": (
                            "La domanda, chiusa e autosufficiente. Lui non "
                            "sa niente di quello che vi siete detti: mettici "
                            "dentro tutto il contesto che serve, e di' anche "
                            "in che forma vuoi la risposta."
                        ),
                    },
                },
                "required": ["compito"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": WIKI_SEARCH_TOOL,
            "description": (
                "Interroga la wiki (LLM Wiki) di un altro progetto: l'agente "
                "manutentore cerca nelle sue pagine e ti torna solo la risposta "
                "con i link alle pagine usate. USALO quando la domanda riguarda "
                "il contenuto di quella wiki e non stai lavorando in quel "
                "progetto. Il cercatore non vede questa conversazione e non "
                "puo' scrivere: la manutenzione della wiki si fa aprendo il "
                "progetto."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "progetto": {
                        "type": "string",
                        "description": (
                            "Nome del progetto in cui cercare, cosi' come "
                            "compare nella sezione Progetti."
                        ),
                    },
                    "query": {
                        "type": "string",
                        "description": (
                            "La domanda sulla wiki, chiusa e autosufficiente: "
                            "il cercatore non sa niente di quello che vi siete "
                            "detti. Di' anche in che forma vuoi la risposta."
                        ),
                    },
                },
                "required": ["progetto", "query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": NOTES_TOOL,
            "description": (
                "Foglio di appunti del compito in corso, visibile all'utente. "
                "action='add' con una riga NON APPENA capisci qualcosa che non "
                "si ricava rileggendo un file: perche' un test falliva, quale "
                "strada hai gia' provato e scartato, un vincolo detto "
                "dall'utente, un numero misurato. Il piano dice a che punto "
                "sei, le note dicono cosa hai capito: non mescolarli. "
                "action='remove' per una nota diventata falsa -- una nota "
                "sbagliata e' peggio di nessuna nota. Quando il contesto si "
                "riempie la cronologia viene riassunta e i dettagli spariscono: "
                "queste note restano parola per parola, e sono l'unica cosa "
                "scritta da te che sopravvive."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["add", "remove", "clear", "show"],
                        "description": "Operazione da eseguire sul foglio.",
                    },
                    "text": {
                        "type": "string",
                        "description": (
                            "La nota, una frase sola e autoconsistente (es. "
                            "'i test vanno lanciati da /work o falliscono "
                            "sull'import di core'). Per 'remove' passa il "
                            "numero della nota."
                        ),
                    },
                    "ambito": {
                        "type": "string",
                        "enum": ["chat", "progetto"],
                        "description": (
                            "Dove scrivere. 'chat' (di serie) e' il foglio di "
                            "questa conversazione: muore con lei. 'progetto' e' "
                            "la memoria del progetto: vale in TUTTE le sue chat "
                            "e non muore mai. Usala per quello che varra' "
                            "ancora fra un mese; comincia il testo con "
                            "'decisione:', 'convenzione:', 'scartato:' o "
                            "'aperto:' per dirne il tipo. Fuori da un progetto "
                            "torna errore."
                        ),
                    },
                },
                "required": ["action"],
            },
        },
    },
]

_SCHEMA_DI_BASE.append(
    {
        "type": "function",
        "function": {
            "name": ASK_USER_TOOL,
            "description": (
                "Fa una domanda all'utente e ATTENDE la sua risposta prima di "
                "proseguire. Usalo quando una scelta cambia il risultato e non "
                "puoi dedurla dal workspace: quale libreria o framework "
                "adottare, se sovrascrivere un file esistente, quale fra piu' "
                "interpretazioni della richiesta e' quella giusta, se procedere "
                "con un'operazione irreversibile. Proponi 2-4 opzioni concrete "
                "e metti per prima quella che consigli. NON usarlo per chiedere "
                "permesso di leggere file o eseguire verifiche (quelle falle e "
                "basta), ne' per informazioni che un tool ti puo' dare."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "La domanda, chiara e autoconsistente, una frase sola.",
                    },
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Da 2 a 4 risposte possibili, brevi e mutuamente "
                            "esclusive. La prima sia quella che consigli. "
                            "Omettilo per lasciare la risposta libera."
                        ),
                    },
                    "allow_multiple": {
                        "type": "boolean",
                        "description": "true se l'utente puo' scegliere piu' opzioni insieme.",
                    },
                },
                "required": ["question"],
            },
        },
    }
)
# Letture e modifiche si chiedono in gruppo: ``read_files`` ed ``edit_files``
# fanno tutto quello che fanno i singolari, anche per un file solo, e due tool
# con lo stesso mestiere sono una scelta in piu' a ogni passo. Il modello vede
# solo i plurali; i singolari restano eseguibili, perche' una conversazione
# salvata li mostra nella cronologia e chi li legge li richiama.
SINGOLARI = frozenset({"read_file", "edit_file"})
SINGOLARI_TOOLS: list[dict[str, Any]] = [
    t for t in _SCHEMA_DI_BASE if t["function"]["name"] in SINGOLARI
]
TOOLS_SCHEMA: list[dict[str, Any]] = [
    t for t in _SCHEMA_DI_BASE if t["function"]["name"] not in SINGOLARI
]

# La ricerca online NON sta in TOOLS_SCHEMA: finche' l'utente non accende la
# modalita' dalla goccia nel composer, il modello non deve nemmeno sapere che
# esiste. Il server aggiunge questo blocco agli schemi solo per i turni in cui
# il flag e' attivo (vedi AppState.tools_schema in server/main.py).
WEB_SEARCH_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": WEB_SEARCH_TOOL,
            "description": (
                "Fa una ricerca sul web e restituisce i primi risultati "
                "(titolo, URL, snippet). Usalo quando la risposta dipende da "
                "fatti attuali o esterni al workspace: versioni recenti di una "
                "libreria, notizie, documentazione non presente nel progetto, "
                "prezzi o date. Non serve per cose che sai gia' o che sono nel "
                "workspace: in quel caso e' solo tempo perso."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "Testo da cercare. Query brevi e specifiche "
                            "funzionano meglio di domande intere."
                        ),
                    },
                    "max_results": {
                        "type": "integer",
                        "description": (
                            "Quanti risultati tornano, 1-10. Default 5: "
                            "aumentalo solo se i primi non bastano."
                        ),
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": WEB_FETCH_TOOL,
            "description": (
                "Legge una pagina web pubblica e ne torna il testo pulito "
                "(titoli, elenchi, tabelle, codice). Usalo dopo web_search, "
                "sull'URL piu' promettente: i frammenti dei risultati spesso "
                "non bastano per rispondere. Se la pagina e' lunga il testo "
                "intero, con i link, sta nel file indicato in 'deposito'. Non "
                "legge PDF ne' pagine che richiedono l'accesso."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "Indirizzo completo, es. 'https://docs.python.org/3/'.",
                    },
                },
                "required": ["url"],
            },
        },
    },
]

# Sculta, come la ricerca online, non sta in TOOLS_SCHEMA: il server aggiunge
# questo blocco solo quando trova la CLI (``core/sculta.comando``). Senza, il
# modello non sa che esiste.
SCULTA_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": SCULTA_TOOL,
            "description": (
                "Modellazione 3D con Sculta: valuta uno script Sculta-Pipe "
                "(es. `flange = box(4, 2, 0.4) | cut(cyl(0.5, 1))`), controlla "
                "che la mesh sia a tenuta stagna e la esporta. Usalo per pezzi "
                "meccanici, ingranaggi, contenitori, staffe, filettature, "
                "file .glb/.stl/.step/.3mf/.obj, render .png e tavole .svg "
                "quotate. Metti lo script in un file .sculta del workspace "
                "(write_file, poi correzioni con edit_files) e passalo in "
                "'file'. Se non conosci la sintassi chiama prima "
                "action='spec': non indovinarla. L'output riporta per ogni "
                "parte WT (deve essere ok), NM (deve essere 0), volume e "
                "bounding box: verifica le misure da li'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["eval", "spec"],
                        "description": (
                            "'eval' (default) valuta ed esporta; 'spec' torna "
                            "il riferimento del linguaggio (~500 token)."
                        ),
                    },
                    "file": {
                        "type": "string",
                        "description": "Percorso dello script .sculta nel workspace.",
                    },
                    "script": {
                        "type": "string",
                        "description": (
                            "In alternativa a 'file': codice Sculta-Pipe per "
                            "una prova veloce."
                        ),
                    },
                    "out": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "File da produrre, nel workspace: al massimo una "
                            "mesh (.glb .stl .step .3mf .obj), un .png "
                            "(render) e un .svg (tavola quotata)."
                        ),
                    },
                    "scene": {
                        "type": "boolean",
                        "description": (
                            "true (default): esporta tutte le parti con nome. "
                            "false: solo l'ultima modificata."
                        ),
                    },
                    "view": {
                        "type": "string",
                        "enum": list(sculta_mod.VISTE),
                        "description": "Inquadratura del .png. Default quad (4 viste).",
                    },
                    "unit": {
                        "type": "string",
                        "enum": list(sculta_mod.UNITA),
                        "description": (
                            "Unita' del modello, se lo script non la dichiara "
                            "con units(\"mm\"). Default metri."
                        ),
                    },
                    "topic": {
                        "type": "string",
                        "enum": list(sculta_mod.ARGOMENTI_SPEC),
                        "description": "Con action='spec': un argomento avanzato.",
                    },
                },
                "required": [],
            },
        },
    }
]

# Strumenti piu' ricchi (15/12/2026): processi in background con un nome e
# indice dei simboli. Fuori da ``TOOLS_SCHEMA``, li aggiunge il server: costano
# contesto fisso, e un modello piccolo con due tool in piu' sbaglia di piu'.
RICCHI_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "processo",
            "description": (
                "Processi che non finiscono (server, worker, watcher) lasciati "
                "in background con un nome, fino a 4. action='start' con name e "
                "command: avvia, aspetta attesa_sec (2 di serie) e torna le "
                "prime righe del log. 'logs': le ultime righe. 'stop': ferma il "
                "processo e i suoi figli. 'list': quelli avviati. Per un comando "
                "che finisce usa run_command; per mostrare un'app all'utente, preview."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["start", "logs", "stop", "list"]},
                    "name": {"type": "string", "description": "Nome breve, es. 'api' o 'worker'."},
                    "command": {"type": "string", "description": "Solo con start."},
                    "lines": {"type": "integer", "description": "Righe di log da tornare (40)."},
                    "attesa_sec": {"type": "integer", "description": "Solo con start: secondi da aspettare (2)."},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simboli",
            "description": (
                "Indice dei simboli di .py/.js/.ts. action='definizione' con "
                "nome ('avvia' o 'Coda.avvia'): file e riga dove e' definito. "
                "'usi': le righe che lo nominano, definizioni escluse. 'elenco' "
                "con percorso di un file: classi, funzioni, metodi e variabili "
                "di modulo con la riga. percorso restringe la ricerca a una cartella."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["definizione", "usi", "elenco"]},
                    "nome": {"type": "string", "description": "Il simbolo, es. 'Coda.avvia'."},
                    "percorso": {"type": "string", "description": "File o cartella relativi."},
                },
                "required": ["action"],
            },
        },
    },
]

# Il lavoratore (``core/lavoratore.py``): solo nel profilo capace.
LAVORATORE_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "lavoratore",
            "description": (
                "Affida un pezzo chiuso del lavoro a un aiutante che scrive codice "
                "con un contesto suo (fino a 15 passi) e ti torna solo il referto: "
                "file cambiati, verifica eseguita, esito. Puo' scrivere solo i "
                "file in 'file' (percorsi o glob). Non vede la conversazione: il "
                "compito deve bastare da solo. Utile per lavori larghi e "
                "separabili (i test di un modulo, un adattamento su piu' file); "
                "non per una modifica da due righe. Gira uno alla volta."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "compito": {"type": "string", "description": "Cosa fare, dove, con quali vincoli."},
                    "file": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Il perimetro: percorsi o glob che puo' scrivere.",
                    },
                    "fatto_quando": {"type": "string", "description": "Il criterio di fine, verificabile."},
                },
                "required": ["compito", "file"],
            },
        },
    },
]

# Il tool ``script`` (``core/strumenti/script.py``): fuori da ``TOOLS_SCHEMA``
# perche' lo aggiunge il server; i sotto-turni e i banchi scelgono da se'.
SCRIPT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": SCRIPT_TOOL,
            "description": (
                "Esegue un programma Python nel workspace (stessa sandbox di "
                "run_command) in cui i tool sono funzioni gia' importate: "
                "read(path, start=None, end=None) -> str; write(path, content); "
                "edit(path, old, new, count=1) -> int; search(regex, glob='*', "
                "path='.') -> [(file, riga, testo)]; ls(path='.', pattern='*') -> "
                "[file]; run(cmd, timeout=120) -> Esito(rc, out, err). Nel "
                "contesto torna SOLO quello che stampi con print: usalo per il "
                "lavoro su molti file o con molti passi meccanici (cerca e "
                "sostituisci in tutto il progetto, leggi venti file e riassumili, "
                "prova piu' varianti), e stampa un riassunto, non i dati grezzi. "
                "Regole come i tool: percorsi relativi al workspace, write su un "
                "file esistente solo dopo averlo letto (qui o prima), edit vuole "
                "old presente esattamente count volte (count=None: tutte). Un "
                "errore solleva un'eccezione: il traceback arriva in stderr. Le "
                "verifiche finali (test, lint) falle con run_command: sono "
                "quelle che contano."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Il programma Python. Le funzioni sopra sono gia' disponibili.",
                    },
                    "timeout_sec": {
                        "type": "integer",
                        "description": "Timeout in secondi. Opzionale, default dalle impostazioni.",
                    },
                },
                "required": ["code"],
            },
        },
    }
]

# Tutti i tool che l'harness sa eseguire, schema condizionale compreso.
#
# Non e' la stessa cosa dello schema mandato al modello: quello e' il permesso
# di *questo* turno, questo e' il vocabolario dell'harness. La distinzione non
# e' accademica -- ``_as_tool_call`` scarta ogni chiamata il cui nome non stia
# qui, ed e' la strada che percorrono i modelli che non emettono tool call
# native e le scrivono come testo (qwen2.5-coder:7b fra questi). Costruendo
# l'insieme dal solo ``TOOLS_SCHEMA``, ``web_search`` restava fuori: con la
# goccia accesa il modello lo chiamava, il parser lo buttava via senza dire
# niente, e la ricerca online semplicemente non succedeva.
#
# Il perimetro vero -- spento vuol dire inutilizzabile -- lo tiene
# ``ToolContext.web_search_enabled`` dentro ``tool_web_search``, che e' il
# posto dove un permesso si controlla.
# Le immagini, solo per un modello che le vede: il server passa gli schemi da
# qui (``AppState.tools_schema``). Per gli altri il testo resta quello di prima.
_FRASI_IMMAGINI = {
    "read_file": " Apre anche le immagini (PNG, JPEG, GIF, WebP): le vedi davvero.",
    "read_files": " Apre anche le immagini (PNG, JPEG, GIF, WebP): le vedi davvero.",
    PREVIEW_TOOL: (
        " action='schermata' ti fa VEDERE la pagina o l'app com'e' sullo schermo "
        "dell'utente: senza altro fotografa quello che c'e' nel pannello, con "
        "path una pagina .html o .svg, con port e url_path un'app avviata. "
        "Usala dopo aver cambiato qualcosa che si vede, prima di dire che e' a posto."
    ),
}
_PARAMETRI_SCHERMATA = {
    "width": {
        "type": "integer",
        "description": "Solo per action='schermata': larghezza in pixel (1280; 390 per un telefono).",
    },
    "height": {
        "type": "integer",
        "description": "Solo per action='schermata': altezza in pixel (800).",
    },
}


def con_immagini(schema: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gli stessi tool per un modello che vede. Non modifica quelli ricevuti."""
    out: list[dict[str, Any]] = []
    for tool in schema:
        fn = tool["function"]
        frase = _FRASI_IMMAGINI.get(fn["name"])
        if not frase:
            out.append(tool)
            continue
        fn = {**fn, "description": fn["description"] + frase}
        if fn["name"] == PREVIEW_TOOL:
            proprieta = dict(fn["parameters"]["properties"])
            azione = proprieta["action"]
            proprieta["action"] = {**azione, "enum": [*azione["enum"], "schermata"]}
            fn["parameters"] = {
                **fn["parameters"], "properties": {**proprieta, **_PARAMETRI_SCHERMATA},
            }
        out.append({**tool, "function": fn})
    return out


_TOOL_PARAMETER_SCHEMAS = {
    tool["function"]["name"]: tool["function"]["parameters"]
    for tool in (*con_immagini(TOOLS_SCHEMA), *SINGOLARI_TOOLS, *WEB_SEARCH_TOOLS, *SCULTA_TOOLS, *SCRIPT_TOOLS, *RICCHI_TOOLS, *LAVORATORE_TOOLS)
}
for _parameters in (
    *_TOOL_PARAMETER_SCHEMAS.values(), *(t["function"]["parameters"] for t in TOOLS_SCHEMA),
):
    _parameters["additionalProperties"] = False
for _tool_name, _field_name, _minimum, _maximum in (
    ("list_files", "depth", 1, 4),
    ("read_file", "start_line", 1, 2**31 - 1),
    ("read_file", "end_line", 1, 2**31 - 1),
    ("search_files", "context_lines", 0, 4),
    ("run_command", "timeout_sec", 1, 3600),
    (SCRIPT_TOOL, "timeout_sec", 1, 3600),
    ("processo", "lines", 1, 400),
    ("processo", "attesa_sec", 0, 30),
    (PREVIEW_TOOL, "port", 1, 65535),
    (PREVIEW_TOOL, "wait_s", 1, 60),
    (PREVIEW_TOOL, "width", 320, 1920),
    (PREVIEW_TOOL, "height", 240, 4000),
    (WEB_SEARCH_TOOL, "max_results", 1, 10),
):
    _TOOL_PARAMETER_SCHEMAS[_tool_name]["properties"][_field_name].update(
        {"minimum": _minimum, "maximum": _maximum}
    )
for _parameters in _TOOL_PARAMETER_SCHEMAS.values():
    for _field_name, _property in _parameters["properties"].items():
        if _property.get("type") == "string":
            _property["maxLength"] = 2 * 1024 * 1024 if _field_name in {
                "content", "old_string", "new_string", "code"
            } else 32768
            if _field_name in _parameters["required"] and _field_name not in {
                "content", "new_string", "code"
            }:
                _property["minLength"] = 1
        elif _property.get("type") == "array":
            _property["maxItems"] = 128
_TOOL_PARAMETER_SCHEMAS[SCULTA_TOOL]["properties"]["out"]["maxItems"] = 3
_TOOL_PARAMETER_SCHEMAS["edit_files"]["properties"]["edits"]["maxItems"] = 32
_TOOL_PARAMETER_SCHEMAS["edit_files"]["properties"]["edits"]["minItems"] = 1
_TOOL_PARAMETER_SCHEMAS["read_files"]["properties"]["files"]["maxItems"] = 8
_TOOL_PARAMETER_SCHEMAS["read_files"]["properties"]["files"]["minItems"] = 1
for _riga in ("start_line", "end_line"):
    _TOOL_PARAMETER_SCHEMAS["read_files"]["properties"]["files"]["items"]["properties"][
        _riga].update({"minimum": 1, "maximum": 2**31 - 1})
_TOOL_PARAMETER_SCHEMAS["lavoratore"]["properties"]["file"]["maxItems"] = 20
_TOOL_PARAMETER_SCHEMAS["lavoratore"]["properties"]["file"]["minItems"] = 1

TOOL_NAMES = frozenset(
    t["function"]["name"]
    for t in (*TOOLS_SCHEMA, *SINGOLARI_TOOLS, *WEB_SEARCH_TOOLS, *SCULTA_TOOLS, *SCRIPT_TOOLS,
              *RICCHI_TOOLS, *LAVORATORE_TOOLS)
)


# ---------------------------------------------------------------------------
# Schemi snelli per i modelli che non hanno bisogno di essere imboccati
# ---------------------------------------------------------------------------
#
# Gli schemi completi sono il blocco fisso piu' grande della richiesta -- piu'
# del system prompt, in entrambi i percorsi -- e si pagano **ad ogni singolo
# passo agentico**. Quanto costino lo dice ``prompts.costi_del_prefisso()`` e
# non un numero scritto qui: la versione precedente di questo commento diceva
# "~1.790 token" per uno schema che ne occupa 4.318, e "612" per un prompt che
# ne occupa 3.001. Buona parte di quel peso sono istruzioni pedagogiche
# ("USALO PER VERIFICARE il tuo lavoro dopo ogni modifica: 'pytest -q', ...")
# che servono a un modello che non collega la richiesta al tool giusto.
#
# I nomi e i tipi dei parametri **non si toccano mai**: quelli sono il
# contratto, e accorciarli produrrebbe chiamate malformate. Si accorciano solo
# le descrizioni in prosa.
LEAN_TOOL_DESCRIPTIONS: dict[str, str] = {
    DELEGA_TOOL: "Manda un esploratore a rispondere a una domanda sul workspace.",
    SCULTA_TOOL: (
        "Modellazione 3D: valuta uno script Sculta-Pipe (meglio da un file "
        ".sculta in 'file'), verifica che la mesh sia a tenuta e la esporta "
        "in 'out' (.glb/.stl/.step/.3mf/.obj, .png, .svg). action='spec' per "
        "la sintassi, prima di indovinarla."
    ),
    WEB_SEARCH_TOOL: (
        "Cerca sul web e torna titolo, URL e snippet dei primi risultati. "
        "Per fatti attuali o esterni al workspace."
    ),
    WEB_FETCH_TOOL: (
        "Legge una pagina web pubblica e ne torna il testo. Per andare oltre i "
        "frammenti di web_search; il testo intero, con i link, e' in 'deposito'."
    ),
    WIKI_SEARCH_TOOL: (
        "Interroga la wiki di un altro progetto: torna solo la risposta "
        "dell'agente cercatore, coi link alle pagine usate."
    ),
    # Le firme restano: sono il contratto, come i nomi dei parametri.
    SCRIPT_TOOL: (
        "Programma Python nella sandbox con i tool come funzioni: read(path, "
        "start=None, end=None); write(path, content); edit(path, old, new, "
        "count=1); search(regex, glob='*', path='.') -> [(file, riga, testo)]; "
        "ls(path='.', pattern='*'); run(cmd, timeout=120) -> Esito(rc, out, "
        "err). Torna solo cio' che stampi. Per il lavoro su molti file; le "
        "verifiche finali con run_command."
    ),
    "list_files": "Elenca file e cartelle di una sottocartella del workspace.",
    "edit_files": (
        "Una o piu' sostituzioni esatte, anche su piu' file, tutte o nessuna. "
        "Ogni old_string deve comparire una volta sola nel suo file; le voci "
        "sullo stesso file si applicano in ordine."
    ),
    "processo": (
        "Processi in background con un nome (max 4): start con command, logs, "
        "stop, list. Per server e worker, non per comandi che finiscono."
    ),
    "lavoratore": (
        "Un aiutante che scrive codice nei soli file indicati e torna il "
        "referto. Per pezzi larghi e separabili; uno alla volta."
    ),
    "simboli": (
        "Dove e' definito un simbolo (definizione), chi lo usa (usi), cosa "
        "definisce un file (elenco). Python, JS, TS."
    ),
    "read_files": (
        "Legge uno o piu' file (fino a 8) o porzioni, con i numeri di riga "
        "('12 | testo', non fanno parte del file). Obbligatorio prima di "
        "modificare un file esistente. Il limite di lunghezza si divide fra i file."
    ),
    "read_file": (
        "Legge un file del workspace. Obbligatorio prima di modificarne uno "
        "esistente. start_line/end_line per leggerne solo una porzione."
    ),
    "search_files": "Cerca un'espressione regolare nei file del workspace.",
    "write_file": (
        "Crea un file o lo riscrive per intero. Per un file esistente serve "
        "averlo prima letto con read_files."
    ),
    "edit_file": (
        "Sostituisce una porzione esatta di un file. old_string deve comparire "
        "una volta sola."
    ),
    "run_command": (
        "Esegue un comando di shell nel container del workspace, montato su "
        "/work, e ne restituisce stdout, stderr ed exit code."
    ),
    "manage_memory": "Salva, elenca o rimuove un fatto stabile sul progetto.",
    NOTES_TOOL: (
        "Foglio di appunti del compito in corso. Scrivici quello che scopri "
        "mentre lavori e che non si ricava rileggendo un file: perche' un test "
        "falliva, quale strada hai gia' provato e scartato, un vincolo detto "
        "dall'utente. Il piano dice a che punto sei, le note dicono cosa hai "
        "capito. Quando il contesto si riempie, la cronologia viene riassunta "
        "e i dettagli spariscono: le note restano, e sono l'unica cosa scritta "
        "da te che sopravvive parola per parola."
    ),
    PREVIEW_TOOL: (
        "Mostra qualcosa all'utente. action='file' con path per un documento "
        "del workspace: se e' una pagina HTML l'harness ne serve tutta la "
        "cartella e avvia da solo il backend del progetto, se ne riconosce "
        "uno. action='serve' con command e port per un'applicazione "
        "che resta in esecuzione -- non usare run_command per quelle, il "
        "timeout le uccide, e lega il processo a 0.0.0.0 o dal browser non si "
        "raggiunge. action='gui' con command per un programma con una finestra "
        "(tkinter, pygame, Qt): allo schermo ci pensa l'harness. "
        "action='terminal' apre una shell nel pannello, per l'utente. "
        "'logs' e 'stop' per il resto."
    ),
    # Come per ask_user_question, questa descrizione resta lunga anche nella
    # variante snella. E' il tool che decide se il turno sara' ordinato o un
    # unico ragionamento da ottomila token: accorciarlo qui significherebbe
    # toglierlo di fatto proprio ai modelli capaci, che sono quelli che
    # ricevono lo schema lean.
    PLAN_TOOL: (
        "Piano di lavoro visibile all'utente, che sopravvive fra i turni. "
        "CHIAMALO PER PRIMO quando la richiesta contiene piu' di una azione: "
        "action='set' con 3-8 punti verificabili. Il primo si apre da solo e "
        "ogni 'complete' (o 'skip') apre il successivo: 'start' serve solo per "
        "saltare fuori sequenza. Chiudi il punto nello stesso passo "
        "dell'ultima azione che lo conclude, non in un passo a parte. "
        "Il piano ti viene rimostrato ad ogni passo: leggilo e fai la mossa "
        "successiva, non ripianificare. Ogni punto comincia col tipo: "
        "'esegui: ', 'indaga: ', 'diagnosi: ' o 'progetta: '; nei punti di "
        "diagnosi tieni il registro con action='ipotesi'."
    ),
    # Questa descrizione resta lunga di proposito, contro la regola delle
    # altre. E' il tool che il modello non chiama mai da solo: accorciarla
    # significa toglierlo di fatto dal suo repertorio, ed e' esattamente
    # quello che si e' osservato quando era ridotta a una riga.
    ASK_USER_TOOL: (
        "Ferma il turno e chiede all'utente di scegliere, con 2-4 opzioni "
        "concrete e per prima quella che consigli. CHIAMALO ogni volta che "
        "stai per decidere tu qualcosa che l'utente non ha specificato e che "
        "non si deduce dal workspace: quale definizione dare a un requisito "
        "vago ('anomalo', 'valido', 'recente'), quale formato o libreria "
        "usare, quale interpretazione dare a una richiesta ambigua, o prima "
        "di sovrascrivere e cancellare. Se ti stai dicendo 'devo scegliere "
        "fra A e B', quella scelta non e' tua: chiedila. Non usarlo per "
        "leggere file o lanciare verifiche, quelle falle e basta."
    ),
}


def lean_tools_schema(schema: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Gli stessi tool, con le descrizioni ridotte all'essenziale."""
    out: list[dict[str, Any]] = []
    for tool in schema or TOOLS_SCHEMA:
        name = tool["function"]["name"]
        short = LEAN_TOOL_DESCRIPTIONS.get(name)
        if not short:
            out.append(tool)
            continue
        fn = dict(tool["function"])
        fn["description"] = short
        out.append({**tool, "function": fn})
    return out


TOOLS_SCHEMA_LEAN = lean_tools_schema()
# La versione snella del blocco condizionale: se il turno gira con gli schemi
# ridotti, anche il tool appeso deve esserlo, senno' web_search sarebbe l'unica
# voce con la descrizione lunga -- e la piu' verbosa dell'elenco.
WEB_SEARCH_TOOLS_LEAN = lean_tools_schema(WEB_SEARCH_TOOLS)
SCULTA_TOOLS_LEAN = lean_tools_schema(SCULTA_TOOLS)
SCRIPT_TOOLS_LEAN = lean_tools_schema(SCRIPT_TOOLS)
RICCHI_TOOLS_LEAN = lean_tools_schema(RICCHI_TOOLS)
LAVORATORE_TOOLS_LEAN = lean_tools_schema(LAVORATORE_TOOLS)
