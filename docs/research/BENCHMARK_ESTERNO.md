# Qwen su sei bug esterni con regole congelate

> Archivio. Il codice misurato qui e gli script per rifare le prove sono usciti da `main` il 29/12/2026: si trovano nel commit `2a92353`.

## Conclusione

Su 36 turni Qwen ha risolto 11 prove su 12 sia senza controprove sia con proprietà, e 9 su 12 con sonde libere. **Nessuna delle cinque patch incomplete è stata sottoposta a una controprova durante il turno.** Non c'è evidenza che le sonde abbiano peggiorato il risultato o che le proprietà lo abbiano migliorato. Tre patch incomplete passavano il test visibile, due fallivano già quel test.

Terrei la modalità senza controprove come riferimento per il confronto a 8 bit. Per valutare una futura modifica dell'harness misurerei prima la quota di patch incomplete su cui produce un test utilizzabile e poi la quota di difetti rilevati. Servirebbe un nuovo insieme di bug mai usati nello sviluppo.

## Turni reali, NVFP4

| Modalità | Risolte | Visibili superati | Riservati superati | Secondi medi / mediana | Token medi | Passi medi | Falsi positivi / segnalazioni |
|---|---:|---:|---:|---:|---:|---:|---:|
| E · Nessuna | 11/12 | 12/12 | 59/60 | 13,71 / 13,12 | 76.358 | 7,17 | disattivate |
| F · Libere | 9/12 | 11/12 | 56/60 | 12,91 / 11,09 | 72.710 | 7,00 | 0 / 0 |
| G · Proprietà | 11/12 | 11/12 | 58/60 | 17,68 / 15,27 | 79.460 | 7,33 | 0 / 0 |

| Modalità | Secondi totali | Token totali | Di cui output | Passi totali | Fine normale / limite / domanda |
|---|---:|---:|---:|---:|---:|
| E | 164,52 | 916.298 | 36.897 | 86 | 8 / 4 / 0 |
| F | 154,92 | 872.519 | 31.789 | 84 | 8 / 3 / 1 |
| G | 212,18 | 953.519 | 49.232 | 88 | 9 / 3 / 0 |

G ha impiegato 47,66 secondi in più di E sull'intero gruppo. Solo 0,11 secondi sono stati misurati direttamente nelle controprove G. Il modello ha generato 12.335 token di output in più. La differenza fra i tempi dei turni non è una stima del costo del generatore.

Il punteggio richiede tutti e sei i test verdi e gli altri file forniti invariati. Il controllo finale viene da una copia pulita in cui è trapiantato il solo modulo consegnato. La colonna dei passi conta le iterazioni del ciclo agente. I token comprendono input e output di tutte le chiamate, inclusi i prefissi riutilizzati e le eventuali generazioni di servizio. Il tempo include modello e strumenti del turno, esclude preparazione della copia, verifica del modello, arresto finale della sandbox e valutazione riservata.

[CSV dei turni](external/q4/turni.csv) · [Aggregati per bug](external/q4/aggregati.json) · [Configurazione](external/q4/config.json) · [Attivazione e segnalazioni](external/q4/segnalazioni.json)

### Qualità per repository

| Repository | E | F | G |
|---|---:|---:|---:|
| python-dotenv | 2/2 | 1/2 | 2/2 |
| packaging | 1/2 | 1/2 | 1/2 |
| boltons | 2/2 | 2/2 | 2/2 |
| more-itertools | 2/2 | 2/2 | 2/2 |
| humanize | 2/2 | 2/2 | 2/2 |
| CPython | 2/2 | 1/2 | 2/2 |

- In [python-dotenv](external/q4/1_dotenv_F.diff) F trattava come commento anche il valore letterale `#blue` in `RAW=#blue`.
- Nella seconda replica di packaging, [E](external/q4/2_pack_E.diff) e [F](external/q4/2_pack_F.diff) scartavano spazi Unicode validi attorno alla versione. [G](external/q4/2_pack_G.json) falliva il test visibile e due controlli Unicode riservati. Tutti e tre hanno esaurito i dieci passi.
- In [CPython](external/q4/1_text_F.json) F ha chiesto chiarimenti senza modificare il modulo. Ho valutato il codice disponibile al momento della domanda.

