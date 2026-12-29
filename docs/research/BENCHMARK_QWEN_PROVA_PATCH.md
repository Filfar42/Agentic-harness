# Qwen sceglie prova_patch per correggere un bug?

> Archivio. Il codice misurato qui e gli script per rifare le prove sono usciti da `main` il 29/12/2026: si trovano nel commit `2a92353`.

## Risultati

**Con lo schema attuale Qwen ha scelto spontaneamente `prova_patch` in 0 turni su 10.** Chiedendolo nel messaggio utente lo ha invocato in 10 su 10, con 14 chiamate e almeno una combinazione confermata in 8 turni. La conferma riguarda i test a disposizione dello strumento.

| Condizione | Turni con uso | Tempo medio / mediano (s) | Passi medi | Token input / output medi | Token medi totali | Turni verdi sui visibili | Risolti | Test riservati | Tutti i test | Letture |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A · assente | — | 11,62 / 6,24 | 5,3 | 58.429 / 2.619 | 61.049 | 9/10 | 8/10 | 46/50 | 67/72 | 0,118% |
| B · disponibile | 0/10 | 10,82 / 7,06 | 5,5 | 58.708 / 2.271 | 60.979 | 10/10 | 8/10 | 48/50 | 70/72 | 0,104% |
| C · richiesto | 10/10 | 20,36 / 12,84 | 7,1 | 81.018 / 4.183 | 85.201 | 10/10 | 8/10 | 48/50 | 70/72 | 0,073% |
| D · descrizione più direttiva | 0/10 | 8,05 / 6,34 | 4,8 | 44.910 / 1.672 | 46.582 | 9/10 | 8/10 | 47/50 | 68/72 | 0,141% |

[Dettagli dei 40 turni](qwen_patch/turni.csv) · [Aggregati per bug](qwen_patch/aggregati.json)

- **Disponibilità.** A e B misurano l'effetto di esporre lo strumento. La differenza fra i tempi medi è sensibile al turno A1 sulle riletture da 44 secondi. La mediana va nella direzione opposta. Nessuna correzione di B può essere accreditata a un esperimento mai chiamato.
- **Uso richiesto.** Rispetto a B, C impiega in media l’88,3% di tempo in più, il 39,7% di token in più e 1,6 passi aggiuntivi. È più lento in tutte e dieci le coppie e usa più token in nove. I risultati sui singoli test sono identici tra B e C. Rispetto ad A il tempo sale del 75,3% e i token del 39,6%. I turni risolti restano otto.
- **Dove va il tempo.** Le chiamate a `prova_patch` durano in media 4,03 s per turno in C. Il divario C−B è 9,55 s. Cambia anche il comportamento del modello, con 22 chiamate a `manage_plan` contro 10 e quasi il doppio dei token generati. Non si può attribuire tutto il divario a Docker.
- **Qualità.** In [stima A2](qwen_patch/2_stima_A.diff) mancano i token di `name` richiesti malgrado i test visibili verdi. In B e C tutte le perdite riguardano il medesimo caso di rilettura con intervallo presente solo nella risposta. Entrambe le repliche C sulle riletture raggiungono il limite dei passi. Anche D perde entrambe le prove sulle riletture. La descrizione più direttiva non ha prodotto alcuna invocazione spontanea.

**Decisione.** Terrei lo strumento facoltativo e proverei un'attivazione mirata quando esistono ipotesi concorrenti. Questi dati non giustificano l'obbligo su tutti i bug Python. Manca una valutazione su progetti esterni e su problemi che richiedono modifiche distribuite tra file.

## Cosa ho misurato

Ho usato cinque difetti reali del repository e ho estratto con `git show` i moduli e le dipendenze minime dal genitore della correzione. Gli scenari, le consegne e i test sono [qui](../../scripts/bug_storici.py). Sono riproduzioni ridotte con test scritti per l'esperimento. La cronologia Git e la soluzione storica restano fuori dal workspace di Qwen.

| Caso | Commit della correzione | Comportamento verificato |
|---|---|---|
| piano | 8107dcd | Conservare il punto attivo quando si aggiorna il piano |
| memoria | 8107dcd | Proteggere dalla cancellazione per sottostringa o prefisso ambiguo |
| skill | 8107dcd | Parole intere e selezione delle skill entro il budget |
| stima | 8107dcd | Conteggio di immagini, nome e identificatore della chiamata |
| riletture | 7ac3d71 | Riconoscere righe già viste anche con intervalli sovrapposti |

