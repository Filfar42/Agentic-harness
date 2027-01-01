# I watchdog, uno a uno

Protocollo del 31 dicembre 2026, scritto prima di qualunque corsa con Glimmer. Filfar ha chiesto di capire quali watchdog servono. Filfar ha approvato la prova con Glimmer, due giri, il 31 dicembre.

## Che cosa si sa senza Glimmer

Dati: 157 turni di prova (conferma, funzioni, riassunto, coppia) e le 26 conversazioni di Filfar del 6-21 dicembre (91 richieste). Per gli interventi a fine lavoro si è preso il modulo prima e dopo, e lo si è passato ai casi nascosti dei giudici.

| Watchdog | Quante volte | Effetto sui casi nascosti | Decisione |
| --- | --- | --- | --- |
| Verifica rossa | 31 interventi su cui c'è un prima e un dopo | 24 volte il modulo non cambia, 7 cambia con lo stesso esito. Mediana 0,9 minuti | Resta: lascia i test verdi (14 turni su 23), ma non corregge il codice |
| Funzioni mai provate | 8 da solo | 1 grande miglioramento (`foglio`, da 152 a 14 casi falliti), 7 pari. Mediana 0,6 minuti | Resta |
| Test indeboliti | 7 | Il modulo non cambia mai. Sempre su test di Glimmer | Resta: protegge i test di chi usa l'app |
| Verifica superata | 1 | Pari | Resta, troppo raro per giudicarlo |
| Guardia di sintassi | 3 rifiuti e 13 avvisi nei 157 turni | Il passo dopo il rifiuto è sempre una modifica giusta | Resta |
| Risposta troncata, attesa dei comandi | rari | Senza, il turno finirebbe a metà | Restano |
| Canale, piano aperto, chiusura per stallo | 0 nelle prove | Non misurabile | Restano, non costano niente |
| Rilettura | 51 interventi nelle prove, 37 nelle conversazioni | **Non si vede dai dati**: arriva a metà lavoro | Prova con Glimmer |
| Stallo, cambio di strada | 8 nelle prove, 27 nelle conversazioni | Non si vede dai dati | Resta: solo 4 punti di ripartenza, non bastano per decidere |

Nel profilo usato da Filfar erano già spenti l'avviso sul ragionamento lungo, la spinta a usare gli strumenti, l'avviso «senza prova» e le note su piano e delega.

**Difetto trovato e corretto su questo ramo.** L'elenco dei test scritti da Glimmer ripartiva vuoto a ogni richiesta. Dalla seconda richiesta di una chat la guardia li trattava come test dell'utente: 56 rifiuti in 19 seconde richieste su 72.

**Buco trovato il 31 dicembre: il passo annunciato e non fatto.** In un turno Glimmer ha chiuso con «Ora implemento `motore.py`.» senza chiamare strumenti, e l'harness lo ha segnato completato: nessuna riga scritta, 1.646 casi falliti su 1.647. La rete che copre questo caso (`spinta`) è spenta nel profilo capace, e la frase non era comunque nel suo elenco. È successo 1 volta su 275 turni di prova e mai nelle 81 richieste vere di dicembre. La rete nuova `annuncio` vale in tutti e due i profili: guarda solo l'ultima frase e scatta una volta. Riletta su tutte quelle chiusure, riconosce quel caso e non dà falsi allarmi.

## Che cosa si prova

L'avviso di rilettura dice a Glimmer che sta rileggendo righe che ha già davanti. Turni interi con e senza direbbero poco, perché l'avviso scatta in pochi turni e il resto è rumore. Si riparte invece da **16 turni già registrati, subito dopo il primo avviso**, con due corse gemelle:

| Corsa | Che cosa trova Glimmer |
| --- | --- |
| `con` | La conversazione di allora, avviso compreso |
| `senza` | La stessa conversazione senza l'avviso, e nessun altro avviso di rilettura o di ripetizione fino alla fine |

