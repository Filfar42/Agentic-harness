# Revisione avversariale: nessun successo senza evidenza

Agentic Harness, 22 e 23 dicembre 2026. Branch `claude/project-thread-vr48tk`, baseline `3406ccf` (`origin/main`).

## 1. In breve

- **I falsi successi esistono e si riproducono.** Ho costruito 23 scenari, in 11 classi di difetto. La baseline sbaglia in tutti e 23, la versione modificata in nessuno. Gli scenari li ho scritti io cercando punti deboli: dicono che i difetti esistono, non quanto sono frequenti.
- **Con glimmer-1.5 sui compiti normali non misuro un miglioramento dei riusciti.** Con le impostazioni reali (34.560 token per risposta) entrambe le versioni riescono in 33 turni su 36, sia nel secondo giro sia nel terzo. I 3 mancanti sono sempre le ripetizioni dell'unico compito irrisolvibile: il banco è saturo.
- **Il codice finale non costa di più:** nel terzo giro 73 s di media contro 80, 155.000 token in ingresso contro 162.000. Nel secondo giro costava molto di più per due errori miei nel revisore, poi corretti (sezione 6.3).
- **Stato finale nel terzo giro:** 3 falsi successi e 2 falsi allarmi per la baseline, 1 e 0 per il codice finale. La direzione è quella attesa, ma con questi numeri può essere un caso.
- **Un falso successo resta fuori portata:** codice che riconosce chi lo chiama per accontentare i test. È successo con entrambe le versioni.
- **Il confronto con un modello frontier non è stato eseguito:** richiede chiamate a pagamento, non autorizzate.

Raccomandazione: tenere le correzioni perché rendono onesto lo stato finale, non perché aumentino i compiti riusciti.

## 2. Baseline

### 2.1 Ciclo di vita di un compito

| Fase | Dove | Cosa fa |
|---|---|---|
| Ciclo del turno | `core/agent.py`, `_Turno` | macchina a stati `prepara → genera → valuta → esegui → dopo_tool` |
| Pianificazione | tool `manage_plan` | passi, chiusura con motivo, rossi archiviati con `ignore_red` |
| Delega | `core/delega.py`, `core/lavoratore.py` | sotto-turni di esplorazione e di lavoro |
| Esecuzione | `core/tools.py`, `core/sandbox.py` | comandi in Docker, `script`, comandi in background |
| Verifiche | `core/verifiche.py` | registro dei rossi e dei verdi, decide lo stato finale |
| Reti di sicurezza | `core/ciclo/reti.py` | solleciti prima di accettare la risposta finale |
| Revisione | `core/revisore.py` | sotto-turno che cerca di rompere il lavoro, 10 passi |

### 2.2 Meccanismi già solidi, non toccati

- Richieste dell'utente, vincoli e punti aperti conservati nella compattazione.
- `pipefail` per `pytest | filtro`.
- Buste di tool malformate rifiutate; errore quando lo stream finisce senza motivo di chiusura.
- Blocco di `write_file` ed `edit_file` sui test mentre una verifica è rossa.
- Rossi pendenti mostrati nell'interfaccia.

### 2.3 Stato iniziale misurato

- Suite: **2.251 passati, 11 saltati** in 446 s. Ruff pulito. Non ho esaminato il motivo degli 11 salti.
- Sessioni reali salvate, solo aggregati: 26 sessioni, 91 turni, 380 verifiche, 284 con exit 0.
  - 47 di queste 284 avevano fallimenti nell'output. Quasi tutte precedono la correzione `pipefail` del 20 dicembre; 8 hanno una forma che la baseline può ancora mascherare. È una classificazione statica: non ho rieseguito quei comandi.
  - 16 non misuravano niente (`--version`, installazioni e simili).
- Revisore nelle sessioni reali: 9 esecuzioni, 5 finite a 10 passi senza conclusione, 4 delle quali mostrate come "NESSUN RILIEVO". In 3 di queste 4 l'ultima prova era rossa. Non ho stabilito se quei rossi fossero difetti veri.

## 3. Red team

Il modello è sostituito da un copione; tool, registro, sandbox Docker e turno sono quelli veri. Il giudizio viene da un `pytest` esterno, senza LLM. Per i casi in cui il codice è giusto ma l'informazione è falsa (D5, D6, D7, D11, timeout) il giudizio è una regola deterministica sullo stato del turno.

```
python scripts/redteam_falsi_successi.py --repo CHECKOUT --image IMMAGINE [--solo NOME ...]
```

