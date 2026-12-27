# Perché glimmer-1.5 fallisce sui compiti difficili

23 dicembre 2026. Versione provata: `main` a `abbdf3d` (dopo l'unione della revisione sui falsi successi).

## In breve

- Su 19 turni difficili glimmer ne ha riusciti **1**. Dei 18 falliti, **16 si sono chiusi con "fatto" e verifica verde**.
- Quasi mai manca la capacità di scrivere il codice: di solito il programma è giusto per la gran parte dei casi. **Manca il controllo**: il verde viene da test che il modello ha scritto a memoria sulle parti che aveva già in mente.
- Gli errori si ripetono: lo stesso difetto è sfuggito 3 volte su 3, la stessa prova di velocità è mancata 3 volte su 3, la stessa regola delle espressioni regolari è mancata in 2 turni su 3.
- L'harness ci mette del suo: un falso rosso che blocca la chiusura, risposte lunghe tagliate e perse, un revisore che a volte sbaglia, e un controllo finale che chiede test sulle funzioni interne invece che sulle regole richieste.
- I cambiamenti che propongo per primi sono tre: correggere il falso rosso, sostituire il controllo sulle funzioni interne con uno sulle regole della richiesta, e far ricavare i valori attesi dal programma vero quando c'è.

## Come è stata fatta la prova

Sette compiti nuovi, ognuno con un giudice automatico che il modello non vede e una soluzione di riferimento che prende il punteggio pieno. Un turno è riuscito solo se passa tutti i casi. Impostazioni uguali a quelle in uso (pensiero alto, 34.560 token per risposta, revisore acceso), con un tetto di un'ora per turno. Un primo giro su tutti e sette, poi altri due giri sui sei falliti: 19 turni, 6,3 ore.

Per ogni turno ho conservato i passi, il ragionamento e una copia del lavoro a ogni modifica. Ho rigiudicato le copie di quasi tutti i turni, così si vede quando un errore nasce e se la fase finale lo toglie.

| Compito | Che cosa chiede | Giro 1 | Giro 2 | Giro 3 |
|---|---|---|---|---|
| toml | lettore TOML uguale a `tomllib` | **240/240** | | |
| difetti | trovare 20 difetti rispetto a un regolamento | 937/941 | 939/941 | 939/941 |
| foglio | foglio di calcolo con formule | 463/465 | 433/465 | 438/465 |
| lavori | esecutore di lavori in parallelo | 35/36 | 33/36 | 35/36 |
| regex | motore uguale a `re` | 1645/1647 | 1588/1647 | 1582/1647 |
| sql | `SELECT` uguale a SQLite | 643/657 | 540/657 | 504/657 |
| interprete | interprete Python senza `exec` | 74/112 | 81/112 | 84/112 |

I due turni falliti senza verde sono regex giro 2 (suite in realtà verde, rosso dovuto all'harness) e interprete giro 3 (fermato dal tetto di un'ora mentre correggeva).

## Perché fallisce

Le prime quattro cause coprono i 18 fallimenti. Ogni turno è contato sotto la causa principale; foglio compare in due righe perché ha due errori indipendenti.

| Causa | Turni | Prova |
|---|---|---|
| 1. Il programma vero era disponibile, ma non è stato usato o solo su casi scelti a mano | 9 su 9 in regex, sql, interprete | sotto |
| 2. Una regola scritta, o due regole insieme, mai provata | 5: lavori ×3, foglio giri 2 e 3 | sotto |
| 3. Una funzione dichiarata giusta leggendola, senza eseguirla | 3 su 3 in difetti | sempre lo stesso difetto |
| 4. Velocità provata solo nel verso facile | 3 su 3 in foglio | catena scritta dal fondo |

### 1. Il confronto col programma vero

Nel contenitore ci sono `re`, `sqlite3` e Python stesso: bastava chiedere a loro il risultato giusto.

- **sql**: nel giro 1 `sqlite3` compare solo al passo 51, nel giro 2 solo per i rilievi del revisore, nel giro 3 mai. Nei giri 2 e 3 due parentesi aperte di fila, `WHERE ((a > 1) AND ...)`, danno errore: è un difetto solo e causa 88 casi falliti ogni volta. Nel giro 3 è sbagliato anche `a <> 1`, e nessun test del modello usava `<>`. Sempre nel giro 3 un test giustamente rosso su `UNION` e `INTERSECT` è stato **cambiato** per andare d'accordo col codice, sulla base di una regola ricordata male.
- **regex**: il confronto con `re` c'è in tutti e tre i giri, ma su schemi scelti dal modello. Nel giro 3 dichiara "7592 casi, 0 divergenze": sono pochi schemi moltiplicati per molti testi. 57 dei 65 errori sono una sola regola mancante (il riferimento a un gruppo ancora aperto), la stessa del giro 2.
- **interprete**: nei giri 1 e 2 i valori attesi sono scritti a memoria; nel giro 2 il modello parla di "batteria di confronto con CPython", che però non c'è. Nel giro 3 il confronto è vero, su circa 200 programmi suoi, ma resta fuori ciò a cui non aveva pensato.

Quanto costa trovarli: nei giri 2 e 3 di sql il **primo** caso casuale del giudice fallisce già; nei giri 2 e 3 di regex fallisce l'ottavo. I casi casuali non bastano però sempre: in regex giro 1 serve il numero 492 e in sql giro 1 i miei 500 non trovano niente, mentre 14 casi mirati falliscono.

### 2. Regole scritte e mai provate

- **foglio giro 3**: la richiesta dice che di celle e intervalli contano solo i numeri. `=SOMMA(A3)` con un testo in A3 dà errore. Nessuna prova.
- **foglio giro 2**: intervalli scritti al contrario ed eliminazione di righe insieme; tre sequenze mandano il programma in ciclo senza fine.
- **lavori**: chiusura mentre un lavoro sta riprovando (giro 1), attese annidate su due livelli (giro 2), precedenza di chi riprende (giro 3). Nel giro 3 il modello aveva scritto che quell'ordine era "da rafforzare" e poi non l'ha fatto.

### 3. Funzioni promosse a occhio

In `difetti` ne trova sempre 19 su 20. Quello che sfugge è sempre `conta_lavorativi` con le date rovesciate: la chiamata interna perde le opzioni. Nel giro 3 il modello ricopia la riga senza opzioni e subito dopo scrive "le opzioni passano nella ricorsione, corretto". Nel giro 1 l'aveva anche eseguita, senza opzioni.

### 4. Velocità

La richiesta parla di una catena di 20.000 celle. In tutti e tre i giri regge se scritta dall'inizio e supera i 30 secondi se scritta dal fondo. Il modello prova solo il primo caso.

## Che cosa ci mette l'harness

| Problema | Quante volte | Effetto |
|---|---|---|
| **Falso rosso**: `pytest \| grep FAILED` o `pytest \| head` resta "rosso" anche dopo una suite verde | 2 turni, 3 riaperture | In regex giro 2 il revisore non è mai partito e il turno si è chiuso rosso con 302 test verdi. Riprodotto a secco; con `tail` non succede |
| **Risposta tagliata**: pensiero e file dividono gli stessi 34.560 token | 5 turni su 19 | Il file si perde tutto e viene riscritto da capo, 4-5 minuti ogni volta |
| **Revisore che non conclude** nei 10 passi | 6 revisioni su 18 | Restituisce prove rosse senza dire se sbaglia il codice o la prova |
| **Revisore che sbaglia** | 4 turni | In lavori giro 2 il rilievo contraddice la richiesta, il modello obbedisce e il punteggio scende da 34 a 33. In sql giro 2 un valore atteso sbagliato costa circa 20 passi |
| **Revisore che modifica il progetto**, cosa che non dovrebbe poter fare | 2 turni | Segnalato dall'harness stesso |
| **Controllo "funzioni nuove senza test"** | 12 turni su 18 | Chiede test di funzioni interne (`emit`, `edges`, `Frame`): in nessun turno ho trovato casi guadagnati grazie a quei test |

La fase dopo il revisore è durata in tutto circa un'ora su 6,3. Ha migliorato il punteggio in 5 turni, l'ha peggiorato in 1 e l'ha lasciato uguale in 12. Non va tolta: **l'unico successo, toml, lo deve al revisore** (da 238 a 240), e in interprete giro 3 il revisore ha trovato cinque difetti veri. Rende quando ha una regola precisa o il programma vero con cui confrontarsi.

Inoltre, dopo le correzioni finali, il messaggio di chiusura spesso racconta solo quelle e non dice che cosa resta non provato.

## Possibili cambiamenti

Nessuno è stato applicato. In ordine di convenienza:

| | Cambiamento | Causa che tocca | Impegno | Effetto atteso |
|---|---|---|---|---|
| A | **Falso rosso**: per `pytest \| head` e `pytest \| grep` contare l'esito di pytest, come già con `tail` | harness | piccolo | sicuro, il difetto è riprodotto |
| B | **Regole al posto delle funzioni interne**: prima di chiudere, l'elenco delle regole della richiesta con accanto il test che le prova; quelle scoperte tornano al modello. Comprende le coppie di regole e, per la velocità, l'ordine sfavorevole | 2, 3, 4 | medio | il più ampio, ma da misurare: dipende da quanto bene il modello compila l'elenco |
| C | **Valori attesi dal programma vero**: se la richiesta dice "identico a X" e X è nel contenitore, chiedere un confronto con ingressi generati combinando gli elementi elencati, e non accettare valori scritti a memoria | 1 | medio | forte su sql e regex, parziale su interprete |
| D | **Revisore**: ogni rilievo cita la regola o l'esito del programma vero; niente scrittura fuori da `.analisi`; più passi | harness, 1, 2 | medio | meno rilievi sbagliati |
| E | **File lunghi**: riservare una parte dei token al file, oppure farlo scrivere a pezzi | harness | medio | circa 4-5 minuti in un turno su quattro |
| F | **Chiusura**: il messaggio finale copre tutto il lavoro e dice che cosa non è stato provato | falsi successi | piccolo | non alza i punteggi, rende onesto l'esito |

Consiglio di partire da A, B e C. Per misurarli: stessi sei compiti, tre giri con e senza ciascun cambiamento (circa 5,5 ore a braccio), più qualche compito nuovo mai visto, per non aggiustare l'harness su questi sette.

## Limiti

- Tre giri per compito, uno solo per toml: le frequenze sono indicative. Che il confronto precoce con `tomllib` spieghi il successo di toml è un'ipotesi, non un risultato.
- La classificazione l'ho fatta io leggendo i turni, senza un secondo lettore.
- I compiti sono scritti per essere difficili e il criterio è "tutto giusto": 18 su 19 non è la frequenza d'errore nell'uso normale.
- Durante la prova ho tolto dai giudici alcuni casi ambigui e rigiudicato i turni interessati. In foglio giro 1 uno dei due errori rimasti (`=A1:A2`) dipende da una regola chiarita dopo: il fallimento resta per l'altro. In difetti giro 1 due dei quattro errori vengono da un'ambiguità corretta poi.
- In interprete alcuni casi (metaclassi, `except*`) non sono nominati nella richiesta, che chiede in generale la stessa semantica di Python. Anche senza questi i tre turni falliscono: `super()` con ereditarietà multipla è chiesto e fallisce 3 volte su 3.

## Rifare la prova

Compiti e giudici sono in `scripts/compiti_difficili/`, il programma che li esegue è `scripts/esperimento_difficile.py`, e `scripts/compiti_difficili/storia.py` rigiudica le copie intermedie di un turno.