I punti li sceglie una regola: il primo avviso di ogni turno fatto con l'harness di oggi. Fuori harness leggero, archivio a 32k, ragionamento intero e revisore Mistral. Due giri, 64 corse. Il codice è quello di questo ramo per tutte e due: cambia una cosa sola, dentro `scripts/prova_watchdog.py`.

**Durata:** circa 5 ore, fra 4 e 7. I 16 turni registrati, dall'avviso alla fine, durano 70 minuti: per 4 fanno 4 ore e 40, più il ripristino. Tetto di 30 minuti a corsa. Basalt non si riavvia.

## Criterio

Su 32 coppie, l'avviso **si toglie** se valgono tutte e tre:

- senza avviso i casi peggiorati superano quelli migliorati al massimo di 2;
- i lavori giusti in tutto sono al massimo 1 in meno;
- il tempo totale non cresce più del 10%.

Altrimenti resta com'è. L'unione su `main` la decide Filfar.

## Limiti

- 16 punti vengono da 8 compiti: due giri dicono se c'è un effetto grande, non uno piccolo.
- Alla ripartenza i contatori del monitor e lo stato della verifica sono azzerati, uguali per tutte e due le corse. L'esito finale non si confronta con quello del turno registrato.
- I turni registrati avevano il difetto della guardia sui test, le corse nuove no, in tutti e due i modi.
- La prova va fatta con gli strumenti di `main` a `f13f3de`: con strumenti dai nomi nuovi la conversazione registrata non corrisponderebbe più.

## Controlli senza modello, 31 dicembre

Rifacendo le chiamate registrate, il modulo torna identico in 20 punti su 20 (16 di rilettura e 4 di stallo). Fatto fuori da Docker; sul portatile si ripete con Docker prima di cominciare, e un punto che non torna identico resta fuori. Le corse girano da cima a fondo contro un server finto, con un giudice finto, e le due conversazioni differiscono solo per l'avviso.

## Comandi

```
python scripts/prova_watchdog.py --dati GLIMMER-CAMPAGNA --image IMMAGINE --out CARTELLA --a-secco
python scripts/prova_watchdog.py --dati GLIMMER-CAMPAGNA --image IMMAGINE --out CARTELLA --api http://HOST:8090 --giri 2
python scripts/prova_watchdog.py --out CARTELLA --riepilogo
```

`--dati` si legge soltanto. Si può fermare e riprendere: una corsa finita non si rifà.

## Esiti, 1 gennaio 2027

Prova girata dalle 23:29 alle 6:20, codice `55b395c`. Controllo a secco con Docker: 16 punti su 16. 64 corse finite e valide, nessun guasto del server. Nessuna corsa `senza` ha ricevuto l'avviso.

| | Con avviso | Senza avviso |
| --- | --- | --- |
| Confronto sui casi nascosti (32 coppie) | 3 volte meglio | 7 volte meglio, 22 pari |
| Lavori giusti | 11 | 13 |
| Tempo totale | 201 minuti | 200 minuti |
| Tempo mediano | 331 secondi | 370 secondi |
| Token scritti in tutto | 1.317.037 | 1.300.169 |
| Chiamate di lettura | 111 | 159 |

Criterio: peggio meno meglio è -4 (massimo 2), due lavori giusti in più (minimo -1), tempo totale pari (massimo +10%). **Passa: l'avviso si toglie dal profilo capace.** Nel guidato resta, perché è pensato per modelli piccoli che qui non si sono provati.

L'avviso fa quello che dice: con lui Glimmer legge meno. Ma leggere di più non costa tempo in tutto e non peggiora il lavoro. Questi dati non dimostrano che toglierlo migliori: 7 contro 3 può essere caso, e le differenze più grandi vengono da due corse singole (`regex`, da 58 a 1 casi falliti senza avviso; `foglio`, da 9 a 39 senza avviso).
