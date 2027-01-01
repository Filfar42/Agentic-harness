# I tool nuovi: immagini, web, un tool solo per leggere e uno per modificare

Protocollo del 30 dicembre 2026, scritto prima di qualunque corsa. Rivisto lo stesso giorno, sempre prima di partire: turni di controllo e soglia sul tempo. Filfar ha chiesto di fare le modifiche su un ramo separato e di mettere in coda la prova. Parte quando è finita la coda della campagna Glimmer.

Ramo `claude/project-thread-2lbk78`, partito da `main` del 29 dicembre (`6dc7867`). Nessuna voce nelle impostazioni: si confrontano due copie del codice, `main` e il ramo.

| Commit | Che cosa cambia | Prova |
| --- | --- | --- |
| Immagini | Il modello apre le immagini del workspace e fotografa pagine e finestre | `immagini` |
| Web | `web_fetch` legge una pagina; `web_search` prova più motori | `web` |
| Un tool solo | Restano `read_files` ed `edit_files`; letture con i numeri di riga; maiuscole in `search_files` | `unione` |

## Prima di partire

`controllo` guarda senza chiamare il modello che ricerca, pagine, schermate e visione funzionino sulla macchina della prova. La ricerca non è mai stata provata dal vivo: nel container di sviluppo i motori sono bloccati. Una voce che non passa si corregge prima, oppure la sua parte non si corre.

`impronta` ricalcola, sempre senza modello, l'impronta di impostazioni, prompt e strumenti di un turno `oggi`. Deve cominciare con `f81cbe02a230aa70`, come i turni della conferma. Se è diversa sono cambiate le impostazioni salvate nell'app, e non si parte.

30 dicembre, sera: tutto passa tranne la visione, perché Basalt era avviato senza `--vision`. Le parti web e «un tool solo» partono subito (`tutto --salta immagini`), sul server configurato come nella conferma. Le immagini si corrono dopo, a server riavviato.

## Le tre parti

**1. Un tool solo.** I 12 compiti della conferma (`HARNESS_LEGGERO.md`), turni interi, un turno per compito col codice del ramo. Si confrontano con i turni `oggi` della conferma. Circa 3 ore.

Quei turni sono di molte ore prima, uno solo per compito, e lo stesso compito può durare da 8 a 47 minuti. Perciò sei turni `oggi` si rifanno mescolati ai nuovi, un'ora e mezza in più: `foglio`, `difetti`, `permessi`, `reti`, `formati`, `agenda` (uno sì e uno no, nell'ordine della conferma). Il confronto con la conferma regge se in questi sei il tempo mediano sta fra 0,75 e 1,33 volte quello di allora e migliorati meno peggiorati sta fra −2 e +2. Se non regge si rifanno anche gli altri sei, un'altra ora e mezza, e si confronta solo con i turni rifatti.

**2. Immagini.** 8 compiti brevi con e senza il ramo: 4 domande su un'immagine (grafico, ricevuta, schema, finestra di errore) e 4 pagine con un difetto che si vede guardandole. Le pagine le giudica un browser: ogni pezzo deve avere il testo di prima, stare nella finestra, non essere coperto e staccarsi dallo sfondo. 16 turni, 30-40 minuti stimati.

**3. Web.** 8 domande con risposta controllata il 29 dicembre, 4 con l'indirizzo e 4 da cercare, con e senza il ramo. 16 turni, circa 30 minuti stimati.

In tutto circa 5 ore e mezza, 7 se il controllo non regge. Nelle parti 2 e 3 ogni turno ha un tetto di 10 minuti.

## Criteri

| Parte | Passa se |
| --- | --- |
| Un tool solo | Migliorati meno peggiorati almeno −2 su 12, i lavori giusti calano al massimo di uno, tempo mediano al massimo +25%, e la quota di letture e modifiche rifiutate non cresce |
| Immagini | Almeno 6 riusciti su 8 e almeno 3 più di `main` |
| Web | Almeno 6 riuscite su 8 e almeno 2 più di `main` |

Ogni parte si decide da sola. Se «un tool solo» non passa, si tengono le altre due e si guardano i turni peggiorati prima di riprovare. L'unione su `main` la decide Filfar.

## Limiti

- «Un tool solo» cerca danni, non un guadagno: con 12 coppie un effetto piccolo non si vede. Il tempo di un turno varia molto da solo: la soglia del 25% ferma un rallentamento grosso, non uno piccolo. Se cambiano modello o versione di Basalt, i turni `oggi` vanno rifatti tutti.
- In quella parte gira il ramo intero, ma i compiti non hanno immagini e la rete è spenta.
- `main` non può vedere le immagini: la parte 2 misura se Glimmer usa bene la vista, non chi è più bravo.
- Le risposte del web potrebbero essere note al modello. Vale per tutti e due i bracci, quindi può solo nascondere un vantaggio.

## Comandi

