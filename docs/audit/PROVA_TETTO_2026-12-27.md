# TETTO: glimmer sa riparare il proprio lavoro, se gli si mostra l'errore?

27 dicembre 2026. Versione provata: `abbdf3d`, la stessa che aveva prodotto i lavori falliti, così l'unica novità sono i casi mostrati. Script: `scripts/prova_tetto.py`.

## In breve

- **GO secondo la regola fissata prima della prova:** 4 compiti su 6 riparati (soglia: almeno 4). Sono al pieno 12 lavori su 18.
- **Con un controllo più severo, aggiunto da me durante la prova, i compiti sono 3 su 6**, cioè zona grigia: i tre lavori di `regex` sbagliano ancora uno o due casi rari su 1.647 con altri semi casuali.
- **Il dato più utile:** glimmer ripara il **96%** dei casi che gli si mostrano (108 su 112) e solo il **18%** di quelli ancora sbagliati che non gli si mostrano (43 su 242).
- Quindi sa correggere, ma corregge quello che vede. Il limite principale è trovare gli errori, e mostrargliene pochi non gli fa trovare gli altri.
- Il verde dei suoi test resta poco affidabile anche qui: su 19 giri chiusi da solo con verifica verde, 8 avevano ancora errori.

## Come è stata fatta

I 18 lavori falliti del 23 dicembre (6 compiti, 3 serie). A ogni giro glimmer riceve la cartella, la richiesta originale e fino a 5 casi sbagliati, con ingresso, atteso e ottenuto, senza spiegazioni. Al massimo 3 giri da 20 minuti. Dopo ogni giro il giudice rigioca tutto con casi casuali nuovi.

In tutto 35 giri, 8,2 ore di modello, 2,4 milioni di token scritti. Nessun giro perso per la rete.

## Risultati

| Compito | Serie 1 | Serie 2 | Serie 3 | Al pieno | Con altri semi |
|---|---|---|---|---|---|
| lavori (36) | 35, **36** | 33, **36** | 35, 35, **36** | 3 su 3 | 3 su 3 |
| difetti (941) | 937, **941** | 939, **941** | 939, 940, **941** | 3 su 3 | 3 su 3 |
| foglio (465) | 463, 463, **465** | 430, 455, **465** | 437, **465** | 3 su 3 | 3 su 3 |
| regex (1647) | 1646, **1647** | 1580, **1647** | 1574, 1645, **1647** | 3 su 3 | 0 su 3 |
| sql (657) | 642, 648, 656, 655 | 559, 578, 578, 655 | 513, 537, 588, 655 | 0 su 3 | |
| interprete (112) | 74, 88, 95, 100 | 81, 90, 95, 100 | 84, 91, 96, 97 | 0 su 3 | |

Il primo numero è il lavoro di partenza rigiudicato con i semi nuovi, perciò può differire di poco dal punteggio del 23 dicembre. "Con altri semi" vuol dire pieno con il seme originale e con altri tre.

Dei 12 lavori riparati, 7 sono arrivati al pieno al primo giro e 5 al secondo. Nessuno al terzo.

### Casi mostrati e casi non mostrati

Per ogni giro ho preso i casi sbagliati prima e ho guardato se dopo erano giusti. Contano solo i casi presenti in entrambi i giudizi, quindi quasi tutti casi fissi.

| Compito | Mostrati, riparati | Non mostrati, riparati |
|---|---|---|
| lavori | 6 su 6 | nessuno |
| difetti | 9 su 9 | nessuno |
| foglio | 6 su 6 | 3 su 3 |
| regex | 8 su 8 | 0 su 1 |
| sql | 38 su 38 | 22 su 69 |
| interprete | 41 su 45 | 18 su 169 |
| **Totale** | **108 su 112 (96%)** | **43 su 242 (18%)** |

Un caso non mostrato che resta sbagliato per più giri viene contato ogni volta.

### Dove si ferma

- **interprete**: partiva da 28-38 casi sbagliati e in tre giri ne poteva vedere al massimo 15. Il pieno era quasi fuori portata per come è fatta la prova. Restano soprattutto le classi avanzate (metaclassi, `super()` con più genitori, nomi privati, descrittori) e i testi esatti di alcuni messaggi d'errore.
- **sql**: tutte e tre le serie finiscono a 655 su 657. Otto giri su nove hanno toccato il limite di 20 minuti, quindi qui conta anche il tempo. Nella serie 1 l'ultimo giro ha rotto due casi e ne ha riparato uno.
- **Regressioni**: rare. Sui casi confrontabili, 10 rotti in 35 giri, contro 151 riparati.

## Che cosa non dimostra

- Gli errori li ha trovati il giudice, che conosce la risposta. È il massimo ottenibile, non quanto renderanno controlli costruiti da noi.
- I casi fissi mostrati sono gli stessi che poi danno il punteggio. In `lavori` e `difetti`, dove quasi tutto è fisso, il pieno dice "ha corretto l'errore indicato", non "ha trovato tutti gli errori possibili".
- Non c'è un gruppo di confronto che riceva altri 3 giri **senza** i casi. Una parte del guadagno potrebbe venire dal solo tempo in più.
- Il controllo con altri semi non era nel protocollo: l'ho aggiunto dopo i primi risultati. Per questo la decisione formale resta quella della regola iniziale.
- In `difetti` serie 1 il controllo dei file da non toccare segnala una differenza, ma è un chiarimento a `REGOLE.md` fatto da noi il 23 dicembre dopo quel lavoro. Glimmer non l'ha modificato.
- Sei compiti sono pochi.

## Raccomandazione

Restare su glimmer e investire nel **trovare gli errori**, non in un modello migliore. In ordine:

1. **Confronto automatico col programma vero dove esiste** (`re`, `sqlite3`, Python): molti casi generati, e a glimmer si mostrano le differenze, raggruppate per causa e non solo 5 alla volta. Copre `regex`, `sql` e `interprete`, 9 dei 18 lavori.
2. **Controlli ricavati dalle regole della richiesta** dove il programma vero non c'è (`lavori`, `difetti`, `foglio`).
3. **Chiudere solo quando un giro di casi nuovi non trova più niente**, perché il verde dei test del modello da solo sbaglia ancora 8 volte su 19.

Il passo 2 e una prima forma del passo 1 sono già nelle modifiche A, B e C, che la misura da 36 turni sta confrontando ora con la versione senza. È la domanda giusta dopo questo risultato: quanto di questo guadagno resta quando gli errori li deve trovare l'harness, senza il giudice. La misura è però piccola: per un disegno simile (12 compiti × 3, falsi successi dall'84% al 50%) la simulazione in `docs/esperimenti/E1_REGOLE_E_PROGRAMMA_VERO.md` dà 0,49 di potenza. Un esito nullo quindi non basterebbe a scartare la strada.
