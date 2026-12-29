# Proprietà verificabili e sonde libere su Qwen

> Archivio. Il codice misurato qui e gli script per rifare le prove sono usciti da `main` il 29/12/2026: si trovano nel commit `2a92353`.

## Risultato

**Nei turni completi le proprietà hanno prodotto zero falsi positivi contro dieci delle sonde libere.** Le proprietà hanno segnalato due volte lo stesso problema, risolto nella consegna in una delle due repliche. Il guadagno osservato è di un turno risolto su dieci, a fronte di più tempo e token medi. Terrei G come modalità predefinita e amplierei il corpus prima di estendere le regole.

### Turni completi con il filtro adattivo

| Metrica | F · Sonde libere | G · Proprietà |
|---|---:|---:|
| Turni con tutti i test superati | 8/10 | 9/10 |
| Test riservati superati | 48/50 | 49/50 |
| Tutti i test superati | 70/72 | 71/72 |
| Turni con attivazione | 8 | 8 |
| Turni con esito utilizzabile | 8 | 7 |
| Sonde eseguite con esito, senza ricontrolli | 24 | 13 |
| Falsi positivi | 10 in 5 turni | 0 |
| Segnalazioni confermate sul riferimento | 0 | 2 in 2 turni |
| Segnalazioni confermate risolte nella consegna | 0 | 1 |
| Secondi medi di controprova per turno | 1,39 | 0,71 |
| Secondi medi del turno | 10,69 | 12,95 |
| Mediana dei secondi del turno | 7,37 | 6,06 |
| Passi medi | 5,0 | 5,3 |
| Token input medi | 53.443 | 61.300 |
| Token output medi | 2.441 | 3.121 |
| Token totali medi | 55.884 | 64.421 |

Il lavoro diretto delle controprove è sceso da 13,91 a 7,06 secondi complessivi. L'intero turno costa in media il 21,1% di tempo e il 15,3% di token in più con G. Il caso delle riletture pesa molto sulla media. I due turni G hanno richiesto 31,07 e 52,73 secondi e raggiunto entrambi il limite di dieci passi, contro 24,05 e 22,77 secondi per F. La differenza sui turni completi include le scelte successive di Qwen. La generazione delle proprietà da sola richiede zero token del modello.

La stessa proprietà ha individuato in entrambe le repliche il caso in cui l'intervallo letto si trova solo nella risposta. La prima patch G [supera la sonda dopo l'ultima modifica](qwen_proprieta_finale/sonde_finali.json), la seconda continua a fallire. Si tratta di due segnalazioni dello stesso problema. Tra i falsi positivi di F, [una sonda](qwen_proprieta_finale/1_stima_F.json) si aspettava zero token per un messaggio con lista di immagini vuota, ignorando il costo fisso del messaggio. G ha attivato il filtro otto volte e si è astenuto una volta sulle skill.

Una verifica separata con [sette casi limite manuali](qwen_proprieta_finale/controprove.json) sulle riletture mostra che anche la patch G verde su tutti i test del benchmark manca quattro casi. Le altre tre patch ne mancano tre ciascuna. I conteggi della tabella riguardano il protocollo predefinito.

[Dati per turno](qwen_proprieta_finale/turni.csv) · [Aggregati per bug](qwen_proprieta_finale/aggregati.json) · [Esito delle segnalazioni sulla correzione storica](qwen_proprieta_finale/validazione_sonde.json)

### Confronto a parità di codice

| Sulle stesse 20 patch | F · Sonde libere | G · Proprietà |
|---|---:|---:|
| Patch con verifica utilizzabile | 17 | 15 |
| Segnalazioni confermate sul riferimento | 0 | 5 |
| Falsi positivi | 19 su 9 patch | 0 |
| Patch difettose intercettate | 0/6 | 5/6 |
| Patch verdi con almeno un falso allarme | 6/14 | 0/14 |

Le cinque segnalazioni di G coprono tre patch sulle riletture e due sul conteggio dei campi. G si è astenuto sulle quattro patch delle skill. Una delle sei patch difettose (`1_riletture_F`) ha dato un esito instabile. In tre ripetizioni diagnostiche l'asserzione falliva allo stesso modo, ma cambiava l'ordine degli elementi di un insieme mostrato da pytest. Per prudenza il ciclo ha scartato il segnale. La tabella conta la patch come mancata. Anche F ha avuto tre casi senza un esito utilizzabile.

Il dato sui falsi allarmi include le patch che contengono un difetto diverso da quello segnalato. Per questo la riga sulle 14 patch verdi è distinta dal conteggio complessivo. I campioni includono le astensioni, che riducono le opportunità di falsi positivi.

[Esiti delle coppie](qwen_proprieta_finale/coppie.json) · [Conteggi](qwen_proprieta_finale/confronto.json)

## Come funziona

Il [generatore](../../core/ciclo/proprieta.py) legge la sintassi dei test pytest visibili e ne costruisce fino a tre varianti. L'aspettativa è ricavata dagli esempi del progetto. Ogni regola è un'ipotesi da verificare. La trasformazione può violare le precondizioni del programma. Il meccanismo serve a trovare controesempi e non dimostra formalmente la correttezza.

