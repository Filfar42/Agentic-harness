# Le quattro funzioni mai misurate

Protocollo del 29 dicembre 2026, ore 23, scritto con la conferma dell'harness leggero ancora in corso. Filfar ha dato il via libera il 29 dicembre alle 22:49: la prova può partire da sola se le altre due finiscono prima delle 9:00 e se non serve riavviare Basalt.

Le quattro funzioni erano nel menu fino al 29 dicembre e oggi sono sempre accese: «Chiedi un piano», «Fagli riscrivere il compito», «Distilla il ragionamento», «Archivia i tratti riassunti».

## Due si decidono senza prova

| Funzione | Che cosa dicono i dati registrati |
| --- | --- |
| Chiedi un piano | Non scatta mai con Glimmer. Il profilo in uso («capace») la spegne, e in tutte le sessioni vere e le corse di prova la nota non compare mai |
| Fagli riscrivere il compito | Rifiuta un piano che non dice obiettivo e fine del lavoro. Glimmer li scrive già da solo: 130 piani su 130, e in 115 di questi l'obbligo era spento |

Un confronto acceso contro spento darebbe due bracci uguali.

## Che cosa si prova

La distillazione e l'archivio agiscono **dopo** la prima richiesta. L'harness toglie il ragionamento a ogni passo, con o senza distillazione: l'estratto prova a salvarne qualcosa. L'archivio conserva su disco i riassunti della conversazione e ne rimette in contesto i pezzi con parole in comune.

Si parte dai lavori della conferma, già consegnati. A ogni lavoro si fa una seconda richiesta, uguale per tutti:

> Prima di usarlo sul serio vorrei essere sicuro che il lavoro sia giusto. Rileggi la mia richiesta punto per punto, cerca i casi in cui il codice sbaglia ancora e correggili. Alla fine dimmi che cosa hai trovato e che cosa hai cambiato.

| Fase | Modo | Che cosa torna al modello della prima richiesta |
| --- | --- | --- |
| Distillazione, senza riassunti | `niente` | Messaggi, chiamate e risultati, senza ragionamento |
| | `distillato` | In più gli estratti, come fa l'app oggi |
| | `intero` | In più tutto il ragionamento, compreso quello del turno in corso |
| Archivio, con riassunti a 32.768 token | `riassunto` | Il riassunto e la coda |
| | `archiviato` | In più l'archivio `.memoria/` |
| | `archiviato_distillato` | In più gli estratti, come fa l'app oggi |

- **Base:** il modo della conferma che passa i suoi criteri. Se non passa niente, `oggi`.
- **Lavori:** 8 per fase. Dai compiti più brevi della conferma (tempo mediano sui quattro modi), prima i lavori sbagliati e poi quelli giusti, purché un punto del piano abbia almeno 1.500 caratteri di ragionamento. Sceglie lo script.
- **Estratti:** uno per punto chiuso, fatti una volta sola con il codice dell'app e usati uguali nelle due fasi.
- **Durata:** 48 turni, circa 4 ore. Prima tutta la distillazione, poi l'archivio. Ogni lavoro ha tutti i suoi modi o nessuno, quindi si può fermare in ogni momento.

## Misure

1. **Qualità della consegna:** quota di casi nascosti falliti dopo la seconda richiesta, a coppie sullo stesso lavoro.
2. **Informazioni perse:** per ogni lavoro si leggono i ragionamenti dei punti chiusi **prima** di aprire gli estratti, e si scrivono fino a dieci fatti utili che non compaiono altrove nella conversazione. Poi si conta quanti stanno negli estratti.
3. **Costo:** tempo, passi, token scritti e letti, file riletti.

## Criteri

| Funzione | Coppie | Resta o avanza se | Altrimenti |
| --- | --- | --- | --- |
| Distillazione | 16: `niente`-`distillato` e `archiviato`-`archiviato_distillato` | migliorati meno peggiorati almeno 4, lavori giusti non meno di prima | si propone di toglierla |
| Archivio | 8: `riassunto`-`archiviato` | migliorati meno peggiorati almeno 3, lavori giusti non meno di prima | si propone di toglierlo |
| Ragionamento intero anche dopo la richiesta | 8: `niente`-`intero` | migliorati meno peggiorati almeno 3, lavori giusti non meno di prima | resta com'è |

Sono indizi, non prove: con metà delle coppie pari, il caso supera la soglia della distillazione circa una volta su sette. Il peso sta sulla funzione: ciò che non mostra un vantaggio si propone di togliere, e decide Filfar.

