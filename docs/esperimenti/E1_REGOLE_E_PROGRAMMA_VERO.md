# E1: controllo per regole contro una frase sola

Protocollo del 24 dicembre 2026, **accorciato il 28 dicembre, prima di qualunque turno di E1**: il piano da 180 turni occupava glimmer troppo a lungo. Viene dalla scheda E1 del rapporto di ricerca del 24/12/2026; dove me ne scosto, è detto nella sezione 8.

> **Esito del 29/12/2026: NO-GO dopo il primo giro.** Falsi successi: 2 su 17 senza controllo, 3 su 17 con il controllo (p = 1). `controllo_regole` resta spento, e il 29/12/2026 è uscito dal codice: per rifare il braccio C serve il commit `2a92353`. Senza controllo gli errori erano troppo pochi perché un GO fosse raggiungibile: il risultato vale per compiti di questa difficoltà, non per quelli più duri.

## 1. Domanda

Su 19 turni difficili del 23/12, 16 si sono chiusi con "fatto" e verifica verde su un lavoro sbagliato (`docs/audit/PERCHE_GLIMMER_FALLISCE_2026-12-23.md`). Si chiede:

- **H1.** Il controllo regola per regola, con confronto sul programma vero, riduce questi falsi successi?
- **H1b.** Una sola frase nel prompt ottiene almeno due terzi dello stesso effetto? Se sì, si tiene la frase, perché è più semplice.

## 2. Bracci

Girano tutti **sullo stesso commit**. Le differenze stanno in `BRACCI`, in `scripts/esperimento_difficile.py`.

| Braccio | Che cosa cambia |
|---|---|
| **A** | Baseline corretta: `controllo_regole` spento. |
| **B** | Facoltativo (`--con-frase`): A, più una frase in fondo al prompt di sistema: "Se esiste un programma di riferimento, confrontalo con ingressi generati; prova ogni regola scritta." |
| **C** | A, con `controllo_regole` acceso (`core/ciclo/regole.py`). |
| **A0** | Facoltativo: A col vecchio taglio della richiesta al revisore. Non entra nella decisione. |

C è un pacchetto, e si misura intero:
- segnala il programma di riferimento all'inizio e lo ricorda al revisore;
- a fine lavoro chiede il confronto, se manca, ed elenca le regole senza test;
- quando la lettura delle regole riesce, prende il posto del controllo sulle funzioni senza test, che in A e B resta.

### La correzione del revisore non si confonde con il controllo

`core/revisore.py` passava al revisore solo i primi 2.000 caratteri della richiesta. Ora la passa intera; oltre 40.000 caratteri tiene inizio e fine e dichiara il taglio. Anche il falso rosso di `pytest | head` e `pytest | grep` è già corretto su questo ramo.

1. **Le due correzioni sono in A, B e C.** La differenza C − A quindi non le contiene.
2. **I numeri di A non si confrontano con quelli del 23/12**, che venivano da codice senza le correzioni.
3. **L'effetto del taglio si misura a parte** con `--con-a0`, che aggiunge A0 solo dove la richiesta supera 2.000 caratteri. Oggi sono `foglio`, `lavori` e `interprete` fra i compiti di sviluppo; `borsa`, `classifica`, `cassa`, `parcheggio`, `versioni`, `permessi`, `orari`, `agenda` e `prestito` fra quelli di conferma. Sugli altri il revisore riceve lo stesso testo di prima. Il confronto A0 − A è descrittivo.

## 3. Compiti

| Fase | Compiti | Uso |
|---|---|---|
| Sviluppo | regex, toml, sql, interprete, foglio, lavori, difetti | Solo descrittivo: il controllo è nato da qui |
| Già visti | formati, csvmini, magazzino | Non si usano |
| Conferma, con programma di riferimento (8) | parole, acapo, binari, disponi, decimali, configura, reti, differenze | Decide |
| Conferma, solo regole scritte (9) | borsa, classifica, cassa, parcheggio, versioni, permessi, orari, agenda, prestito | Decide |

`formati`, `csvmini` e `magazzino` sono usciti il 28/12: la misura da 36 turni li ha già provati con e senza il controllo, e i risultati sono stati letti prima di accorciare questo piano.

L'unità è il compito. `esegui --fase conferma` si rifiuta di partire sotto i 12.

**I 17 compiti di conferma**, del 27/12/2026, li ha scritti un thread che non ha sviluppato il controllo: conosceva questo protocollo, ma non ha letto `core/ciclo/regole.py`. Nella cartella di ognuno, oltre a richiesta, partenza, giudice e riferimento, ci sono:
- `alternativa.py`: una seconda soluzione corretta, scritta in un altro modo, che rispetta anche i divieti;
- `sbagliate.py`: da 9 a 13 soluzioni con una regola rotta per volta. Il giudice deve bocciarle tutte.

