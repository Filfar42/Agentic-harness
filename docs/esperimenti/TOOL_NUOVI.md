# I tool nuovi: immagini, web, un tool solo per leggere e uno per modificare

Protocollo del 30 dicembre 2026, scritto prima di qualunque corsa. Filfar ha chiesto di fare le modifiche su un ramo separato e di mettere in coda la prova. Parte quando è finita la coda della campagna Glimmer.

Ramo `claude/project-thread-2lbk78`, partito da `main` del 29 dicembre (`6dc7867`). Nessuna voce nelle impostazioni: si confrontano due copie del codice, `main` e il ramo.

| Commit | Che cosa cambia | Prova |
| --- | --- | --- |
| Immagini | Il modello apre le immagini del workspace e fotografa pagine e finestre | `immagini` |
| Web | `web_fetch` legge una pagina; `web_search` prova più motori | `web` |
| Un tool solo | Restano `read_files` ed `edit_files`; letture con i numeri di riga; maiuscole in `search_files` | `unione` |

## Prima di partire

`controllo` guarda senza chiamare il modello che ricerca, pagine, schermate e visione funzionino sulla macchina della prova. La ricerca non è mai stata provata dal vivo: nel container di sviluppo i motori sono bloccati. Una voce che non passa si corregge prima, oppure la sua parte non si corre.

## Le tre parti

**1. Un tool solo.** I 12 compiti della conferma (`HARNESS_LEGGERO.md`), turni interi, un turno per compito col codice del ramo. Si confrontano con i turni `oggi` della conferma, che non si rifanno. Circa 3 ore.

**2. Immagini.** 8 compiti brevi con e senza il ramo: 4 domande su un'immagine (grafico, ricevuta, schema, finestra di errore) e 4 pagine con un difetto che si vede guardandole. Le pagine le giudica un browser: ogni pezzo deve avere il testo di prima, stare nella finestra, non essere coperto e staccarsi dallo sfondo. 16 turni, 30-40 minuti stimati.

**3. Web.** 8 domande con risposta controllata il 29 dicembre, 4 con l'indirizzo e 4 da cercare, con e senza il ramo. 16 turni, circa 30 minuti stimati.

In tutto circa 4 ore. Nelle parti 2 e 3 ogni turno ha un tetto di 10 minuti.

## Criteri

| Parte | Passa se |
| --- | --- |
| Un tool solo | Migliorati meno peggiorati almeno −2 su 12, i lavori giusti calano al massimo di uno, tempo mediano al massimo +10%, e la quota di letture e modifiche rifiutate non cresce |
| Immagini | Almeno 6 riusciti su 8 e almeno 3 più di `main` |
| Web | Almeno 6 riuscite su 8 e almeno 2 più di `main` |

Ogni parte si decide da sola. Se «un tool solo» non passa, si tengono le altre due e si guardano i turni peggiorati prima di riprovare. L'unione su `main` la decide Filfar.

## Limiti

- «Un tool solo» cerca danni, non un guadagno: con 12 coppie un effetto piccolo non si vede. I turni di confronto sono di un'altra notte, con lo stesso modello e la stessa versione di Basalt: se una delle due cambia, vanno rifatti.
- In quella parte gira il ramo intero, ma i compiti non hanno immagini e la rete è spenta.
- `main` non può vedere le immagini: la parte 2 misura se Glimmer usa bene la vista, non chi è più bravo.
- Le risposte del web potrebbero essere note al modello. Vale per tutti e due i bracci, quindi può solo nascondere un vantaggio.

## Comandi

`LEGGERO` è un checkout del ramo `claude/project-thread-u1usm7-leggero`, `MAIN` uno di `6dc7867`, `TOOL` questo ramo.

```
python TOOL/scripts/prova_tool.py controllo --api API
python LEGGERO/scripts/prova_campagna.py conferma --bracci oggi --repo TOOL --api API --image IMMAGINE --out USCITA/unione
python TOOL/scripts/prova_tool.py unione --vecchi CARTELLA_CONFERMA --out USCITA/unione
python TOOL/scripts/prova_tool.py immagini --vecchio MAIN --api API --image IMMAGINE --out USCITA/immagini
python TOOL/scripts/prova_tool.py web --vecchio MAIN --api API --image IMMAGINE --out USCITA/web
```

Ogni parte si può fermare e riprendere.

## Esiti

Ancora nessuno.
