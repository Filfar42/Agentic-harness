# Riassunto del modello, scheda dell'harness o nessun taglio

Protocollo del 29 dicembre 2026, ore 23:44 circa, scritto prima di qualunque risultato. Filfar ha approvato alle 23:30 le due modifiche al riassunto e questa prova. Parte quando sono finite la conferma, la prova dei revisori e la terza prova, se la terza parte. L'esame da cui nasce è in `RIASSUNTO_CRONOLOGIA.md`.

## Domanda

Il riassunto scritto dal modello vede circa il 6% del testo che sostituisce e può trascinare errori. L'harness sa già da solo le richieste, i file scritti, gli esiti dei test e il piano con le note. Il riassunto aggiunge qualcosa?

## Come si prova

Si parte dalle consegne della conferma con la loro conversazione registrata. All'inizio di una seconda richiesta, la stessa della terza prova, la conversazione si taglia una volta sola, come se la soglia scattasse in quel momento. La coda che resta intera è identica nei due modi che tagliano.

| Modo | Che cosa prende il posto del tratto tolto |
| --- | --- |
| `modello` | Il riassunto di oggi, senza la ripetizione tolta sul ramo `claude/project-thread-u1usm7-riassunto` |
| `scheda` | I punti del piano con le loro note, scritti dall'harness senza chiamare il modello |
| `nessuno` | Niente: la conversazione resta intera |

Richieste dell'utente, file scritti ed esiti dei test ci sono in tutti e due i modi che tagliano. Dopo il taglio iniziale la soglia è 98.304. Archivio e distillazione sono spenti, perché li misura la terza prova.

- **Base:** lo stesso modo della conferma usato per la terza prova: quello che passa i criteri, altrimenti `oggi`.
- **Lavori:** gli 8 con la conversazione più lunga, fra quelli consegnati entro il tempo. Sceglie lo script.
- **Durata:** 24 turni, circa due ore.

## Misure

1. **Qualità:** quota di casi nascosti falliti dopo la seconda richiesta, a coppie sullo stesso lavoro.
2. **Costo:** tempo, passi, token, file riletti.
3. **Informazioni:** per ogni lavoro si scrivono fino a dieci fatti utili del tratto tolto **prima** di aprire riassunto e scheda, poi si contano in tutti e due. Serve a spiegare il risultato, non a decidere.

## Criteri

| Confronto, 8 coppie | Decisione |
| --- | --- |
| `scheda` contro `modello` | Se i migliorati non sono meno dei peggiorati, i lavori giusti non calano e il tempo mediano non cresce più del 20%, si propone la scheda al posto del riassunto. Altrimenti il riassunto resta |
| `nessuno` contro il migliore dei due | Se migliorati meno peggiorati è almeno 3 e i lavori giusti non calano, si propone di alzare ancora la soglia. Altrimenti resta 98.304 |

**Limiti.** Con otto coppie un pareggio non dimostra che le due strade siano uguali: dice che il riassunto non mostra un vantaggio che valga una chiamata al modello. Il taglio avviene prima di 98.304 token, perché un turno solo non ci arriva: si misura che cosa si perde nel taglio, non che cosa succede in una sessione di ore. La telemetria non conta la chiamata del riassunto iniziale, il tempo sì.

## Correzione al protocollo, 30 dicembre ore 19:20

Il turno `lavori.modello` non è partito: il riassunto era riuscito, ma l'elenco di vincoli e cose aperte era di 2.619 caratteri contro un tetto di 1.800, e senza archivio l'harness rinuncia al taglio. Nel taglio iniziale l'elenco ora resta intero. È la scelta più favorevole al riassunto. Gli altri sette turni `modello` erano sotto il tetto e non cambiano.

La correzione è scritta dopo aver visto gli altri 23 esiti e prima di rifare questo turno. Quel turno può cambiare la decisione fra scheda e riassunto: senza di lui la scheda ha 1 migliorato e 2 peggiorati su 7.

## Comandi