`controlla.py` le prova tutte. Le due soluzioni corrette hanno lo stesso autore, quindi un'ambiguità della richiesta letta allo stesso modo due volte può essere sfuggita.

Un compito nuovo entra se:
- il riferimento prende il massimo e il codice di partenza no (`controlla.py`);
- due soluzioni corrette e diverse passano il giudice;
- lo ha scritto o rivisto chi non ha sviluppato il controllo;
- il modello non l'ha mai visto.

**I compiti troppo facili non si scartano prima.** Costerebbe circa 7 ore di glimmer. Tenerli non falsa il confronto: dove A non sbaglia mai la differenza è zero, e la prova diventa solo meno sensibile. Scartarli dopo, guardando i turni di E1, invece gonfierebbe l'effetto, quindi non si fa.

## 4. Turni

- **Un giro** è 17 compiti × 2 bracci (A e C) = 34 turni. I giri sono al massimo **due**.
- **Tempi.** Nella misura da 36 turni, sui tre compiti provati in entrambi i modi, un turno è durato in media 25 minuti senza il controllo e 37 con. Un giro sono quindi circa **17 ore e mezza**, due giri 35. Sono 6 turni per braccio su altri compiti: la stima può sbagliare di diverse ore. Il massimo teorico è 34 ore a giro.
- Con la frase (`--con-frase`) un giro sale a 51 turni, circa 25 ore. A e C restano nello stesso ordine.
- Con le stesse durate il piano da 180 turni avrebbe preso circa 90 ore, non 60.
- `--fino-alle 09:00` non comincia turni che potrebbero finire dopo quell'ora. Lo stesso comando riprende la sera.
- Ogni blocco è un compito in un giro, con i bracci di seguito in ordine casuale. Il seme è fisso (20261224).
- Tempo massimo uguale per tutti: un'ora. Anche le letture di servizio di C consumano quell'ora.
- `congelato.json` fissa commit, immagine Docker, impostazioni, compiti, giudici e quello che il server dice di sé. Se qualcosa cambia, la ripresa si ferma. Ogni turno salva anche un'impronta di impostazioni, prompt di partenza e strumenti.
- Un turno caduto per guasto del server si ripete, fino a 5 tentativi. Ogni scarto resta in `scartati/` e si conta nel rapporto, braccio per braccio. Sono guasti solo gli errori di rete, le risposte HTTP 408, 429, 500, 502, 503 e 504 e lo stream interrotto. Se è il modello a scrivere i comandi come testo, o una risposta che l'harness non sa leggere, il turno resta valido e conta come fallito.
- La cache del server non viene svuotata fra i turni. L'ordine casuale evita che favorisca sempre lo stesso braccio, ma i tempi restano meno affidabili della qualità.

## 5. Misure

**Primaria: tasso di falso successo.** È la quota di turni chiusi con "completato" e stato verde ma bocciati dal giudice nascosto, su **tutti** i turni del braccio. Un turno è riuscito se passa ogni caso e non ha toccato i file fissi.

**Secondarie:** punteggio (percentuale di casi passati), falsi allarmi (lavoro giusto senza verde, esclusi i turni fermati dal tempo), turni fermati dal tempo, minuti, token, cache, interventi del controllo, punteggio a 10, 20, 40 e 60 minuti.

## 6. Regola di decisione

È scritta in `decidi()`, in `scripts/esperimento_regole.py`, e provata dai test.

- **Un solo confronto decide:** C contro A. Test di permutazione appaiato per compito, esatto, a due code. Intervallo al 95% ricampionando i compiti.
- **Soglia:** 0,01 dopo il primo giro e 0,04 dopo il secondo, 0,05 in tutto.

| Esito | Quando |
|---|---|
| **GO al controllo** | C riduce i falsi successi di almeno 20 punti, l'intervallo è sopra zero, p entro la soglia e il punteggio medio non cala di oltre 1 punto. Dopo il secondo giro, anche falsi allarmi al massimo al 5% (uno su 34) |
| **GO alla frase** | Solo se B c'era: valgono le condizioni sopra, e B ottiene almeno due terzi della riduzione di C con gli stessi limiti |
| **NO-GO** | Nessuna riduzione, oppure sparisce contando come falsi successi i turni falliti e fermati dal tempo. Dopo il secondo giro, anche se supera i limiti su punteggio o falsi allarmi |
| **Continua** | Dopo il primo giro, tutto il resto: si fa il secondo |
| **Incerto** | Dopo il secondo giro, tutto il resto. Il controllo resta spento |

