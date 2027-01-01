# Due riletture di Glimmer al posto di una

Protocollo del 1° gennaio 2027, ore 12:30, scritto prima di qualunque correzione di questa prova. Filfar ha approvato la prova il 1° gennaio alle 12:27. Gira quando PC91 è libero dalla prova della memoria. Poi tocca alla prova sulle immagini.

## La domanda

Nella [prova a 20 passi](PROVA_REVISORE20.md) si è visto che lo stesso revisore, sulla stessa bozza, trova ogni volta difetti diversi. Una rilettura segnala un difetto vero in 10-13 bozze sbagliate su 20, due riletture sommate in 15-17, con circa il doppio delle segnalazioni false. **Se Glimmer corregge con le segnalazioni di due riletture invece che di una, i lavori finiti sono migliori?**

## Che cosa si prova

| Modo | Segnalazioni che arrivano a Glimmer |
| --- | --- |
| `prima` | la rilettura della prova della coppia (30 dicembre) |
| `seconda` | la rilettura `oggi.1` della prova a 20 passi (31 dicembre) |
| `due` | tutte e due, una dopo l'altra, in una correzione sola |

- **Bozze:** le stesse 30, 20 sbagliate e 10 giuste. Nessuna rilettura nuova: `prima` e `seconda` vengono dallo stesso revisore di oggi, 10 passi e stessi solleciti.
- **Correzioni nuove:** 22, cioè 14 per `seconda` e 8 per `due`. Quelle di `prima` ci sono già.
- **Quando una sola rilettura ha segnalato qualcosa**, `due` riceve lo stesso testo di quella, quindi vale la sua correzione e non si rifà. Succede in 13 bozze. In 9 nessuna delle due ha segnalato niente e vale la bozza.
- **Prove del revisore:** i due usano gli stessi nomi di file. In `due` quelle della seconda rilettura prendono un altro nome, anche nel testo delle segnalazioni. I doppioni restano, come succederebbe nell'harness.
- **Codice:** quello congelato della prova della coppia, così le correzioni nuove e quelle già fatte si possono confrontare.
- **Durata:** circa un'ora e mezza, al massimo 2 ore.

## Misure

1. **Qualità:** casi nascosti falliti, a coppie sulla stessa bozza, `due` contro `prima` e `due` contro `seconda`. Il saldo è la media dei due «migliorati meno peggiorati».
2. **Lavori giusti alla fine**, e bozze giuste rovinate.
3. **Segnalazioni false che hanno cambiato il codice** in `due`, e se hanno fatto danni.
4. **Tempo** di riletture e correzione.

## Criteri

| Esito | Quando |
| --- | --- |
| **Si propone a Filfar** | il saldo è almeno +4 su 30, i lavori giusti alla fine sono almeno uno in più della media di `prima` e `seconda`, e al massimo una bozza giusta rovinata |
| **Non entra** | tutto il resto |

Il tempo non decide da solo, ma si dice accanto all'esito: una rilettura in più costa circa un minuto a turno, più le correzioni in più. Decide Filfar.

**Che cosa si sa già.** I risultati di `prima`: 13 lavori giusti, 7 bozze migliorate, nessuna peggiorata. Quindi nelle 7 bozze in cui ha segnalato solo la prima rilettura, `due` fa meglio di `seconda` 3 volte e peggio nessuna. Il resto non si conosce.

**Limiti.** I tre modi condividono una parte delle correzioni, quindi i due confronti non sono indipendenti. Le 30 bozze vengono da 12 compiti e sono le stesse su cui è nata l'idea: un esito buono va confermato su lavori nuovi prima di prenderlo per certo. `prima` è stata la più debole delle tre riletture di oggi (10 bozze su 20), per questo il confronto si fa anche con `seconda`.

**Giro a vuoto (01/01/2027, ore 12:30).** Quattro bozze con un server finto, senza Glimmer: le segnalazioni sommate arrivano nella nota dell'harness con i nomi giusti, le prove sono nella cartella, e il riepilogo riusa le correzioni già fatte.