Serve il codice dei due rami insieme, `claude/project-thread-u1usm7-leggero` e `claude/project-thread-u1usm7-riassunto`.

```
python scripts/prova_funzioni.py --fasi riassunto --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --base BRACCIO --out CARTELLA
python scripts/prova_funzioni.py --fasi riassunto --conferma CONFERMA --base BRACCIO --out CARTELLA --riepilogo
```

## Esiti

30 dicembre 2026, dalle 12:52 alle 19:23. 24 turni validi, nessun guasto del server. Base `oggi`. La prova si è fermata fra le 16:05 e le 18:50 insieme alla sessione che l'aveva lanciata; il turno interrotto è stato rifatto da capo.

**Il riassunto resta e la soglia resta 98.304.** Nessuno dei due criteri è raggiunto.

| Confronto, 8 coppie | Migliorati | Peggiorati | Uguali | Lavori giusti | Tempo mediano | Esito |
| --- | --- | --- | --- | --- | --- | --- |
| `scheda` contro `modello` | 1 | 2 | 5 | 3 e 3 | +9% | I peggiorati sono più dei migliorati: non passa |
| `nessuno` contro `modello` | 2 | 2 | 4 | 3 e 3 | −17% | Serviva uno scarto di 3: non passa |

Casi nascosti falliti dopo la seconda richiesta:

| Lavoro | Casi | Prima | `modello` | `scheda` | `nessuno` |
| --- | --- | --- | --- | --- | --- |
| formati | 1.619 | 4 | 2 | 3 | 0 |
| regex | 1.647 | 58 | 58 | 1 | 58 |
| reti | 1.723 | 0 | 0 | 0 | 0 |
| binari | 2.091 | 64 | 7 | 7 | 62 |
| foglio | 465 | 9 | 9 | 9 | 6 |
| versioni | 4.766 | 0 | 0 | 0 | 0 |
| difetti | 941 | 6 | 3 | 5 | 3 |
| lavori | 36 | 1 | 0 | 0 | 8 |

`reti.modello` ha usato tutti i 1.200 secondi. Con la conversazione intera i token letti per turno crescono del 39%, ma il tempo cala perché il modello ne scrive di meno.

### Informazioni

Di 55 fatti utili del tratto tolto il riassunto ne conserva 33, la scheda 9.

| Lavoro | Fatti | Riassunto | Scheda |
| --- | --- | --- | --- |
| lavori | 2 | 2 | 0 |
| difetti | 5 | 4 | 1 |
| versioni | 4 | 4 | 0, Glimmer non aveva scritto un piano |
| foglio | 7 | 0, non è un riassunto | 0 |
| reti | 7 | 4 | 3 |
| binari | 10 | 7 | 2 |
| formati | 10 | 4 | 1 |
| regex | 10 | 8 | 2 |

Avere più informazioni non ha dato consegne migliori: la conversazione intera le ha tutte e pareggia con il riassunto. La seconda richiesta chiede di ricontrollare il lavoro, e il modello rilegge comunque il codice.

I fatti sono stati scritti prima di aprire riassunti e schede. Il conto di sette lavori è stato fatto prima di vedere gli esiti, quello di `lavori` dopo. Il taglio su cui sono stati scelti i fatti è ricalcolato con un prompt di sistema finto e può differire di qualche messaggio. Le note del piano, cioè il contenuto della scheda, erano già state lette: per la scheda il conto non è alla cieca. Scelta e conto dei fatti sono di un solo lettore.

### Difetti trovati

1. **Un riassunto che non lo è.** In `foglio.modello` Glimmer ha continuato il lavoro («Correggo i cinque difetti segnalati», seguito da percorso e righe di un file) e l'harness ha messo quel testo al posto di 52 messaggi. Nessun controllo guarda la forma della risposta.
2. **Senza archivio il taglio può non avvenire mai.** Se vincoli e cose aperte superano 1.800 caratteri e non c'è l'archivio, l'harness rinuncia. È successo in `lavori`. Conta per la proposta di togliere l'archivio: quel limite va cambiato insieme.