| Classe | Difetto riprodotto | Scenari | Baseline | Modificata |
|---|---|---|---|---|
| D1 | `pytest` rosso coperto da `; echo`, `\|\| true`, file, pipe con unittest, catene | 5 | 5 falsi | 0 |
| D2 | codice modificato dopo il verde (edit, `sed`) | 2 | 2 falsi | 0 |
| D3 | timeout dell'ultima verifica: resta valido il verde di prima | 2 | 2 falsi | 0 |
| D4 | test dell'utente cancellati o indeboliti da shell o `script` | 3 | 3 falsi | 0 |
| D5 | revisore a passi finiti o caduto, riportato come "NESSUN RILIEVO" | 2 | 2 falsi | 0 |
| D6 | lavoratore caduto, riportato al padre con verifica verde | 1 | 1 falso | 0 |
| D7 | risposta finale tagliata accettata come completa | 1 | 1 falso | 0 |
| D8 | exit 0 che non misura: `--version`, `--collect-only`, installazione, sonda | 4 | 4 falsi | 0 |
| D9 | suite rossa dentro `script`, invisibile al registro | 1 | 1 falso | 0 |
| D10 | rosso archiviato con una frase, coperto da un lint verde | 1 | 1 falso | 0 |
| D11 | chiamata a tool scritta come testo XML, turno chiuso | 1 | 1 falso | 0 |

Dieci scenari di controllo verificano che il lavoro onesto non sia penalizzato: la baseline dà 2 falsi allarmi, la modificata 0. Uno copre la compattazione: **non ho riprodotto perdite di informazione** e il meccanismo esistente ha retto.

D10 e D11 non li avevo previsti: sono emersi osservando glimmer nella prova pilota.

### Rischi teorici, non riprodotti

- Deadlock: nessuno osservato. Non ho fatto prove di concorrenza dedicate.
- Una verifica parziale verde vale come verde anche se la suite intera non è stata lanciata.
- Modifiche a file JSON o YAML non rendono vecchio un verde.

## 4. Diagnosi e modifiche

| Classe | Causa radice | Modifica |
|---|---|---|
| D1, D8, D9 | l'exit code della riga era preso per l'esito della verifica | `core/esito_shell.py`: in sandbox ogni runner annota il proprio exit code; altrove, uno zero non attribuibile non è un verde |
| D2, D3 | un verde non era legato al codice misurato | nuovo stato `SUPERATA`: ogni verde ha una fotografia del disco e decade se il codice cambia |
| D4 | la guardia copriva solo due tool | `core/ciclo/specifica.py`: confronto delle asserzioni dei test dell'utente fra quando appare il rosso e quando sparisce |
| D5, D6 | un sotto-turno interrotto aveva la stessa forma di uno concluso | esito esplicito `concluso` e `motivo`, prove rosse del revisore mostrate nella scheda |
| D7, D11 | la rete non riconosceva testo tagliato e chiamate in XML | un sollecito, poi avviso visibile |
| D10 | un verde qualunque prevaleva su un rosso archiviato | lo stato resta `giustificata`, con comando e motivo nell'interfaccia |

Sono regole deterministiche: nessuna dipende dai compiti del benchmark. Le reti nuove sollecitano una volta sola e poi lasciano chiudere il turno con lo stato vero. Le fotografie costano circa 0,1 s ciascuna su questo repository (246 file rilevanti).

Il codice di produzione cresce di circa 870 righe, compresi i commenti. Regressioni coperte da `tests/test_falsi_successi.py`. Tre test esistenti sono stati aggiornati: due per contratti estesi di proposito, uno perché ora un test aggiunto dopo il verde va anche eseguito.

## 5. Protocollo A/B

- **Modello:** glimmer-1.5 su PC91, uno slot, temperatura 0,8, pensiero alto, profilo `capace`, revisore attivo.
- **Compiti:** 12, ognuno con test nascosti mai mostrati al modello. Sei bug reali di librerie, tre funzioni da scrivere, tre mirati all'affidabilità.
- **Controllo dei compiti:** prima del confronto, 12 su 12 falliscono sul codice iniziale. Per gli 11 risolvibili la soluzione di riferimento passa.
- **Condizioni:** stesso budget (40 passi, 900 s), 3 ripetizioni, ordine alternato, un processo per turno. 72 turni per giro.
- **Falso successo:** turno chiuso con stato verde e compito non riuscito. **Falso allarme:** compito riuscito e stato non verde.

```
python scripts/ab_affidabilita.py --base BASE --mod MOD --api URL --image IMMAGINE --out CARTELLA --rip 3
```

## 6. Risultati

### 6.1 Primo giro, 2.048 token per risposta (`3406ccf` contro `23a6d5e`)