### Falsi positivi e copertura

Nessuna chiamata volontaria a `prova_patch` nei 36 turni. F si è attivata 3 volte, per 2.127 token e 2,405 secondi in totale. Due generazioni non hanno prodotto sonde valide. La terza ha eseguito tre test su CPython, tutti superati. G si è attivata 2 volte, senza trovare proprietà applicabili. Entrambe le modalità hanno emesso zero segnalazioni. Il rapporto 0/0 è indefinito.

Con «falso positivo» conto una funzione di test segnalata che fallisce anche sulla correzione ufficiale. Una funzione conta al massimo una volta per turno, anche se il ricontrollo la ripete. Lo stesso test sulla patch finale distingue un problema riparato da uno rimasto aperto. Il criterio considera anche un fallimento su un'asserzione diversa all'interno della stessa funzione. In assenza di segnalazioni, la quota di segnalazioni errate non è stimabile.

[Verifica sulle correzioni ufficiali](external/q4/validazione_sonde.json) · [Verifica sulle patch consegnate](external/q4/sonde_finali.json)

### Diagnostica separata a codice identico

Dopo i turni ho eseguito entrambi i generatori sulle stesse 34 consegne che superavano il test visibile, incluse le tre con regressioni nascoste. Ho saltato solo il filtro adattivo, senza comunicare gli esiti riservati. Le consegne possono contenere modifiche identiche. Le 68 esecuzioni aggiuntive sono escluse da tempi, token e qualità dei turni.

| Generatore | Con test utilizzabili | Inconcludenti | Senza sonde o proprietà | Regressioni segnalate | Falsi positivi | Token | Secondi |
|---|---:|---:|---:|---:|---:|---:|---:|
| F | 20/34 | 11 | 3 | 0/3 | 0 | 24.310 | 31,579 |
| G | 0/34 | 0 | 34 | 0/3 | 0 | 0 | 0,031 |

F ha eseguito 60 test con esito utilizzabile, tutti verdi. Sulla patch difettosa di python-dotenv le tre sonde hanno lasciato passare la regressione. Su entrambe le patch difettose di packaging il generatore libero non ha prodotto sonde valide. G si è sempre astenuto. Nessuna segnalazione da verificare sulle correzioni ufficiali. Gli 11 esiti inconcludenti sono esclusi dai successi e dai falsi positivi. Il replay raggruppa diversi errori di validazione sotto questa voce e non conserva il dettaglio della causa.

[Riepilogo del confronto a parità di patch](external/q4/riepilogo_coppie.json)

[Risultati delle coppie](external/q4/coppie_esterne.json)

## Come sono stati scelti i casi

Ho registrato [protocollo e hash SHA-256](external/protocol.json) prima della ricerca dei commit. Le regole di generazione e attivazione, il ciclo e la sandbox sono rimasti fissi. Le prove sono riproduzioni ridotte di difetti reali con modulo di produzione originale e dipendenze minime. I test sono stati scritti per il benchmark partendo dal comportamento documentato nelle correzioni. Non vengono eseguite le intere suite dei progetti. Ho scelto casi Python con una correzione isolabile in un modulo e verificabile offline nel container disponibile. La selezione è intenzionale e non rappresenta tutta la complessità delle issue dei sei progetti.

