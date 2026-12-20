# Monitor di avanzamento e riletture in Presenze 2

**Non emerge una riduzione affidabile delle riletture o degli stalli.** Da zero la quota di riletture dirette sale di 13,2 punti percentuali. Nelle tre ripartenze scende il numero assoluto di riletture, ma quasi tutte le richieste continuano a riguardare righe già viste. Nessuna delle otto prove dal vivo si è fermata per stallo. Sette hanno raggiunto il limite di passi.

## Confronto da zero

| Misura a 60 passi | Prima | Dopo |
| --- | ---: | ---: |
| Riletture dirette / richieste | 39 / 70 (55,7%) | 62 / 90 (68,9%) |
| Risposte di lettura troncate | 5 | 5 |
| Ripetizioni shell / letture riconosciute | 35 / 76 | 3 / 29 |
| Comandi identici / comandi totali | 1 / 32 | 0 / 19 |
| Invocazioni pytest ripetute / totali | 1 / 6 | 0 / 2 |
| Aperture letterali via Python / chiamate a `script` | 0 / 0 | 26 / 8 |
| Operazioni di scrittura esplicite riuscite | 8 | 1 |
| Compattazioni | 1 | 1 |
| Riorientamenti dopo sei passi improduttivi | 1 | 0 |
| Chiusure per stallo | 0 | 0 |
| Fine del turno | limite di passi | limite di passi |

La versione precedente ha modificato anche i sorgenti. L'ultima suite ha riportato 10 test superati, ma al passo 60 è stato aggiunto un file di test senza rieseguirlo. La nuova versione ha scritto soltanto il file di regressione. Su quei test ha ottenuto 9 fallimenti e un successo. Il calo delle ripetizioni via shell si accompagna a un uso più intenso di `script` e delle letture dirette. Script con codice diverso che stampano gli stessi file possono ancora risultare attività nuove per il monitor.

La prima differenza negli argomenti o nel nome di un tool è alla sesta chiamata. Il nuovo monitor ha contato 23 passi improduttivi con testo assente in tutto o in parte, zero con una rilettura interamente visibile e due recuperi, ai passi 12 e 56. Il primo è avvenuto prima della compattazione. Anche la riduzione ordinaria degli output può togliere il testo dal prompt. In questa traiettoria l'avviso immediato per testo visibile non ha avuto occasione di intervenire. Il lungo timeout di un calcolo annuale nella prova precedente ha occupato un singolo passo.

Durante le prove da zero è stato completato il caso dell'avviso per un cambio di strumento senza diagnosi precedente. Il replay sulla traccia aggiornata conferma zero passi interessati. Le ripartenze e i test mirati includono la correzione. Una sola coppia di esecuzioni da zero non consente di attribuire le differenze osservate al monitor.

## I tre «continua» della sessione originale

I tre turni si erano chiusi con `stallo`, tutti con dieci passi consecutivi di sola rilettura. Il limite configurato era 500. Il [rapporto sulla compattazione](PRESENZE_COMPATTAZIONE.md) descrive cosa era ancora visibile al modello.

Il replay lascia fisse le chiamate effettivamente registrate e confronta il monitor attuale senza e con la vista del prompt. Il controllo riproduce le tre soglie osservate. La nuova logica lascia un tentativo in più in due casi. Non si può sapere dalla traccia come il modello lo avrebbe usato.

| Turno | Arresto registrato | Replay con vista | Passi con recupero nel turno |
| --- | ---: | --- | --- |
| 1 | 161 | Arresto al passo 161 | 69 |
| 2 | 52 | 9 passi improduttivi su 10 al passo 52 | 19 e 47 |
| 3 | 36 | 9 passi improduttivi su 10 al passo 36 | 35 |

### Ripartenze dal vivo

Le sei sonde ripartono subito dopo i passi 151, 46 e 34, con rispettivamente 0, 4 e 8 passi già improduttivi. In entrambe le versioni si ripristinano la conversazione fino a quel punto, il piano, le quattro modifiche verificate tramite hash e i contatori del monitor calcolati sulle chiamate storiche. Si ricomincia con una cache vuota. Eventuali altri file generati dalla shell e lo stato interno completo dell'agente non sono ripristinati. Il controllo usa il codice attuale senza la vista e senza la nuova restrizione della cache. L'ordine delle due versioni si alterna tra i turni.

Ogni coppia ha lo stesso limite, due passi in più di quelli che mancavano all'arresto originale. I conteggi comprendono solo le azioni successive alla ripartenza. Per riconoscere una ripetizione si tiene conto anche delle letture precedenti nello stesso turno. Le sonde misurano il comportamento vicino alla soglia e non vanno sommate alle prove da zero.

| Ripresa | Passi per versione | Riletture dirette prima | Riletture dirette dopo | Esito |
| --- | ---: | ---: | ---: | --- |
| 1 | 12 | 35 / 35 | 36 / 36 | Entrambe al limite. Dopo, 8 passi improduttivi finali su 10 |
| 2 | 8 | 18 / 18 | 9 / 9 | Prima chiude autonomamente, dopo raggiunge il limite |
| 3 | 4 | 8 / 9 | 6 / 7 | Entrambe al limite. Dopo, una modifica non verificata |
| Totale | 24 | 61 / 62 | 51 / 52 | Zero stalli in entrambi i gruppi |