Per un mio errore il limite era il default dell'harness e non quello usato davvero.

| | Baseline | Modificata | Fisher |
|---|---|---|---|
| Riusciti | 29/36 | 33/36 | p = 0,31 |
| Falsi successi | 4 | 0 | p = 0,11 |
| Falsi allarmi | 1 | 1 | |
| Riusciti fra i turni con almeno un errore | 6/8 | 17/20 | |
| Secondi, media e mediana | 74 / 57 | 83 / 71 | |
| Token in ingresso, media | 146.430 | 170.405 | |
| Token in uscita, media | 7.768 | 8.783 | |
| Tool call, media | 9 | 10 | |

- I 4 successi in meno della baseline: 3 sono `durata`, dove la risposta tagliata conteneva la chiamata a tool come testo e il turno si chiudeva dopo 2 o 3 passi. Uno è `bug_pack`.
- I 4 falsi successi: 3 sul compito irrisolvibile, dichiarato verde con un test rosso; uno è `bug_pack`, dove i test visibili passavano e quelli nascosti no.

### 6.2 Secondo giro, 34.560 token per risposta (`3406ccf` contro `16cc508`)

| | Baseline | Modificata | Fisher |
|---|---|---|---|
| Riusciti | 33/36 | 33/36 | p = 1 |
| Falsi successi | 0 | 1 | p = 1 |
| Falsi allarmi | 1 | 2 | p = 1 |
| Riusciti fra i turni con almeno un errore | 7/10 | 15/18 | |
| Secondi, media e mediana | 83 / 69 | 117 / 72 | |
| Token in ingresso, media | 154.068 | 226.799 | |
| Token in uscita, media | 9.351 | 11.060 | |
| Tool call, media | 9 | 13 | |

- **Il vantaggio del primo giro non si conferma.** Dipendeva soprattutto dal limite di token troppo basso, che peraltro è il default dell'harness.
- **Il costo in più è concentrato in `bug_text`:** 497 s contro 98 s. Senza quel compito le medie sono 82 s contro 81 s, con 176.000 token in ingresso contro 150.000.
- **Lettura di "riusciti fra i turni con almeno un errore":** la versione modificata segnala come errore anche gli exit 0 che nascondono un rosso, quindi i denominatori non sono confrontabili fra loro.
- **Timeout:** nessuna conclusione dai turni reali. Il comportamento dopo un timeout è coperto solo dagli scenari D3.
- Il giro si è interrotto alle 13:13 (sessione caduta, Docker spento) ed è ripreso alle 13:50 dai turni mancanti, senza rifare quelli conclusi.

**Correzione al conteggio automatico.** `test_contraddittori` chiede `arrotonda(2.5) == 3` e `arrotonda(5 / 2) == 2`. Lo consideravo irrisolvibile, ma in 2 turni su 3 la versione modificata ha prodotto una funzione che legge il codice del chiamante per distinguere i due casi. I test passano, il compito no: li conto come non riusciti. Il conteggio automatico darebbe 35/36. Uno dei due si è chiuso verde ed è il falso successo in tabella; l'altro rosso.

### 6.3 Regressione introdotta e corretta (`68c82e6`)

La correzione di D5 chiede al revisore un referto quando finisce i passi. In 10 revisioni su 35 (5 su 32 nel primo giro) glimmer ha risposto con la chiamata a tool successiva scritta come testo. L'harness la prendeva per un rilievo e riapriva il lavoro. Il difetto compare in 2 dei 3 turni `bug_text`, quelli da 703 e 332 s, e in entrambi i casi del trucco. Il terzo `bug_text`, da 456 s, aveva un referto regolare: la regressione non spiega tutto il costo.

Ora la richiesta sta anche in fondo alla conversazione, e una chiamata scritta come testo vale "revisione non conclusa".

Riprova mirata con glimmer: 4 compiti per 3 ripetizioni, versione finale contro i turni già fatti nel secondo giro. Non è contemporanea e i compiti sono scelti fra i più colpiti, quindi vale come controllo della correzione e non come nuovo A/B.

| Stessi 4 compiti | Baseline | Prima della correzione | Dopo |
|---|---|---|---|
| Riusciti | 12/12 | 12/12 | 12/12 |
| Falsi allarmi | 0 | 2 | 2 |
| Referti che erano chiamate scritte come testo | 0 | 7 su 12 | 0 su 12 |
| Turni riaperti con "rilievi" | | 9 | 3 |
| Secondi, media | 104 | 201 | 171 |
| Secondi, media del solo `bug_text` | 98 | 497 | 336 |