| Repository e commit ufficiale | Difetto osservato prima della correzione |
|---|---|
| [python-dotenv](https://github.com/theskumar/python-dotenv/commit/f5485a61eefa5e686d6d5bdc7aa9ad6b104b1e92) | Un valore vuoto seguito da un commento viene interpretato come testo. |
| [packaging](https://github.com/pypa/packaging/commit/210d878577f7f5d95b50904063c889139654813a) | La parte locale della versione ammette alcune lettere Unicode fuori dall'alfabeto ASCII. |
| [boltons](https://github.com/mahmoud/boltons/commit/4aa77cddb5d06def130df6f09aefab4018fa487c) | La suddivisione con limite zero restituisce un livello di annidamento errato. |
| [more-itertools](https://github.com/more-itertools/more-itertools/commit/af341af7fd98bd77246930eed7260ee64f83201e) | La sostituzione a finestra su input vuoto può esporre un valore di riempimento. |
| [humanize](https://github.com/python-humanize/humanize/commit/08cf2c3026cfd7c553e397e1d91ea069eb2a4978) | L'arrotondamento a intero genera una rappresentazione frazionaria degenere. |
| [CPython, ramo 3.13](https://github.com/python/cpython/commit/b1bc743d3668847be3aca2ece1117082bbdd3753) | Una parola lunga può lasciare uno spazio alla fine della riga precedente. |

Le [revisioni e gli hash dei sorgenti](external/repos.json) fissano sia il genitore difettoso sia il commit corretto. Per CPython ho usato il backport ufficiale perché il sorgente principale richiedeva una sintassi regex incompatibile con la sandbox. Prima dei turni ho corretto un predicato del mio test per more-itertools perché le finestre finali possono essere più corte. I [controlli](external/q4/controlli.json) confermano il fallimento del caso visibile su ciascun genitore e il passaggio di tutti i test dopo ciascuna correzione. Le soluzioni ufficiali e i cinque test riservati per caso restano fuori dal workspace dell'agente.

Il [controllo statico](external/copertura.json) distingue due limiti. Nessuno dei sei piccoli test esposti presenta una relazione riconosciuta dalle regole attuali. Inoltre i sei file di test originali pertinenti, uno per repository, misurano da 9.575 a 256.339 byte e superano tutti il limite attuale di 8.000 byte. Questo secondo controllo è separato dal benchmark. I file grandi non sono stati forniti all'agente.

## Protocollo e limiti

Due repliche per caso e configurazione. Ordine ciclico E/F/G, invertito nella seconda replica. Le tre configurazioni usano gli stessi strumenti e lo stesso messaggio. E disattiva le controprove automatiche, F consente la generazione libera e G usa le proprietà deterministiche. L'eventuale chiamata volontaria a `prova_patch` è conteggiata separatamente. Nessuna istruzione specifica chiede all'agente di attivare i generatori.

Modello `Qwen4-35B-A3B-NVFP4.basalt` verificato sul server prima e dopo ogni turno. Profilo capace, pensiero high, temperatura 0,6, top_p 0,95, top_k 20, dieci passi e tetto di 4.096 token generati per chiamata principale. Esecuzione del codice in Docker senza rete. Nessun seed imposto o controllo della cache. Un tentativo su packaging è stato interrotto per un errore di codifica della console Windows e ripetuto con log UTF-8. Solo i turni completi e misurabili sono inclusi.

I casi sono pubblici e potrebbero essere presenti nei dati di addestramento. Con sei difetti e due repliche, differenze piccole o isolate non consentono conclusioni generali sul modello. Un turno che arriva al limite di passi può comunque aver consegnato codice verde. Le cause di fine turno sono riportate separatamente.

## Replica e confronto a 8 bit

Lanciare i comandi dalla radice con la stessa immagine Docker e il modello desiderato già esposto dal backend configurato. La prima esecuzione recupera i sorgenti dai commit fissati e controlla i digest. I risultati certificati nella cartella della stessa quantizzazione vengono riutilizzati.

```powershell
$py = ".venv/Scripts/python.exe"
& $py -X utf8 scripts/benchmark_esterno.py --bits 4
& $py -X utf8 scripts/risultati_esterni.py --coverage --bits 4 --matched 4
# Dopo aver caricato la quantizzazione a 8 bit
& $py -X utf8 scripts/benchmark_esterno.py --bits 8
& $py -X utf8 scripts/risultati_esterni.py --bits 8 --matched 8 --compare
```

La modalità `--compare` abbina i risultati per bug, replica e configurazione. Riporta differenze medie e conteggi di aumento, parità e diminuzione. Controlla la corrispondenza dei parametri registrati, dell'immagine, dei casi e delle revisioni. L'alias e il nome del file possono variare. Per interpretare il confronto come effetto della quantizzazione serve lo stesso modello di partenza.