## Comandi

```
python scripts/prova_due_riletture.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --coppia COPPIA --revisore20 REVISORE20 --out CARTELLA
python scripts/prova_due_riletture.py --conferma CONFERMA --coppia COPPIA --revisore20 REVISORE20 --out CARTELLA --riepilogo
```

Una corsa salvata non si rifà: rilanciare il comando riprende da dove era.

## Esiti

> **Aggiornamento del 1° gennaio 2027, sera.** La [conferma su 18 bozze nuove](PROVA_DOPPIA_CONFERMA.md) non ha ripetuto il guadagno: la doppia lettura non entra. Lì è spiegato anche un errore di misura sui lavori `difetti`, che qui non cambia nessun conto.

Prova del 1° gennaio 2027, dalle 13:20 alle 14:23: 22 correzioni valide su 22, nessun errore del server.

**`due` raggiunge il criterio, ma esattamente sul limite.** Saldo +4,0 (ne serviva 4), 14 lavori giusti contro 13 (ne serviva uno in più), una bozza giusta rovinata (una era il massimo). Un solo lavoro finito diversamente avrebbe cambiato l'esito, quindi è un indizio e non una prova.

| | Lavori giusti su 30 | Meglio della bozza | Peggio della bozza | Giusti rovinati | Rilettura e correzione, mediana e media |
| --- | --- | --- | --- | --- | --- |
| bozza | 10 | | | | |
| `prima` | 13 | 7 | 0 | 0 | 88 s, 169 s |
| `seconda` | 13 | 9 | 1 | 1 | 86 s, 132 s |
| `due` | 14 | 13 | 2 | 1 | 165 s, 267 s |

| Confronto | Meglio | Peggio | Pari |
| --- | --- | --- | --- |
| `due` contro `prima` | 6 | 2 | 22 |
| `due` contro `seconda` | 5 | 1 | 24 |

- **I due peggioramenti.** In `reti.oggi`, che era giusto, una segnalazione falsa ha fatto cambiare `sottoreti` su un indirizzo singolo. In `regex.leggero` una segnalazione vera ma marginale (`a{1000001}`) ha portato Glimmer a riscrivere le ripetizioni del motore, e si è rotto un caso semplice, `x{,2}y`.
- **Segnalazioni false in `due`:** 19, e 15 hanno cambiato il codice. Una sola ha fatto fallire un caso nascosto, quella di `reti.oggi`.

**Osservazione fatta dopo: il guadagno viene solo dai lavori in cui una delle due riletture non ha segnalato niente.** Negli 8 in cui hanno segnalato tutte e due, sommare non aiuta: contro `prima` un lavoro migliora e uno peggiora, contro `seconda` ne migliorano due e ne peggiora uno. Con le stesse corse si può calcolare un modo più economico, in cui la seconda rilettura parte solo se la prima non ha segnalato niente:

| Ordine delle riletture | Saldo contro una sola | Lavori giusti | Giusti rovinati | Seconda rilettura fatta | Tempo, media |
| --- | --- | --- | --- | --- | --- |
| `prima`, poi `seconda` se serve | +4 | 14 | 1 | 15 volte su 30 | 246 s |
| `seconda`, poi `prima` se serve | +3 | 14 | 1 | 16 volte su 30 | 209 s |

Dà quasi lo stesso risultato con metà delle riletture in più. È stato visto dopo, sugli stessi dati, quindi va confermato anche questo.

**Prossimo passo proposto.** Della stessa serie restano 18 bozze mai usate nelle prove sul revisore, 9 sbagliate e 9 giuste. Due riletture nuove e le correzioni bastano per confrontare una rilettura, due sempre, e la seconda solo se serve. Circa 2 ore di Glimmer. Il criterio si scrive prima di partire. Fino ad allora il revisore resta com'è.

Controlli: `glimmer-campagna/due/` e `glimmer-campagna/analisi/revisore20/due.py`.