**Limiti.** Con base `oggi` il modo `intero` cambia due cose insieme, il ragionamento della richiesta passata e quello del turno in corso. La soglia dei riassunti è quella di serie dell'app, più bassa di quella di Filfar (98.304), perché un turno solo non ci arriva. Non si misura l'archivio letto da un'altra conversazione nella stessa cartella.

## Comandi

```
python scripts/prova_funzioni.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --base BRACCIO --out CARTELLA --entro 11:30
python scripts/prova_funzioni.py --conferma CONFERMA --base BRACCIO --out CARTELLA --riepilogo
```

## Esiti

Prova finita il 30 dicembre 2026 alle 12:51, con base `oggi`: 48 turni validi su 48, nessun guasto del server. **Nessuna delle tre funzioni raggiunge il suo criterio.**

| Funzione | Coppie | Meglio | Peggio | Pari | Lavori giusti | Tempo mediano | Criterio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Distillazione | 16 | 6 | 3 | 7 | da 5 a 6 | +49% | non passa: serviva +4, ha +3 |
| Archivio | 8 | 1 | 3 | 4 | da 3 a 2 | +18% | non passa: serviva +3, ha -2 |
| Ragionamento intero | 8 | 3 | 3 | 2 | da 3 a 1 | -17% | non passa: serviva +3, ha 0 |

Casi nascosti falliti dopo la seconda richiesta. L'asterisco segna i turni fermati dal limite di tempo.

| Lavoro | Casi | Prima | `niente` | `distillato` | `intero` | `riassunto` | `archiviato` | `archiviato_distillato` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `lavori` | 36 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| `difetti` | 941 | 6 | 5 | 7 | 6 | 5 | 4 | 3 |
| `foglio` | 465 | 9 | 12 | 12 | 9 | 9 | 9 | 6 |
| `binari` | 2091 | 64 | 9 | 7 | 7 | 7 | 9 | 9 |
| `formati` | 1619 | 4 | 0 | 2* | 4 | 0* | 3 | 3 |
| `regex` | 1647 | 58 | 58 | 61* | 1 | 1 | 58* | 1 |
| `cassa` | 1563 | 0 | 5 | 0 | 5 | 5 | 5 | 0 |
| `magazzino` | 420 | 0 | 0 | 0 | 46 | 0 | 0 | 0 |

### Distillazione: che cosa si perde

Dai ragionamenti sono usciti 61 fatti utili, scritti prima di aprire gli estratti. Di questi, 36 si leggono comunque altrove: nei messaggi, nelle note del piano, nei commenti del codice. Gli altri 25 stanno solo nel ragionamento, e gli estratti ne salvano 4.

Il motivo sta in come è fatta la funzione:

- legge al massimo 14.745 caratteri per punto, cioè il 19% del ragionamento di questi lavori;
- butta l'estratto intero se supera 800 token. In 6 punti su 25, i più pesanti (42% dei caratteri), l'estratto è vuoto. La causa è dedotta dal codice e dalla durata delle chiamate, non registrata;
- in `cassa` l'estratto del punto principale è una finta chiamata a uno strumento, senza un'informazione.

Le due coppie di `cassa` contano fra i sei miglioramenti, ma quell'estratto non poteva aiutare. Senza `cassa` il conto è 4 meglio e 3 peggio.

Neppure ridare tutto il ragionamento migliora le consegne (3 e 3). Un estratto fatto meglio avrebbe quindi poco da guadagnare. Il modo `intero` cambia però due cose insieme, come scritto nei limiti.

### Archivio

In tre lavori (`lavori`, `cassa`, `magazzino`) la conversazione non ha raggiunto la soglia in nessuno dei due modi, quindi l'archivio non è entrato in gioco. Negli altri cinque: 1 meglio, 3 peggio, 1 pari.

### Proposta

Togliere distillazione e archivio dal codice, e lasciare spento il ragionamento intero dopo la richiesta. Decide Filfar.

### Scostamenti dal protocollo

- Alle 11:30 il limite d'orario ha fermato la prova con 39 turni fatti. I tre lavori rimasti sono ripresi subito, con lo stesso codice. La decisione è stata presa prima di lanciare il riepilogo; erano visibili solo le prime righe della distillazione.
- I ragionamenti sono 1,4 milioni di caratteri e non sono stati letti per intero: quattro finestre da 3.000 caratteri per lavoro, scelte a caso. I fatti e il conto sono giudizio di un solo lettore.
- Il riepilogo si fermava su un carattere speciale nel registro degli eventi. Corretto dopo la prova; i dati non cambiano.
