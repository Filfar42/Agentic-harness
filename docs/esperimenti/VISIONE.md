# La visione aiuta Glimmer? 24 compiti nuovi

Protocollo del 1° gennaio 2027, scritto prima di qualunque corsa. Lo ha chiesto Filfar dopo la prima prova (`TOOL_NUOVI.md`, parte Immagini): 8 riusciti su 8 contro 6, un compito sotto il criterio. Secondo Filfar la visione aiuta più di quanto sia emerso, e 8 compiti sono pochi per dirlo.

## Che cosa si confronta

Lo stesso codice, `main` con la PR 39, in due modi: **con** la visione, e **senza**, cioè come si comporta l'harness con un modello che non vede (niente schermate, `read_files` rifiuta le immagini). Nel modo senza, Glimmer può comunque leggere il codice delle pagine e decodificare i pixel con Python, come ha fatto nella prima prova.

24 compiti mai usati, un turno per modo, 48 turni:

- **12 immagini da leggere.** 6 domande (grafico a tre linee, mappa dei posti, programma lavori, manometri, etichetta storta, pianta di una casa) e 6 trascrizioni in un file (fattura, organigramma, barre, orario, modulo, connettore). Una domanda è riuscita se sono giuste tutte e due le risposte. Una trascrizione se il file è giusto per intero; non contano maiuscole, accenti e spazi.
- **12 pagine da correggere.** Un gestionale in 12 schermate, ognuna con un difetto che si vede a 1280x800: testi coperti, tagliati, fuori dalla finestra o dello stesso colore dello sfondo. Glimmer sa che qualcosa non si legge, non che cosa. Giudica un browser: ogni testo controllato deve essere quello di prima, intero, scoperto e staccato dallo sfondo.

L'ordine dei due modi si alterna e i due gruppi sono mescolati. Ogni turno ha un tetto di 10 minuti, come nella prima prova.

## Criteri

Si contano i compiti riusciti solo con la visione (migliorati) e quelli riusciti solo senza (peggiorati).

| Conto | Soglia | Se passa | Se non passa |
| --- | --- | --- | --- |
| Totale, 24 compiti | migliorati meno peggiorati almeno **+5** | La visione aiuta | Il vantaggio non è dimostrato nemmeno con più compiti |
| Solo pagine, 12 compiti | migliorati meno peggiorati almeno **+3** | La schermata aiuta a correggere | Da 0 a +2: non dimostrato. Sotto zero: la schermata fa danno, e si propone a Filfar di toglierla |

Il gruppo delle immagini si riporta a parte, senza soglia. Il conto sulle pagine serve perché il totale può passare solo grazie alle immagini, dove senza vista si parte svantaggiati. Tempi e numero di schermate si riportano, ma non decidono.

La visione è già su `main`: la prova non decide l'unione, dice se e dove serve davvero.

## Durata

Circa 2 ore, al massimo 3. Nella prima prova un'immagine senza visione ha preso in media 6 minuti e mezzo, una pagina meno di uno e mezzo.

## Limiti

- Un turno solo per compito e per modo: il caso pesa. +5 su 24 senza peggioramenti capita per caso circa 3 volte su 100, +3 su 12 circa 12 su 100.
- I disegni sono generati, puliti e con testi grandi, tranne l'etichetta. Foto e scansioni vere sono più difficili.
- Le pagine hanno 6-8 mila caratteri: se Glimmer le corregge tutte solo leggendo il codice, come le quattro della prima prova, il gruppo non può mostrare un vantaggio. Si riporta come tale.
- Un turno fermato dal tetto conta com'è al momento dello stop. Nel modo senza succede più spesso: si riporta quanti sono.

## Controlli fatti prima

Le 12 pagine guastate non passano il giudizio e le versioni giuste sì; i 12 difetti sono stati anche guardati a occhio. Le risposte alle immagini nascono dagli stessi dati dei disegni. `tests/test_prova_visione.py` ripete questi controlli.

## Comandi

```
python scripts/prova_visione/prova.py --api API --image IMMAGINE --out USCITA
python scripts/prova_visione/prova.py --out USCITA --esiti
```

Si può fermare e riprendere: i turni salvati non si rifanno. `USCITA/stato.json` dice a che punto è.

## Esiti

Corsa del 1° gennaio 2027, dalle 21:43 alle 23:17, codice `b052a25`. 48 turni validi su 48.

| | Con | Senza | Migliorati / peggiorati | Soglia | Tempo con / senza |
| --- | --- | --- | --- | --- | --- |
| Totale, 24 | 24 | 17 | 7 / 0 | +5: **passa** | 491 s / 5.096 s |
| Pagine, 12 | 12 | 12 | 0 / 0 | +3: **non dimostrato** | 239 s / 655 s |
| Immagini, 12 | 12 | 5 | 7 / 0 | nessuna | 253 s / 4.440 s |

**La visione aiuta**, e il vantaggio nei riusciti viene tutto dalle immagini da leggere. Senza, Glimmer prova a riconoscere le lettere dai pixel con Python: risponde a 5 domande su 6, ma sbaglia tutte e 6 le trascrizioni. Sei dei sette falliti sono stati fermati dal limite di 10 minuti: con più tempo qualcuno potrebbe riuscire, quindi +7 vale per questo limite. Il settimo (`connettore`) si è chiuso da solo dichiarando di aver verificato ogni carattere, con 12 nomi sbagliati su 12.

**Sulle pagine la schermata non fa correggere di più**, perché Glimmer le corregge tutte anche leggendo solo il codice. È il limite previsto: questi difetti non bastano a mostrare una differenza. Non fa danno, e i turni con la schermata durano in tutto poco più di un terzo. Glimmer l'ha usata in tutte e 12 le pagine. Il tempo non era un criterio. Nella prima prova la schermata aveva invece allungato i turni, per un difetto poi corretto.
