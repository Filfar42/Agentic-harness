# Compattazione e riletture in Presenze 2

**Le riletture non sono diminuite.** A parità di passi, la quota di riletture dirette è salita dal 61,8% al 70,9%. I riepiloghi hanno conservato meglio lo stato delle verifiche. La sonda sui singoli checkpoint e la prova dal vivo misurano effetti diversi.

Prova del 20 dicembre 2026 con Glimmer 1.5, profilo `capace`, ragionamento `high`, temperatura 0,6 e seed richiesto 42. Ogni esecuzione parte da una copia temporanea di `duro/modello` con il testo originale di `duro/PROMPT.md`. Il progetto di lavoro e la cartella di valutazione rimangono fuori dalla sandbox. Il limite è 60 passi, con monitor attivo, soglia 0,75 e tetto di compattazione di 32.768 token, Docker senza rete, senza approvazione del piano né delega. La misura riguarda il comportamento dell'agente. Non è stato assegnato un punteggio funzionale sui casi nascosti o sul carico annuale.

## Confronto delle esecuzioni dal vivo

| Misura a 60 passi | A iniziale | B registro e cache | C2 anche monitor shell |
| --- | ---: | ---: | ---: |
| Riletture dirette / richieste | 55 / 89 | 58 / 92 | 95 / 134 |
| Riletture shell / richieste riconosciute | 0 / 14 | 60 / 118 | 4 / 25 |
| Comandi identici / chiamate a run_command | 0 / 10 | 0 / 34 | 0 / 11 |
| Invocazioni pytest ripetute / totali | 1 / 5 | 1 / 4 | 0 / 1 |
| Ricerche identiche / totali | 1 / 12 | 0 / 0 | 0 / 4 |
| Operazioni di scrittura riuscite | 8 | 1 | 4 |
| Passi completati prima dei riepiloghi | 54 | 43 e 45 | 37 |

Tutte le prove sono terminate al limite di passi. Nessuna ha riprodotto lo stallo entro 60 passi. La prima esecuzione C è stata interrotta al passo 22 e sostituita da C2, ripartita da zero. [Contatori a 30 e 60 passi](presenze_compattazione.json).

Nei primi 30 passi le riletture dirette erano già 26, 9 e 54, rispettivamente. Nessuna versione aveva ancora riassunto la cronologia. In C2, 70 delle 95 riletture precedono la prima compattazione. I comandi e le modifiche della coda hanno invalidato gli estratti del primo checkpoint. Un intervento sul solo riepilogo non copre il tratto in cui si concentra la maggior parte delle ripetizioni.

In C2 il modello ha provato più volte il calcolo annuale attraverso comandi Python diversi, con due timeout di 120 e 600 secondi. Il conteggio dei comandi letteralmente identici non lo cattura. L'unico pytest di C2 precede le modifiche. Il passaggio da una ripetizione a zero non prova maggiore efficienza. Le ultime suite osservate in A e B erano ancora rosse, rispettivamente con uno e sette test falliti.

C2 era già in esecuzione quando sono stati affinati il tracciamento del revisore, la gestione di separatori shell e la conservazione dei percorsi storici. Queste ultime modifiche sono state verificate con test mirati e, per i percorsi, rigenerando i sei riepiloghi originali. Non hanno una quarta esecuzione dal vivo dedicata.

## Interruzioni nella conversazione originale

La telemetria di tutti e tre i turni immediatamente precedenti ai primi tre «continua» riporta `stallo`. Il limite impostato era 500 passi. In ciascun turno i dieci passi finali hanno usato esclusivamente `read_file` e `read_files`. Il monitor considera nuova una riga se per quel percorso non aveva ancora visto lo stesso numero di riga con lo stesso testo. Gli avvisi automatici non azzerano il conteggio.

| Turno | Passo dell'ultima compattazione | Passo dello stop | Richieste di file negli ultimi 10 passi | Di cui risposte «invariato» |
| --- | ---: | ---: | ---: | ---: |
| 1 | 153 | 161 | 44 | 2 |
| 2 | 41 | 52 | 31 | 0 |
| 3 | 13 | 36 | 37 | 4 |

La prima compattazione indicata nella tabella cade durante la serie finale di riletture. Nel terzo turno passano 23 passi dall'ultimo riepilogo. La compattazione da sola non spiega tutti gli arresti. Per calcolare i passi si confrontano i timestamp. Il riepilogo è inserito all'inizio della coda conservata, quindi la posizione nel JSONL da sola inganna.

Il registro delle verifiche rimaneva rosso per comandi composti con `pytest` seguito da Git. In due risultati si leggono sia `21 passed` sia un errore Git perché la copia non era un repository. I codici 129 e 128 riguardano il comando complessivo. La modifica conserva entrambi gli estratti e non promuove automaticamente una verifica fallita a verde.

## Cosa poteva consultare il modello

