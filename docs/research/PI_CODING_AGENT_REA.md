# Pi Coding Agent e Agentic Harness

**Prima proposta — consentire una correzione durante il lavoro.** Immagina di aver chiesto di aggiornare entrambi i client e di accorgerti, mentre l'agente legge i file, che il mobile deve restare invariato. Oggi devi fermare il turno oppure aspettare. Una correzione in coda permetterebbe di cambiare la prossima richiesta al modello senza perdere le letture già fatte. Le azioni già avviate possono ancora concludersi.

| Priorità | Esperimento | Criterio per decidere |
|---|---|---|
| 1 | Correzione al prossimo passo, poi richiesta a fine turno | La correzione arriva una volta sola e nessuna chiamata rimane senza esito |
| 2 | Nuova chat da un turno precedente | Si possono confrontare due strategie preservando la chat originale e rendendo evidente lo stato dei file |
| 3 | Letture concorrenti dentro `read_files` | Riduzione misurabile dell'attesa a parità di contenuti, ordine e stato finale |

Le priorità sono una valutazione progettuale. Non sono disponibili misure di frequenza d'uso o di accelerazione.

## 1. Correzioni e richieste successive

Pi espone [steer e followUp](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/coding-agent/src/core/agent-session.ts#L2483-L2535). Nel [ciclo](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/agent/src/agent-loop.ts#L275-L321), dopo gli esiti e salvo chiusura esplicita, il primo canale può guidare il passo successivo. Il secondo viene controllato quando il ciclo interno si esaurisce. Il [test di Pi](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/agent/test/agent-loop.test.ts#L847-L918) richiede che entrambe le chiamate si concludano prima della correzione.

Nell'harness [il compositore si disabilita](../../web/app.js#L922) e [il server respinge un secondo invio](../../server/main.py#L1472-L1483). Conservare il 409 di `/api/chat` protegge dai doppi invii. La [prova concorrente](../../tests/test_audit_server.py#L203) si aspetta esattamente un 200 e un 409.

### Prima modifica proposta

1. Nel client web mantenere **Stop** sempre disponibile e aggiungere **Correggi al prossimo passo** per solo testo. Mostrare «Le azioni già richieste possono terminare». Per impedire altre operazioni l'utente deve poter premere Stop.
2. Aggiungere un ingresso dedicato con identificativi di sessione, turno e messaggio. Associare la coda al [TurnRunner](../../server/runner.py#L133), separata dalle code degli abbonati SSE. Rendere atomici accettazione e controllo di chiusura. Riconoscere gli invii duplicati anche dopo la consegna. Rifiutare i turni scaduti e indirizzare le risposte alle domande al percorso già esistente.
3. Solo il ciclo agente scrive in cronologia. Inserire il testo come messaggio utente visibile prima della successiva [preparazione del contesto](../../core/agent.py#L1257), dopo tutti gli esiti e le [note di fine passo](../../core/agent.py#L2510). Verificare che il nuovo vincolo sopravviva alla compattazione e sia presente nella richiesta effettiva. Distinguere in UI «in attesa» da «inviata al modello».
4. Se intervengono stop, domanda, limite di passi o risposta finale senza altro passo, restituire il testo come bozza. Per la prima versione tenere la bozza sul client fino alla conferma, legata alla chat e al turno. Alla riconnessione recuperare lo stato per ID, senza reinvio automatico. Una coda solo in memoria non garantisce il recupero dopo il riavvio del server.
5. In una seconda fase aggiungere **Chiedi dopo**. Avviare un nuovo turno con i controlli ordinari soltanto dopo chiusura regolare e salvataggio del precedente. Questo adattamento permette di mantenere separati budget, telemetria e cronologia dei due incarichi.

**Prova determinante.** Con il backend simulato ritardare la prima di due letture, inviare due volte lo stesso ID e ispezionare la richiesta successiva. L'ordine atteso è chiamate A e B → esito A → esito B → eventuali note → una sola correzione. Ripetere con stop, domanda, ultimo passo e due chat aperte. Nessun testo deve passare all'altra chat o al turno seguente senza una scelta esplicita.

## 2. Provare una strada alternativa

Pi distingue [spostamento nel ramo e creazione di una sessione separata](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/coding-agent/src/core/session-manager.ts#L1629-L1717). Qui la [cronologia JSONL](../../core/session.py#L323) è lineare e [Git ombra](../../server/main.py#L1422-L1450) ripristina i file registrando una nota nella conversazione.

Proporrei **Nuova chat da qui** soltanto sui turni conclusi e ancora disponibili per intero. Copiare il prefisso in una nuova sessione indicando origine e punto di taglio. Escludere domande aperte e gruppi di strumenti incompleti. Ricostruire il piano dal prefisso o lasciarlo vuoto. Evitare di ereditare il piano finale della chat madre, i processi e gli abbonamenti. Rendere esplicito che i file sono quelli attuali e che entrambe le chat condividono la cartella. Nessun ripristino automatico.

**Prova.** Dopo i turni A, B e C creare una chat da B, scrivere D e riaprire entrambe. Attesi A-B-C e A-B-D, file invariati alla creazione, nessun riferimento a C nel contesto della figlia. Se B è confluito in un riassunto che include C, disabilitare quel punto di taglio.

## 3. Misurare prima di parallelizzare

Pi [serializza l'intero gruppo se anche un solo strumento lo richiede](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/agent/src/agent-loop.ts#L518-L533). Nel [percorso parallelo](https://github.com/earendil-works/pi/blob/5262a58d0eaabda452c14f86e2036bab48a68e90/packages/agent/src/agent-loop.ts#L592-L655) gli eventi di fine possono arrivare in ordine diverso dai risultati raccolti con Promise.all.

L'harness [sposta le domande in fondo e procede in ordine](../../core/agent.py#L2191-L2222). Ha già [read_files](../../core/tools.py#L1638), che ammortizza il costo di più letture in una sola chiamata. La funzione sostituisce temporaneamente `ctx.budgets`. Anche [read_file](../../core/tools.py#L1174-L1212) aggiorna cache, percorsi toccati e file noti, usati per autorizzare scritture successive. Eseguire direttamente queste funzioni in più thread introdurrebbe dipendenze dall'ordine di completamento.

Prima misurare il tempo di lettura sul tempo totale del turno. Se significativo, sperimentare due esecutori per il solo I/O su percorsi distinti, mantenendo controlli del workspace e lock esistenti. Applicare cache, quote e aggiornamenti nel thread del ciclo in ordine di richiesta. Conservare il percorso seriale per duplicati e gruppi misti. Confrontare mediana e p95 con cache fredda e calda su file piccoli e grandi. Verificare anche errori, stop e identità dei file noti. Scartare l'esperimento se il guadagno sparisce sul turno completo.

## 4. Priorità alta — confrontare patch con prove controllate

Questa estensione nasce dal lavoro sull'harness. Il modello sceglie fino a tre
modifiche e una prova riproducibile, poi il [tool](../../core/strumenti/esperimento.py)
esplora le combinazioni senza altre inferenze. Una seconda esecuzione del
controllo e della soluzione candidata serve a intercettare esiti instabili.
Il modello valuta il risultato prima di scrivere. Restano distinti il successo
su una copia e il superamento delle verifiche reali.

In una prova Docker con due test e tre sostituzioni, una singola chiamata ha
prodotto nove esecuzioni pytest. Il caso è riprodotto nei
[test del confronto](../../tests/test_prova_patch.py).

| Modifiche | Test inizialmente fallito | Test di compatibilità |
|---|---|---|
| Originale, 1 oppure 2 | Fallisce | Passa |
| 3, 1+3 oppure 2+3 | Passa | Fallisce |
| 1+2 | Passa | Passa |

La ripetizione ha confermato il fallimento iniziale e il successo di 1+2.
Il workspace è rimasto invariato. Si tratta di un caso sintetico. Per misurare
il vantaggio su progetti reali occorre confrontare chiamate al modello, tempo
totale e regressioni sulla suite completa a parità di compito.

## Metodo e verifiche

Confronto fra harness 2.41.0 (`3a8ebea`) e [Pi 1.10.0](https://github.com/earendil-works/pi/tree/5262a58d0eaabda452c14f86e2036bab48a68e90). [REA](https://github.com/morluto/rea) 7.2.0 ha analizzato staticamente tre sorgenti TypeScript su 830 file rilevanti nell'inventario parziale. 32.144 nodi sintattici visitati, zero errori di parsing. I 325 riscontri sono osservazioni statiche. I collegamenti attraverso gli altri 827 file restano fuori ambito. L'[estratto REA](pi_rea.json) conserva statistiche, identificativi dei nodi selezionati con posizione e digest del rapporto originale. Ho verificato i percorsi leggendo sorgenti e test. Pi non è stato eseguito.

Per ripetere in una cartella temporanea con Git, Node e npm, usando un percorso di output nuovo e il comando seguente su una sola riga per ciascun passaggio

```powershell
git clone --sparse https://github.com/earendil-works/pi.git pi
git -C pi checkout 5262a58d0eaabda452c14f86e2036bab48a68e90
git -C pi sparse-checkout set packages/agent packages/coding-agent
npm.cmd install --ignore-scripts --no-audit --no-fund rea-agents@7.2.0
./node_modules/.bin/rea.cmd analyze-javascript-application ./pi/packages --source-path agent/src/agent-loop.ts --source-path coding-agent/src/core/agent-session.ts --source-path coding-agent/src/core/session-manager.ts --detail summary --evidence_output pi.json
```

Verifiche sulla versione attuale dell'harness, dalla radice del progetto

```powershell
uv run --no-sync --with pytest python -m pytest -q tests/test_agent_loop.py tests/test_audit_loop.py tests/test_audit_server.py::test_concurrent_prompt_admission_appends_exactly_one_message tests/test_session_telemetry.py --tb=short
uv run --no-sync --with pytest python -m pytest -q tests/test_strumenti_ricchi.py -k read_files
```

64 + 3 test superati. Un avviso di deprecazione riguarda Starlette TestClient con httpx. Questi erano i controlli preliminari. Per la coda implementata vedi i [test di integrazione](../../tests/test_turn_queue.py) e il [compositore](../../web/coda.js).