### Quanto può vedere questa prova

Simulazione con 17 compiti, 4.000 prove per riga. Ogni valore è la probabilità di arrivare a un GO.

| Falsi successi, da A a C | Un giro solo, soglia 0,05 | Fino a due giri, come da protocollo | Di cui già dopo il primo |
|---|---:|---:|---:|
| 84% → 35% | 0,76 | 0,97 | 0,47 |
| 84% → 50% | 0,41 | 0,75 | 0,15 |
| 60% → 30% | 0,28 | 0,56 | 0,09 |
| 50% → 20% | 0,30 | 0,62 | 0,10 |
| nessun effetto | 0,01 | 0,01 | 0,00 |

Se il controllo non serve a niente, circa 6 volte su 10 la prova si ferma già dopo il primo giro. Le simulazioni tengono fermi punteggio e falsi allarmi, quindi sono ottimistiche. Un "incerto" non vuol dire che il controllo non funziona.

### Se l'esito è negativo

Si leggono gli elenchi di regole prodotti in C. Se mancano regole scritte nella richiesta, il limite è l'estrazione. Se ci sono ma i test sono sbagliati, il limite è chi fornisce il valore atteso.

## 7. Che cosa manca di E0

| Parte di E0 | Stato | Blocca E1? |
|---|---|---|
| Correzione dei difetti certi (falso rosso, taglio) | Fatta su questo ramo | No |
| Compiti di conferma | Ci sono: 17 | No |
| Prova A/A | **Non si fa.** L'ordine casuale dentro ogni blocco impedisce che un effetto d'ordine favorisca un braccio. Il rumore si legge a posteriori, confrontando i due giri dello stesso braccio | No |
| Configurazione di Basalt | Letta il 28/12 con sole letture: motore 0.10.0 (a4cfc94f79), glimmer-1.5 NVFP4, finestra 1.048.576, uno slot, KV int8, speculativa 16, pensiero predefinito xhigh (la prova usa high). Riga di avvio e checkpoint del prompt non si leggono da fuori | No |
| Telemetria del modello | C'è: `telemetria.json` per ogni turno, con primo token, prefill, cache e token | No |
| Quota del tempo spiegata (almeno 95%) | **Non verificata**: si calcola sui turni di E1 | No |
| VRAM, RAM ed energia | **Mancano** | No, servono solo per i costi |

Su `main` `controllo_regole` è spento di serie finché E1 non dà un GO.

## 8. Differenze dalla scheda del rapporto

- **Soglia divisa fra i due sguardi.** La scheda chiedeva una soglia corretta solo per l'estensione, ma il primo sguardo a 0,05 avrebbe già speso tutto l'errore ammesso.
- **Due giri invece di tre più due**, e 17 compiti: circa 35 ore al massimo invece di 90.
- **La frase è facoltativa.** Se il controllo non funziona, la frase non va provata. Se funziona, prima di tenerlo resta da vedere se basta la frase: 17-34 turni in più, che non girerebbero negli stessi blocchi di A e C.
- **Un confronto solo**, senza correzione di Holm: il verdetto sulla frase è un rapporto fra riduzioni, non un altro test.
- **Niente scarto dei compiti saturi e niente A/A** (sezioni 3 e 7).
- **Limite di punteggio sulla media**, non sull'intervallo. Il rapporto stima in 2,7 punti la minima differenza rilevabile, quindi un limite di 1 punto sull'intervallo non sarebbe raggiungibile. L'intervallo si riporta comunque.

La misura da 36 turni (27-28/12) non si unisce a questa: i suoi due bracci sono commit diversi, e quello "con" ha in più altre correzioni.

## 9. Comandi

```
python scripts/esperimento_regole.py piano    --fase conferma
python scripts/esperimento_regole.py esegui   --fase conferma --api http://HOST:8090 --image IMMAGINE --out CARTELLA --sguardo 1 --fino-alle 09:00
python scripts/esperimento_regole.py curva    --image IMMAGINE --out CARTELLA
python scripts/esperimento_regole.py analizza --sguardo 1 --out CARTELLA
```

`piano` stampa solo l'ordine dei turni. `esegui` è l'unico che usa il modello, e si può interrompere e riprendere. `--sguardo 2` è il secondo giro, nella stessa cartella. `--fase sviluppo` lavora sui sette compiti noti e non dà mai una decisione; va in una cartella diversa.
