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

Ancora nessuno.
