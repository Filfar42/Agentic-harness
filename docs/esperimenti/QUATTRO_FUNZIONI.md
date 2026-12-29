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

Ancora nessuno.