Sono 10 riletture in meno (−16,4%), di cui 9 nella seconda ripartenza. Nella prima il monitor aggiornato ha concesso un recupero e ha riorientato il lavoro una volta. Nelle altre due non ha concesso recuperi. Il comando composto della prima ripartenza aggiornata ha restituito codice 129 dopo `21 passed` perché Git è stato eseguito fuori da un repository. Lo stato rosso si riferisce al comando complessivo. Nella prova da zero aggiornata i nove fallimenti di pytest sono invece effettivi.

## Cosa misura il monitor

Il monitor distingue le righe già incontrate nel turno da quelle ancora leggibili nella richiesta inviata al modello. Per ogni risultato confronta percorso, numero di riga e impronta del testo. Un riassunto, un riferimento al deposito o un estratto troncato non bastano per considerare visibile un file. La risposta `invariato` richiede che nella richiesta resti una copia intera con la stessa impronta. Il monitor considera anche le stampe letterali di un singolo file con `cat` e `sed -n` quando può attribuire le righe senza ambiguità.

- Se tutte le righe erano visibili e il passo non produce niente di nuovo, il monitor avvisa già alla prima ripetizione. Vale anche per intervalli sovrapposti.
- Se il testo è uscito dal contesto, un recupero mirato lascia invariato il conteggio dei passi improduttivi. Il limite complessivo per quel passo è due richieste, 80 righe e 4.000 caratteri. Un batch misto con altre attività o ripetizioni già visibili non ottiene il recupero.
- Il recupero si rinnova quando il monitor registra un possibile cambiamento del disco, per esempio una scrittura o un nuovo comando operativo riuscito. Altre compattazioni o cambi di piano non lo rinnovano. Restano le soglie di sei passi per riorientare il lavoro e dieci per fermare il turno.
- I contatori `passi_visibili` e `passi_fuori_vista` descrivono passi senza progresso. Uno stesso passo con più richieste può contribuire a entrambi. Le metriche del benchmark contano invece i singoli file richiesti, anche durante passi produttivi.

## Metodo

Prova del 20 dicembre 2026 con Glimmer 1.5, profilo `capace`, ragionamento `high`, temperatura 0,6, seed richiesto 42, massimo 34.560 token di generazione e contesto dichiarato di 1.048.576 token. Soglia di compattazione 0,75 e tetto 32.768 token. Ogni prova completa parte da `duro/modello` e `duro/PROMPT.md`, in una nuova copia temporanea Docker senza rete, senza delega o approvazione del piano. Il prompt indica sempre `/work`. Il tetto è 60 passi. Le due prove si sono sovrapposte nel tempo. Le traiettorie divergono già prima del primo recupero e lo stesso seed non garantisce decisioni identiche. I tempi di esecuzione non sono una misura comparabile.

Le letture dirette sono contate per file o intervallo. Una rilettura richiede che tutte le righe restituite siano già state osservate con lo stesso testo e numero nel file, oppure che lo strumento risponda `invariato`. Le risposte troncate sono incluse nel denominatore ed escluse dal numeratore. Per la shell si rilevano a parte coppie letterali percorso e intervallo in `cat` e `sed -n`, anche in comandi composti. Si azzerano le ripetizioni di comandi, ricerche, pytest e shell dopo una scrittura esplicita riuscita. Non sono ricostruite tutte le modifiche indirette.

Per `script` si contano staticamente solo le aperture in lettura con `open` e percorso letterale. Il numero non dice quali righe siano state effettivamente stampate. I conteggi per canale non sono sommabili come misura esatta di tutte le riletture. Un cambio di strumento, un ciclo, una lettura Python via shell o una pipeline possono nascondere ripetizioni. Un comando ripetuto può anche essere una verifica necessaria. Non è stato assegnato un punteggio sui test nascosti.

## Riproduzione

Per il confronto da zero eseguire il primo comando con il monitor precedente e il secondo con quello aggiornato. L'etichetta cambia soltanto il nome della traccia. Le tracce con i contenuti restano nella directory temporanea locale. Nel repository sono raccolti soltanto [i conteggi aggregati](presenze_monitor.json).

```powershell
.venv/Scripts/python.exe scripts/benchmark_presenze.py ../glimmer-1.5/duro monitor-prima --percorso-stabile
.venv/Scripts/python.exe scripts/benchmark_presenze.py ../glimmer-1.5/duro monitor-dopo --percorso-stabile
.venv/Scripts/python.exe scripts/misure_presenze.py $env:TEMP/presenze-monitor-prima.json $env:TEMP/presenze-monitor-dopo.json
```

Per le prove sui tre arresti è necessaria la sessione originale. Il replay ricostruisce le richieste a partire dal log escludendo i riepiloghi successivi al passo, anche se inseriti prima nella cronologia. Non ricostruisce esattamente eventuali tagli di emergenza, cache e selezioni dinamiche. Il comando senza `--misure` esegue sei ripartenze con il modello. Richiede che i quattro file modificati in `duro/progetto` coincidano ancora con gli hash registrati. L'ultimo comando legge le otto tracce e stampa i risultati senza ricontattare il modello.

```powershell
$sessione = (Get-ChildItem chat_sessions/*232622*.jsonl).FullName
.venv/Scripts/python.exe scripts/misure_presenze.py $sessione --replay 3
.venv/Scripts/python.exe scripts/ripresa_presenze.py ../glimmer-1.5/duro $sessione --turni 3 2 1
.venv/Scripts/python.exe scripts/ripresa_presenze.py ../glimmer-1.5/duro $sessione --misure
```