`LEGGERO` è un checkout di `d98142f` (ramo `claude/project-thread-u1usm7-leggero`), il codice della conferma, `MAIN` uno di `6dc7867`, `TOOL` questo ramo.

```
python TOOL/scripts/prova_tool.py controllo --api API
python TOOL/scripts/prova_tool.py impronta --vecchio LEGGERO --api API --image IMMAGINE
# tutto in fila (prima immagini e web, che sono brevi, poi i turni interi): e' il comando usato per la corsa
python TOOL/scripts/prova_tool.py tutto --vecchio MAIN --leggero LEGGERO --vecchi CARTELLA_CONFERMA --api API --image IMMAGINE --out USCITA
# gli stessi passi uno alla volta: per ogni compito, in ordine; la seconda riga solo per i sei di controllo, e prima dell'altra una volta su due
python LEGGERO/scripts/prova_campagna.py conferma --bracci oggi --repo TOOL --solo 1_COMPITO --api API --image IMMAGINE --out USCITA/unione
python LEGGERO/scripts/prova_campagna.py conferma --bracci oggi --solo 1_COMPITO --api API --image IMMAGINE --out USCITA/rifatti
python TOOL/scripts/prova_tool.py unione --vecchi CARTELLA_CONFERMA --out USCITA/rifatti
python TOOL/scripts/prova_tool.py unione --vecchi CARTELLA_CONFERMA --out USCITA/unione
python TOOL/scripts/prova_tool.py immagini --vecchio MAIN --api API --image IMMAGINE --out USCITA/immagini
python TOOL/scripts/prova_tool.py web --vecchio MAIN --api API --image IMMAGINE --out USCITA/web
```

Ogni parte si può fermare e riprendere.

## Esiti

Corsa del 30 dicembre, dalle 19:29 alle 22:26, tutti i 34 turni chiusi da soli.

**Web: passa.** Ramo 8 su 8, `main` 0 su 8. DuckDuckGo ha rifiutato tutte le 14 ricerche di `main`, che non ha un tool per aprire le pagine: il confronto dice che quella ricerca oggi non funziona, non quanto varrebbe funzionando. Anche nel ramo `web_search` è fallito 3 volte su 8; `web_fetch` 1 su 17.

**Un tool solo: passa.** Il controllo regge (6 turni di oggi rifatti: 2 migliorati, 1 peggiorato, tempo 0,93).

| Confronto | Meglio / peggio / pari | Giusti | Tempo mediano | Letture e modifiche rifiutate |
| --- | --- | --- | --- | --- |
| Ramo contro conferma, 12 | 4 / 1 / 7 | 6 → 8 | 0,88 | 3 su 144 → 2 su 144 |
| Ramo contro turni rifatti, 6 | 1 / 2 / 3 | 4 → 4 | 1,02 | 0 su 33 → 2 su 75 |

Non fa danni visibili; un guadagno non è dimostrato. Il codice di oggi, rifatto, su `formati` è passato dallo 0,2% al 14,5% di casi falliti. `foglio` è l'unico compito peggiorato in entrambi i confronti (8,6% di casi falliti contro 1,9% e 1,5%). L'errore è nella prima stesura, scritta dopo una sola lettura, intera: una svista nel riconoscere i cicli attraverso gli intervalli spiega 33 dei 40 casi falliti. I tool non c'entrano. Nei 12 turni nessun file contiene numeri di riga copiati.

Dai turni è uscito un difetto che c'era già: una modifica con testo vecchio e nuovo uguali rispondeva «ok». Corretto dopo la corsa.

**Immagini: non passa, per un compito.** Corsa del 1° gennaio 2027, 17:27-18:00, Basalt con `vision` `dynamic`. Il ramo aveva incorporato `main` `f635f92` (PR 32-38) e si confronta con quello.

| | `main` | Ramo |
| --- | --- | --- |
| 4 immagini da leggere | 2, 1.558 s in tutto | 4, 10 s in tutto |
| 4 pagine da correggere | 4, 71 s in tutto | 4, 269 s in tutto |
| Totale | 6 su 8 | 8 su 8 |

Il ramo supera i 6 su 8, ma il vantaggio è di 2 compiti e ne servivano 3. Sulle immagini `main` decodifica i pixel con Python, e in due casi si ferma al limite di 10 minuti. Le quattro pagine si correggono anche solo leggendo il codice: lì la schermata non ha aiutato e ha allungato i turni.

210 dei 269 secondi vengono da `iscrizione`, per un difetto della schermata: la pagina riceveva una finestra più alta di quella chiesta, e ciò che è ancorato in fondo finiva nella parte tagliata. Glimmer non vedeva né il problema né la sua correzione. Corretto dopo la corsa, insieme alla larghezza: sotto i 500 pixel, per esempio a 390 per un telefono, la pagina era disegnata larga 500 e tagliata a destra. Con Glimmer la correzione non è stata riprovata.
