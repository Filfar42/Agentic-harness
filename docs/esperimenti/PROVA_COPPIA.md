# Glimmer scrive, Mistral rivede

Protocollo del 30 dicembre 2026, ore 9:40, scritto prima di qualunque rilettura o correzione di questa prova. Filfar ha approvato la prova il 30 dicembre alle 9:26. Gira dopo quella sui tool, quando PC91 è libero.

## La domanda

La prova 5 ([CAMPAGNA_GLIMMER.md](CAMPAGNA_GLIMMER.md), ramo `claude/project-thread-u1usm7`) ha detto che Mistral trova un difetto vero in 11 lavori sbagliati su 14, contro gli 8 di Glimmer a livello alto, ma che 13 segnalazioni su 30 sono false. Trovare non basta: **Glimmer corregge quello che Mistral segnala, senza rovinare i lavori giusti?**

## Che cosa si prova

A Filfar erano stati detti 24 turni interi, circa tre ore e mezza. Il disegno è cambiato e il tempo resta sotto quello approvato. Nella conferma due turni dello stesso compito partivano da bozze diverse, e quella differenza copriva tutto il resto. Qui la bozza è la stessa per tutti e due i revisori.

Ogni turno della conferma ha un punto preciso in cui l'harness ha chiamato il revisore. Si riparte da lì:

1. **Bozza:** si rifanno le chiamate registrate e si ottiene la cartella di allora. Il modulo deve essere identico alla copia salvata in quel momento. Se non lo è, si rimette quella copia e lo si scrive negli esiti.
2. **Rilettura:** il revisore dell'harness, com'è oggi, legge la stessa bozza due volte: con Glimmer e con Mistral. Prompt, passi, tool e livello di ragionamento sono quelli dell'harness. Mistral ha i valori della sua scheda, come nella prova 5.
3. **Correzione:** Glimmer riprende la sua conversazione con i rilievi in fondo, con le parole dell'harness. Se il revisore non segnala niente, vale la bozza, come nell'app.

| Modo | Chi rivede | Chi corregge |
| --- | --- | --- |
| `glimmer` | Glimmer, come oggi | Glimmer |
| `mistral` | Mistral | Glimmer |

- **Bozze:** 30, scelte dallo script fra le 48 della conferma. Si giudicano tutte con i casi nascosti, poi si prendono le prime 20 sbagliate e le prime 10 giuste, nell'ordine dei modi (`oggi`, `oggi_senza_invito`, `leggero`, `leggero_senza_invito`) e dei compiti della conferma.
- **Uguale per tutti:** la correzione gira con l'harness di oggi, qualunque sia il modo in cui è nata la bozza. Il sollecito sui test mancanti, che a volte arriva insieme ai rilievi, si toglie in tutti e due i modi.
- **Durata:** circa 3 ore. Prima tutte le riletture di Mistral, poi Glimmer fino alla fine, quindi un solo cambio di modello.

## Misure

1. **Qualità:** quota di casi nascosti falliti, a coppie sulla stessa bozza.
2. **Lavori giusti rovinati:** bozze giuste che dopo la correzione falliscono almeno un caso.
3. **Rilievi corretti:** ogni rilievo si esegue sulla bozza e sul riferimento senza sapere di chi è, come nella prova 5. Poi si guarda se nella consegna il difetto vero c'è ancora e se quello falso ha cambiato il codice.
4. **Costo:** tempo di rilettura e correzione. Nell'uso vero Mistral costa in più due cambi di modello a turno, circa 24 secondi.

## Criteri

| Esito | Quando |
| --- | --- |
| **Si propone Mistral come revisore** | contro `glimmer`: migliorati meno peggiorati almeno 5 su 30, lavori giusti alla fine non meno, e al massimo una bozza giusta rovinata |
| **Mistral non entra** | tutto il resto |

È un indizio, non una prova: con metà delle coppie pari, il caso supera la soglia circa una volta su sette. Il tempo non decide da solo, ma si dice accanto all'esito. Decide Filfar.

**Bozze pronte (30/12/2026, ore 10:09).** Le 30 bozze sono ricostruite, senza modelli: il modulo consegnato è identico a quello registrato in tutte e 30 e nessuna chiamata manca. In `1-1_versioni.oggi` Glimmer non aveva scritto un piano, quindi il revisore non riceve un «fatto quando», come nel turno originale.

**Limiti.** Le bozze vengono da 12 compiti, quindi più bozze dello stesso compito si somigliano. Come sono finite le stesse bozze nella conferma, con Glimmer revisore, si sa già: per questo anche le sue riletture si rifanno da capo, nelle stesse condizioni di quelle di Mistral. Chi riprende la conversazione trova la cache vuota, uguale nei due modi.

## Comandi

```
python scripts/prova_coppia.py --image IMMAGINE --conferma CONFERMA --out CARTELLA --fino bozza
python scripts/prova_coppia.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --out CARTELLA
python scripts/prova_coppia.py --conferma CONFERMA --out CARTELLA --riepilogo
```

I primi due passaggi, scelta e bozza, non usano nessun modello.

## Esiti

Ancora nessuno.