Per ogni caso ho verificato che il codice di partenza fallisse almeno un test e che la correzione storica li superasse tutti ([controlli](qwen_patch/controlli.json)). Ogni replica include 11 test visibili e 25 riservati. Dopo il turno ho trapiantato il solo modulo consegnato in una copia pulita, ripristinando i test e aggiungendo i cinque riservati del caso. Un turno risolto richiede tutti i test verdi e gli altri file forniti invariati. Il criterio non penalizza eventuali nuovi file. Le controprove successive hanno un punteggio separato.

### Disegno sperimentale

- A rimuove lo strumento. B lo espone con lo schema corrente. Il testo dell'incarico è identico.
- C aggiunge a B la frase «Prima di scrivere usa prova_patch per valutare la correzione.»
- D usa lo stesso incarico di B e cambia solo la descrizione dello strumento, iniziando con «Usa prima di edit_file quando un bug Python è riproducibile con pytest». La variante è confinata al [driver](../../scripts/benchmark_patch.py).
- Due repliche per caso. A e B sono appaiati per caso e replica con ordine invertito alla seconda replica. C e D sono verifiche esplorative successive, in blocchi C1, D1, C2, D2. Nessun seed fissato o controllo del riscaldamento delle cache. Le dieci prove per condizione riguardano solo cinque problemi distinti, quattro provenienti dallo stesso commit.
- Harness su `3a8ebea` con modifiche locali, backend configurato `llamacpp`, alias `qwen4`, pensiero high, temperatura 0,6, top_p 0,95, top_k 20. Profilo capace, 10 passi, massimo 4.096 token generati per chiamata, stop cooperativo a 300 s, timeout strumenti 60 s. Docker senza rete per l'esecuzione del codice, immagine `sha256:1c42ca268713b49fc35c3f0fa8a50dfe8aa3fcdc267208bf9f17ea7810ce5674`. Memorie personali svuotate per il processo di benchmark, delega, revisione e memoria di progetto disattivate. Il set di strumenti è registrato in ogni JSON.
- Tempo misurato intorno a `agent.run_turn`, inclusi modello, strumenti e avvio dei container durante il turno. Sono esclusi preparazione, arresto finale della sandbox, interfaccia e valutazione indipendente. I passi sono quelli del ciclo agente. Uno stesso passo può usare più strumenti.
- I token sono la somma degli utilizzi riportati da tutte le chiamate, compresi i prefissi ripetuti. Il totale non equivale al costo fatturato o alla dimensione massima del contesto. Nessuna chiamata priva di dati di utilizzo. La quota letture misura la durata degli strumenti di lettura sul tempo aggregato dei turni, escludendo l'elaborazione del testo da parte del modello.

## Evidenze e prossimi esperimenti

### 1. Prima rendere affidabile il segnale di verifica

Nel [turno A2 sulle riletture](qwen_patch/2_riletture_A.json) il comando con `2>&1 | tail -20` restituisce successo. Ho rieseguito la stessa patch in Docker. Con il filtro esce 0, senza filtro esce 1. Entrambi mostrano `1 failed, 1 passed` ([riproduzione](qwen_patch/pipeline.json)). L'esito del benchmark viene da pytest indipendente e non eredita questo errore.

**Priorità critica.** Fare arrivare al ciclo agente il risultato strutturato del processo pytest, mantenendo separato il successo della shell. Per un'esecuzione gestita si può troncare il testo dopo aver acquisito il codice di pytest. Se una pipeline arbitraria nasconde il risultato, registrare la verifica come incerta e ripetere il test direttamente prima di dichiarare risolto un bug. Test di accettazione con la pipeline qui riprodotta, suite verde e zero test raccolti.

### 2. Usare il disaccordo fra patch per trovare il test che manca

Ho ricostruito le otto patch sulle riletture e scritto sette sonde aggiuntive dopo aver visto i risultati. La correzione storica le supera tutte. Delle sei patch che superavano i test visibili, **tutte e sei sbagliano la stessa prova**. Anche [A1](qwen_patch/1_riletture_A.diff), verde sui sette test iniziali, fallisce cinque sonde. Nel ramo senza estremi espliciti usa un intervallo vuoto per una singola riga. Ignorarla dà la risposta attesa quando è già nota e quella sbagliata alla prima lettura.

