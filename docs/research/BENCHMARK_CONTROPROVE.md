# Controprove automatiche su cinque bug storici

> Archivio. Il codice misurato qui e gli script per rifare le prove sono usciti da `main` il 29/12/2026: si trovano nel commit `2a92353`.

Il primo confronto completo con Qwen comprende 20 turni. La configurazione automatica ha generato sonde senza che il messaggio utente le richiedesse e senza alcuna chiamata a `prova_patch`. **Non abbiamo misurato un guadagno di qualità.** Le aspettative sbagliate hanno generato lavoro aggiuntivo.

| Misura | E · pytest corretto | F · pytest corretto e controprove automatiche |
|---|---:|---:|
| Tempo medio | 13,32 s | 14,25 s |
| Mediana | 6,40 s | 8,80 s |
| Passi medi | 5,5 | 5,8 |
| Token input medi | 58.892 | 61.727 |
| Token generati medi | 3.122 | 2.990 |
| Token totali medi | 62.015 | 64.717 |
| Test visibili tutti verdi | 10/10 | 10/10 |
| Test riservati superati | 46/50 | 46/50 |
| Test totali superati | 68/72 | 68/72 |
| Turni risolti | 7/10 | 7/10 |

La differenza osservata è +7,0% di tempo medio e +4,4% di token totali. Le sonde hanno occupato 18,91 s complessivi, incluse due ripetizioni dopo la prima segnalazione. Il costo diretto non coincide con la differenza tra le medie perché cambia anche il percorso dell'agente.

## Protocollo

Stessi cinque scenari ridotti dal repository, stessi test e impostazioni del [benchmark precedente](BENCHMARK_QWEN_PROVA_PATCH.md). Per ogni scenario due repliche con ordine E/F invertito alla seconda. In entrambi i gruppi lo schema include `prova_patch`. Nessun invito a usare lo strumento. I test riservati vengono aggiunti soltanto dopo la consegna del modulo modificato. La generazione di servizio entra nel consumo di token e nel tempo del turno senza contare come passo separato. I test eseguiti sulle copie non modificano il punteggio. Il campione è piccolo e non controlla cache o seed.

[Dati per turno](qwen_adaptive/turni.csv) · [Aggregati](qwen_adaptive/aggregati.json) · [Controlli sui commit](qwen_adaptive/controlli.json)

## Diagnosi dei risultati

- Nel primo giro F la generazione è partita in 10 turni. In otto ha prodotto un esito utilizzabile su 24 sonde complessive. Un turno è risultato inconcludente e uno non ha restituito codice accettabile.
- Tre turni hanno ricevuto cinque asserzioni distinte che fallivano ripetutamente. [Tutte e cinque falliscono anche sulla correzione storica](qwen_adaptive/validazione_sonde.json). Ad esempio, la sonda sulla memoria si aspettava che `PREFISCO P` fosse un prefisso di `Preferisco Python`. Altre supponevano un budget errato per le skill. La stabilità dell'errore non garantisce la correttezza dell'aspettativa.
- Entrambe le configurazioni perdono due turni sulle riletture e uno sul conteggio dei token. Sulle quattro patch delle riletture ho anche rieseguito [le sette sonde manuali del confronto precedente](qwen_adaptive/controprove.json). Tutte le patch falliscono sia sulla riga identica in posizione diversa sia sulla riga vuota. Questi esiti restano separati dal punteggio.
- La [pipeline originale](qwen_patch/pipeline.json) con `tail` restituiva 0 con un test rosso. [Dopo la correzione](qwen_adaptive/pipeline.json) lo stesso comando restituisce 1 con e senza filtro.

## Versione dopo la calibrazione

Il primo filtro contava anche le righe invariate di `edit_file`. Il codice attuale confronta le sostituzioni, scarta commenti interi e righe vuote e conta le aggiunte. Il ricontrollo richiede una nuova modifica. Una citazione di pytest in uno script Python non lo attiva. Il prompt chiede di derivare i dati a partire dagli input. Se l'utente ha chiesto esplicitamente pytest e manca una verifica, il ciclo può generare le sonde prima della chiusura su un unico file identificabile.

Applicando il criterio di complessità ai [20 diff finali](qwen_adaptive/replay_selezione.json), si selezionano 5 patch E e 6 F. Questa simulazione offline ignora i fallimenti intermedi e l'ordine degli edit. Non stima l'effetto sul costo o sulla qualità della versione finale.

La nuova esecuzione dei controlli storici è riuscita. Il backend configurato ha poi restituito un timeout di connessione. I turni privi di inferenza sono esclusi. La tabella riporta esclusivamente i 20 turni completati prima della calibrazione.

## Replica dalla radice con backend disponibile

```powershell
$py = ".venv/Scripts/python.exe"
$out = "docs/research/qwen_controprove"
& $py scripts/benchmark_patch.py --out $out --arms EF --check
& $py scripts/benchmark_patch.py --out $out --arms EF --reps 2
& $py scripts/risultati_patch.py $out
& $py scripts/valida_sonde.py $out
& $py scripts/replay_controprove.py $out
& $py scripts/controprove_patch.py $out
```

Per ripetere soltanto l'analisi sul giro già concluso, usare gli ultimi quattro comandi con `$out = "docs/research/qwen_adaptive"`. La verifica delle sonde usa la correzione storica esclusivamente a posteriori.