Ho ricostruito la vista API prima di ciascuno dei 30 passi finali con le funzioni di riduzione di `3a8ebea` e poi con quelle aggiornate, mantenendo le chiamate originali. Delle 112 richieste, 6 hanno ricevuto «invariato» e una era troncata. Per le 105 restanti ho cercato lo stesso percorso, numero di riga e testo nei risultati di lettura non troncati già presenti nella vista API. I numeri sono una stima conservativa. Escludono riepiloghi, estratti, risultati della shell e copie parzialmente troncate.

| Vista ricostruita | Richieste con tutte le righe già visibili | Righe corrispondenti su 6.501 |
| --- | ---: | ---: |
| Iniziale | 6 su 105 | 578 (8,9%) |
| Aggiornata | 7 su 105 | 655 (10,1%) |

Il monitor conserva le impronte delle righe per tutto il turno. Un contenuto può quindi risultare già visto al monitor anche dopo che il modello ne ha perso il testo. Conservare metadati e brevi estratti aiuta a localizzarlo ma non lo rende interamente disponibile per una modifica.

## Prove a parità di cronologia

Riassunti rigenerati sul primo turno, stessi sei confini e archivio disponibile. Il terzo riepilogo chiude per ID i due obiettivi di test con `11 passed` e `21 passed`. I cinque test falliti non riappaiono fra gli aperti successivi. La nota che invitava a diffidare della memoria non viene riproposta. Lo stato attivo finale passa da 1.800 caratteri con troncamento a 1.093 senza troncamento.

Nel quarto riepilogo della prima prova il modello ha sostenuto che le correzioni non erano state applicate malgrado le modifiche dei tratti precedenti. Ho quindi conservato per il riassuntore fino a sei percorsi con scritture riuscite, anche dopo aver invalidato il contenuto. Nella seconda prova il modello ha indicato correttamente che non c'erano state scritture nel nuovo tratto. Rimane possibile che un riassunto interpreti male la storia. L'associazione fra ID e prova è generata dal modello.

Una sonda separata, prima dell'ultima correzione del parser shell, ha chiesto al modello la sola azione successiva mantenendo identici riepilogo e coda. Cinque checkpoint su sei avevano un registro utilizzabile. Sul secondo le modifiche nella coda lo avevano invalidato. Senza registro il modello ha proposto 9 file via `read_files` e 2 comandi con pytest. Con il registro ha proposto 4 file e 2 comandi con pytest. Queste sono proposte su un campione piccolo, senza esecuzione dei tool. Alcuni comandi contenevano anche letture via shell.

## Come leggere i risultati

- Le letture sono contate per file o intervallo, anche dentro un batch. Una rilettura ha tutte le coppie numero di riga e testo già osservate nello stesso file, oppure riceve «invariato». Le risposte troncate contano come richieste ma non come prove di ripetizione.
- Per la shell si contano a parte i percorsi letterali in `cat` e `sed -n N,Mp`. Una ripetizione richiede lo stesso percorso e lo stesso intervallo. Restano fuori glob, script, letture in Python e sovrapposizioni fra strumenti diversi.
- Si confrontano i comandi completi e, separatamente, le invocazioni di pytest estratte dalle pipeline. Si azzerano i contatori di ripetizione di shell, ricerche e comandi dopo un tool di scrittura o script riuscito. I comandi che cambiano file indirettamente non sono ricostruiti.
- Una singola esecuzione per versione non isola l'effetto delle modifiche. I percorsi temporanei differiscono e il backend può produrre traiettorie diverse anche con il medesimo seed. Una verifica ripetuta può essere necessaria. Le ripetizioni misurate non sono tutte sprechi.

## Riproduzione

Dalla radice dell'harness, con il modello configurato e l'immagine Docker disponibile, eseguire su ciascuna versione il comando seguente. Il nome della prova etichetta la traccia, il codice eseguito è quello della versione presente su disco.

```powershell
.venv/Scripts/python.exe scripts/benchmark_presenze.py ../glimmer-1.5/duro prova --steps 60
.venv/Scripts/python.exe scripts/misure_presenze.py $env:TEMP/presenze-prova.json
```

Per esaminare una sessione JSONL già registrata, indicarla in `$sessione`. La prima sonda genera le azioni successive con e senza il registro lasciando identici gli altri messaggi. La seconda rigenera i riassunti agli stessi tagli del primo turno. Entrambe chiamano il modello configurato senza eseguire i tool proposti. Le tracce possono contenere dati del progetto e restano nella directory temporanea.

```powershell
.venv/Scripts/python.exe scripts/sonda_presenze.py $sessione $env:TEMP/sonda-presenze.json
.venv/Scripts/python.exe scripts/sonda_presenze.py $sessione $env:TEMP/riassunti-presenze.json --riassunti
.venv/Scripts/python.exe scripts/misure_presenze.py $sessione --visibilita
```