La controprova condivisa si può esprimere con due sequenze. Leggere la riga 7 con testo `abc`, poi rileggere la stessa riga senza estremi espliciti ma con `range="7-7"` nella risposta, deve risultare in una rilettura. Se invece la prima lettura era della riga 1, la riga 7 è nuova anche se il testo è identico. Il secondo caso espone un errore che il primo da solo può nascondere.

Ho implementato nel [prototipo offline](../../scripts/controprove_patch.py) la ricerca esaustiva del più piccolo gruppo di sonde che conserva tutte le differenze osservabili. Tra le sei patch verdi, sette sonde distinguono 13 coppie su 15. Ne bastano tre per ottenere lo stesso risultato, usando la prima lettura senza estremi, una riga vuota con posizione e il ripristino di un contenuto già visto. La sonda più utile per scoprire l'errore comune distingue **zero** coppie. Per questo terrei sempre almeno un test derivato dal requisito anche se tutte le varianti concordano. [Esiti delle sonde](qwen_patch/controprove.json) · [Selezione minima](qwen_patch/disaccordo.json)

Passo successivo proposto per l'harness. Conservare due varianti che passano i test disponibili. Chiedere al modello di generare un input minimo in cui le due varianti divergono, eseguirlo in isolamento e restituire i due comportamenti. Ricavare l'aspettativa dal requisito o da una proprietà verificabile. Se il requisito è ambiguo, mostrare il disaccordo senza scegliere per maggioranza. Il riferimento Git e i test riservati restano esclusi dal ciclo. Misurare quanti falsi verdi vengono intercettati per secondo aggiuntivo, quante soluzioni valide vengono scartate e quanti casi si chiudono dopo un solo tentativo di riparazione.

Questa direzione si collega ai test discriminanti di [TestGRAD](https://arxiv.org/abs/2610.10242) e all'uso di varianti del codice per trovare lacune nelle suite in [Probe to Generate](https://arxiv.org/abs/2604.01518). Le sonde qui sono manuali. L'autogenerazione resta da misurare.

### 3. Riutilizzare il lavoro già fatto

Nel [caso skill C1](qwen_patch/1_skill_C.json) la prima modifica ripara il riconoscimento delle parole, la seconda il budget. Solo insieme superano entrambi i test. Il risultato contiene già indici e hash dello snapshot. Una futura operazione di applicazione per ID potrebbe riutilizzare le sostituzioni validate, verificare gli hash dei file, rispettare i normali controlli di scrittura e rieseguire i test. In caso di modifica concorrente dovrebbe invalidare l'ID. Misurare token generati risparmiati ed eventuali differenze tra patch provata e consegnata.

Nel [caso riletture C1](qwen_patch/1_riletture_C.json) due esperimenti da sette combinazioni ciascuno non trovano una soluzione confermata. Conservare per ogni variante i test riparati e quelli rotti permetterebbe di evitare duplicati e proporre un tentativo mirato. Il lavoro [Scaling Test-Time Compute for Agentic Coding](https://arxiv.org/abs/2604.16529) esplora il riuso delle ipotesi e dei fallimenti fra tentativi. Qui proverei ad attivarlo dopo il primo fallimento o quando due modifiche riparano sottoinsiemi diversi dei test.

## Riproduzione

Dalla radice del progetto, con Git, Docker, ambiente Python dell'harness e backend configurato. Usare una directory nuova perché il driver salta le prove già salvate. Per ripetere soltanto l'analisi basta il comando di aggregazione sui [dati salvati](qwen_patch/turni.csv).

```powershell
$py = ".venv/Scripts/python.exe"
$out = "docs/research/qwen_patch_replica"
& $py scripts/benchmark_patch.py --out $out --check
& $py scripts/benchmark_patch.py --out $out --arms AB --reps 2 --cases piano memoria riletture
& $py scripts/benchmark_patch.py --out $out --arms AB --reps 2 --cases skill stima
foreach ($rep in 1,2) {
    & $py scripts/benchmark_patch.py --out $out --arms C --reps $rep
    & $py scripts/benchmark_patch.py --out $out --arms D --reps $rep
}
& $py scripts/risultati_patch.py $out
& $py scripts/controprove_patch.py $out
& $py scripts/controllo_pipeline.py $out
```

La riproduzione della pipeline usa sempre la patch A2 della directory indicata. Per replicare esattamente il difetto osservato usare `docs/research/qwen_patch` come argomento di `controllo_pipeline.py`. Una nuova generazione può produrre una patch diversa.
