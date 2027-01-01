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

Prova del 30 e 31 dicembre 2026, dalle 22:29 alle 2:44: 60 riletture, 37 correzioni, nessun errore del server.

> **Correzione del 1° gennaio 2027.** Il punto di partenza dei lavori `difetti` era sbagliato ([spiegazione](PROVA_DOPPIA_CONFERMA.md#un-errore-di-misura-trovato-e-corretto)). Con i valori giusti Mistral contro Glimmer fa 7 meglio e 6 peggio, quindi +1 e non +3, e contro la bozza 9 meglio e 3 peggio. I lavori giusti non cambiano e la decisione nemmeno. I numeri qui sotto sono quelli di allora.

**Mistral non entra come revisore.** Contro Glimmer migliora 8 lavori e ne peggiora 5: +3, ne servivano +5. Le altre due soglie sono rispettate.

| | Bozza | Glimmer rivede | Mistral rivede |
| --- | --- | --- | --- |
| Lavori giusti, su 30 | 10 | 13 | 14 |
| Migliorati / peggiorati rispetto alla bozza | | 7 / 0 | 10 / 1 |
| Bozze giuste rovinate, su 10 | | 0 | 0 |
| Rilettura e correzione, mediana | | 88 s | 256 s |
| Riletture non concluse | | 11 | 2 |

**Rilievi.** Tutti e 74 eseguiti sulla bozza, sulla consegna e sul riferimento prima di aprire la chiave con i nomi. E' falso anche un rilievo su cui il riferimento si comporta come la bozza. Chi verificava aveva gia' visto il riepilogo e due riletture di Mistral, quindi la prova alla cieca non e' perfetta.

| | Glimmer | Mistral |
| --- | --- | --- |
| Rilievi veri / falsi | 19 / 12 | 28 / 15 |
| Bozze sbagliate con almeno un rilievo vero, su 20 | 10 | 15 |
| Veri corretti da Glimmer | 19 | 26 |
| Falsi che hanno cambiato il codice | 8 | 14 |

- **Glimmer corregge quello che gli si segnala:** 45 difetti veri su 47. Gli altri due sono in `binari.oggi_senza_invito`, dove la correzione ha finito i 1.200 secondi.
- **Il revisore serve, chiunque sia.** Dalla stessa bozza Glimmer revisore migliora 7 lavori e non ne peggiora nessuno.
- **Un rilievo falso ha fatto danni una volta.** In `foglio.oggi` Mistral ha segnalato formule con 3.000 addizioni e 1.200 parentesi, che nemmeno il riferimento regge. Glimmer ha riscritto il calcolo e da allora `=1+1/0` da' `#VALORE!` invece di `#DIV/0!`: i casi falliti passano da 81 a 116.

**Dove nasce il vantaggio di Mistral.** In 5 degli 8 lavori in cui fa meglio, Glimmer non aveva concluso la rilettura, quindi non aveva segnalato niente. Delle sue 11 riletture non concluse, 8 erano su bozze sbagliate.

- In 9 ha finito i 10 passi. Nella maggior parte stava ancora correggendo le proprie prove, che erano sbagliate; in `difetti.leggero` aveva gia' scritto «due fallimenti confermati».
- In 2 ha detto «nessun rilievo» lasciando prove rosse, e l'harness non lo accetta.
- **Difetto dell'harness:** in 12 riletture di Glimmer e 7 di Mistral il revisore ha ricevuto un sollecito scritto per l'autore: «il comando e' fallito e non l'hai ancora sistemato». Il revisore non puo' sistemare il codice. In 3 delle 11 non concluse c'era questo sollecito, e in almeno 2 e' arrivato dopo che Glimmer aveva gia' dato la risposta.

**Prossimo passo proposto:** Glimmer revisore senza i solleciti per l'autore e con 20 passi invece di 10, sulle stesse 30 bozze. E' un'ipotesi: dare piu' passi potrebbe anche portare piu' rilievi falsi.