| Proprietà | Esempio di trasformazione |
|---|---|
| Equivalenza di due campi | Se il requisito indica la stessa operazione per due chiavi, sostituire una chiave in ingresso mantenendo contenuto e risultato atteso. |
| Invarianza delle maiuscole | Se il requisito ignora le maiuscole, scambiare maiuscole e minuscole in un argomento testuale ASCII. |
| Rifiuto senza mutazioni | Se l'operazione rifiutata deve lasciare intatto lo stato, ripetere il blocco con `pytest.raises` e la verifica successiva. |
| Rappresentazioni ridondanti | Se una funzione ausiliaria passa due dizionari con dati comuni e il secondo riporta due parametri in una stringa formattata, ometterli nel primo per una sola chiamata. |

La quarta regola è strutturale e richiede particolare cautela. Per tutte le regole l'harness esegue in Docker il test sorgente e la sua variante. Il sorgente deve restare verde. Serve un'asserzione fallita ripetibile, con lo stesso messaggio a meno dell'indirizzo di memoria nella rappresentazione delle funzioni. L'agente riceve una segnalazione da valutare. La suite del workspace resta invariata. Il generatore si astiene se manca un esempio compatibile e non ricorre al modello come ripiego.

## Disegno sperimentale

- **F** usa il generatore libero, che richiede al modello una breve funzione pytest. **G** genera proprietà in locale. Sono attivati dallo stesso filtro adattivo e il messaggio utente non cita i due metodi.
- Nei turni completi sono ripetuti due volte i [cinque scenari storici](../../scripts/bug_storici.py). F e G vengono alternati, invertendo l'ordine nella seconda replica. Stesso alias `qwen4`, pensiero high, temperatura 0,6, dieci passi, massimo 4.096 token generati per chiamata principale. La verifica della pipeline pytest è attiva per entrambi. Le [correzioni storiche](qwen_proprieta_finale/controlli.json) superano tutti i test.
- I tempi misurano il ciclo agente, escluse la preparazione e la valutazione indipendente. I token includono input e output di tutte le chiamate, compresi i prefissi ripetuti e l'eventuale generazione di servizio. Una sessione risolta richiede tutti i test visibili e riservati superati e gli altri file forniti invariati.
- Per isolare i generatori, ho riutilizzato le [20 patch del benchmark precedente](qwen_adaptive/turni.csv), tutte verdi sui test visibili. Su ogni patch vengono confrontati F e G **senza filtro adattivo** e senza ulteriori correzioni dell'agente. F riceve la consegna, i test visibili e il diff finale. G usa la consegna e i test visibili. I test riservati e il commit corretto entrano solo nella valutazione.
- L'unità di conteggio è la funzione pytest segnalata in un turno o su una patch. Lo stesso ricontrollo non vale due volte. Una funzione che fallisce anche sulla correzione storica è contata come **falso positivo**. Se passa sulla correzione storica, il segnale è confermato rispetto a quel riferimento. È un criterio conservativo che conta anche i fallimenti su un'asserzione diversa all'interno della stessa funzione. Il conteggio per patch distingue le funzioni multiple da un singolo incidente.
- Il campione è limitato e le regole sono state sviluppate conoscendo questi scenari. Le 20 patch provengono da cinque problemi, con sei patch difettose concentrate in due problemi. Il confronto non costituisce una stima su repository esterni. Le uscite del modello e i tempi possono variare tra repliche.

## Calibrazione

Ho conservato la [prima serie di turni](qwen_proprieta/turni.csv) separatamente. Nei primi 20 turni i due metodi avevano entrambi risolto 8 casi su 10. F aveva prodotto cinque falsi positivi e G nessuna segnalazione. Sul primo confronto a codice fisso, quattro esiti apparivano instabili a causa degli indirizzi delle funzioni stampati da pytest. [Prima della normalizzazione](qwen_proprieta/prima_stabilita.json) e [dopo la normalizzazione](qwen_proprieta/coppie.json) sono disponibili i dettagli.

La versione intermedia trasformava tutte le invocazioni dello stesso helper. Nel caso delle riletture questo rendeva identici gli argomenti di due chiamate successive. Il riferimento storico classificava la seconda come `ripetizione` e il test si aspettava `rilettura`. Ho limitato la trasformazione a una chiamata e ripetuto l'esperimento. I dati della calibrazione sono esclusi dalle tabelle finali.

## Riproduzione

Dalla radice del progetto con Docker e il backend Qwen configurato. Scegliere una cartella nuova per rigenerare i risultati. Le esecuzioni completate vengono riutilizzate alla ripresa.

```powershell
$py = ".venv/Scripts/python.exe"
$out = "docs/research/replica_proprieta"
& $py scripts/benchmark_patch.py --out $out --arms FG --check
& $py scripts/benchmark_patch.py --out $out --arms FG --reps 2
& $py scripts/valida_sonde.py $out
& $py scripts/confronta_proprieta.py docs/research/qwen_adaptive "$out/coppie.json" --baseline docs/research/qwen_proprieta/coppie.json
& $py scripts/risultati_patch.py $out
& $py scripts/controprove_patch.py $out
```

Nel confronto a codice fisso ho mantenuto le sonde F della seconda esecuzione di calibrazione come controllo costante e ho rieseguito G su tutte le patch. Per rigenerare anche F, omettere l'opzione `--baseline` con una nuova cartella.

Per ricalcolare i conteggi sui risultati salvati basta eseguire `scripts/risultati_patch.py docs/research/qwen_proprieta_finale` con Python.