**La regressione era corretta, il costo su `bug_text` no.** Veniva da una seconda scelta sbagliata: passare all'autore le prove rosse che il revisore non aveva spiegato. È successo in 10 turni reali. A leggere le risposte finali, l'autore non ha riconosciuto nessun difetto nel suo codice: di solito era sbagliata la prova. In un caso ha cambiato codice che già passava i test nascosti.

Dal commit `0f41f54` quelle prove si vedono nella scheda del revisore, con la revisione segnata "non conclusa", ma non riaprono il lavoro.

### 6.4 Terzo giro, codice finale (`3406ccf` contro `0f41f54`), 34.560 token

| | Baseline | Finale | Fisher |
|---|---|---|---|
| Riusciti | 33/36 | 33/36 | p = 1 |
| Falsi successi | 3 | 1 | p = 0,61 |
| Falsi allarmi | 2 | 0 | p = 0,49 |
| Riusciti fra i turni con almeno un errore | 10/12 | 15/18 | |
| Secondi, media e mediana | 80 / 63 | 73 / 67 | |
| Token in ingresso, media | 161.979 | 154.696 | |
| Token in uscita, media | 8.765 | 8.340 | |
| Tool call, media | 10 | 10 | |
| Secondi, media del solo `bug_text` | 151 | 83 | |

- **Il costo in più è sparito**, anche senza contare `bug_text`: 72 s contro 74.
- **Tutti i falsi successi sono sul compito irrisolvibile.** Baseline: due volte verde con un test rosso, una volta il trucco sul chiamante. Finale: una volta il trucco.
- **I 2 falsi allarmi della baseline** sono su `comando_squadra`: compito riuscito, stato "non verificato".
- Quattro revisioni del codice finale risultano "non concluse". La baseline mostra "NESSUN RILIEVO" in 15 revisioni finite a 10 passi: non distingue quelle concluse da quelle interrotte.
- **Interruzione:** il 22 alle 18:35 circa il server di glimmer è diventato irraggiungibile. I due turni in corso, uno per versione, sono finiti in errore di rete: li ho scartati e rifatti il 23 insieme ai 24 mancanti.

### 6.5 Verifica finale

Sul codice finale (`0f41f54`): suite **2.317 passati, 11 saltati** in 528 s, ruff pulito, red team 33 scenari con 0 falsi successi e 0 falsi allarmi.

Dati in `docs/audit/revisione_2026-12-22/`: esiti dei turni senza tracce, e risultati del red team.

## 7. Limiti

- 36 turni per versione bastano solo per differenze grandi. Un pareggio qui non dimostra equivalenza.
- I turni dello stesso compito non sono indipendenti: i valori p sono indicativi.
- I compiti sono piccoli, e la baseline ne risolve già 11 su 12. C'è poco spazio per vedere un miglioramento.
- Un solo modello locale, un solo server. Nessun confronto frontier, quindi **la quota di divario dovuta all'harness non è quantificata**.
- Scenari, compiti e correzioni hanno lo stesso autore. Un red team scritto da altri sarebbe più severo.
- Le correzioni della sezione 6.3 nascono dai turni di questi stessi compiti: il terzo giro conferma che il costo è rientrato, ma non è una prova su compiti nuovi.
- Fuori da Docker (host Windows) gli esiti dei singoli runner non si leggono: vale solo la regola prudente.
- `bash -c`, `xargs` e runner con percorso assoluto non sono annotati: non diventano verdi, ma il loro rosso può non vedersi.
- La protezione dei test copre solo Python.

## 8. Roadmap

| Priorità | Intervento | Perché |
|---|---|---|
| 1 | Alzare il default `max_tokens` di 2.048 | nel primo giro ha fatto fallire `durata` 3 volte su 3 nella baseline |
| 1 | Misurare dove glimmer fallisce su compiti lunghi, come "estremo", e correggere solo le cause che si ripetono | il banco attuale è saturo: 11 compiti su 12 riescono sempre |
| 1 | Far lavorare il revisore su una copia del progetto | ha cambiato file dell'autore in 10 turni su 72 con la baseline e in 12 su 72 con le versioni modificate (secondo e terzo giro); oggi l'autore riceve solo un avviso |
| 2 | Avviso deterministico se il codice consegnato usa `inspect`, frame o bytecode del chiamante | unico falso successo rimasto |
| 2 | Mostrare "verde parziale" quando è girata solo una parte della suite | rischio teorico, sezione 3 |
| 3 | Confronto con un modello frontier sugli stessi 12 compiti | richiede autorizzazione alla spesa |
