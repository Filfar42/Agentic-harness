# E1: controllo per regole contro una frase sola

Protocollo del 24 dicembre 2026, scritto prima di qualunque turno. **Nessuna prova è stata lanciata.** Viene dalla scheda E1 del rapporto di ricerca del 24/12/2026; dove me ne scosto, è detto nella sezione 8.

## 1. Domanda

Su 19 turni difficili del 23/12, 16 si sono chiusi con "fatto" e verifica verde su un lavoro sbagliato (`docs/audit/PERCHE_GLIMMER_FALLISCE_2026-12-23.md`). Si chiede:

- **H1.** Il controllo regola per regola, con confronto sul programma vero, riduce questi falsi successi?
- **H1b.** Una sola frase nel prompt ottiene almeno due terzi dello stesso effetto? Se sì, si tiene la frase, perché è più semplice.

## 2. Bracci

Girano tutti **sullo stesso commit**. Le differenze stanno in `BRACCI`, in `scripts/esperimento_difficile.py`.

| Braccio | Che cosa cambia |
|---|---|
| **A** | Baseline corretta: `controllo_regole` spento. |
| **B** | A, più una frase in fondo al prompt di sistema: "Se esiste un programma di riferimento, confrontalo con ingressi generati; prova ogni regola scritta." |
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
3. **L'effetto del taglio si misura a parte** con `--con-a0`, che aggiunge A0 solo dove la richiesta supera 2.000 caratteri. Oggi sono `foglio`, `lavori` e `interprete` fra i compiti di sviluppo; `magazzino`, `borsa`, `classifica`, `cassa`, `parcheggio`, `versioni`, `permessi`, `orari`, `agenda` e `prestito` fra quelli di conferma. Sugli altri il revisore riceve lo stesso testo di prima. Con così pochi compiti il confronto A0 − A è descrittivo.

## 3. Compiti

| Fase | Compiti | Uso |
|---|---|---|
| Sviluppo | regex, toml, sql, interprete, foglio, lavori, difetti | Solo descrittivo: il controllo è nato da qui |
| Conferma, con programma di riferimento (10) | formati, csvmini, parole, acapo, binari, disponi, decimali, configura, reti, differenze | Decide |
| Conferma, solo regole scritte (10) | magazzino, borsa, classifica, cassa, parcheggio, versioni, permessi, orari, agenda, prestito | Decide |

L'unità è il compito. `esegui --fase conferma` si rifiuta di partire sotto i 12.

**I 17 compiti aggiunti il 27/12/2026** (tutti tranne formati, csvmini e magazzino) li ha scritti un thread che non ha sviluppato il controllo: conosceva questo protocollo, ma non ha letto `core/ciclo/regole.py`. Nella cartella di ognuno, oltre a richiesta, partenza, giudice e riferimento, ci sono:
- `alternativa.py`: una seconda soluzione corretta, scritta in un altro modo, che rispetta anche i divieti;
- `sbagliate.py`: da 9 a 13 soluzioni con una regola rotta per volta. Il giudice deve bocciarle tutte.

`controlla.py` le prova tutte. **La saturazione di questi compiti non è ancora verificata**: servono i turni di prova del solo braccio A descritti qui sotto. Le due soluzioni corrette hanno lo stesso autore, quindi un'ambiguità della richiesta letta allo stesso modo due volte può essere sfuggita.

Un compito nuovo entra se:
- il riferimento prende il massimo e il codice di partenza no (`controlla.py`);
- due soluzioni corrette e diverse passano il giudice;
- lo ha scritto o rivisto chi non ha sviluppato il controllo;
- il modello non l'ha mai visto e non è saturo. La saturazione si guarda in turni di prova del solo braccio A, che poi **non** si riusano: scartare compiti guardando i turni di E1 gonfierebbe l'effetto.

L'elenco si chiude prima del primo turno. Serve un equilibrio fra compiti con e senza programma di riferimento, perché i due gruppi si riportano separati.

## 4. Turni

- 20 compiti × 3 ripetizioni × 3 bracci = **180 turni**. Alla media del 23/12 (20 minuti) sono circa 60 ore; al massimo 180, se tutti arrivano al limite di un'ora.
- Ogni blocco è un compito in una ripetizione, con i tre bracci di seguito in ordine casuale. Il seme è fisso (20261224).
- Tempo massimo uguale per tutti: un'ora. Anche le letture di servizio di C consumano quell'ora.
- `congelato.json` fissa commit, immagine Docker, impostazioni, compiti, giudici e quello che il server dice di sé. Se qualcosa cambia, la ripresa si ferma. Ogni turno salva anche un'impronta di impostazioni, prompt di partenza e strumenti.
- Un turno caduto per guasto del server si ripete una volta. Quello scartato resta in `scartati/` e si conta nel rapporto.
- La cache del server non viene svuotata fra i turni. L'ordine casuale evita che favorisca sempre lo stesso braccio, ma i tempi restano meno affidabili della qualità.

## 5. Misure

**Primaria: tasso di falso successo.** È la quota di turni chiusi con "completato" e stato verde ma bocciati dal giudice nascosto, su **tutti** i turni del braccio. Un turno è riuscito se passa ogni caso e non ha toccato i file fissi.

**Secondarie:** punteggio (percentuale di casi passati), falsi allarmi (lavoro giusto senza verde), turni fermati dal tempo, minuti, token, cache, interventi del controllo, punteggio a 10, 20, 40 e 60 minuti.

## 6. Regola di decisione

È scritta in `decidi()`, in `scripts/esperimento_regole.py`, e provata dai test.

- **Confronti:** C contro A e C contro B, con correzione di Holm. Test di permutazione appaiato per compito, esatto, a due code. Intervalli al 95% ricampionando i compiti.
- **Soglia:** 0,025 a ogni sguardo. Gli sguardi possibili sono due (3 ripetizioni, poi 5), quindi l'errore totale resta entro 0,05.

| Esito | Quando |
|---|---|
| **GO al controllo** | C riduce i falsi successi di almeno 20 punti, l'intervallo è sopra zero, p corretto ≤ 0,025, il punteggio medio non cala di oltre 1 punto e i falsi allarmi sono al massimo il 5% |
| **GO alla frase** | Valgono le condizioni sopra, B ottiene almeno due terzi della riduzione di C e rispetta gli stessi limiti su punteggio e falsi allarmi |
| **NO-GO** | Nessuna riduzione, oppure sparisce contando come falsi successi i turni fermati dal tempo, oppure supera i limiti su punteggio o falsi allarmi |
| **Incerto** | Tutto il resto. È ammessa **una sola** estensione, da 3 a 5 ripetizioni. Se resta incerto, il controllo rimane spento |

Con 60 turni per braccio il limite del 5% ammette tre falsi allarmi.

### Quanto può vedere questa prova

Simulazione della regola qui sopra, 600 prove per riga, B senza effetto, falsi successi di A all'84%:

| Falsi successi con C | 12 compiti × 3 | 12 × 5, come estensione | 20 compiti × 3 |
|---|---:|---:|---:|
| 35% | 0,90 | 0,99 | 1,00 |
| 50% | 0,49 | 0,81 | 0,90 |
| 60% | 0,19 | 0,47 | 0,56 |
| 84% (nessun effetto) | 0,00 | 0,00 | 0,00 |

Ogni valore è la probabilità di arrivare a un GO al controllo. Le simulazioni tengono fermi punteggio e falsi allarmi, quindi sono ottimistiche. **A parità di turni, 20 compiti × 3 vedono più di 12 × 5**: se si può, conviene scrivere più compiti invece di ripetere gli stessi.

### Se l'esito è negativo

Si leggono gli elenchi di regole prodotti in C. Se mancano regole scritte nella richiesta, il limite è l'estrazione. Se ci sono ma i test sono sbagliati, il limite è chi fornisce il valore atteso.

## 7. Che cosa manca di E0

| Parte di E0 | Stato | Blocca E1? |
|---|---|---|
| Correzione dei difetti certi (falso rosso, taglio) | Fatta su questo ramo | No |
| 9 o più compiti di conferma | Ci sono: 20 in tutto. **Manca** la prova di saturazione | **Sì**, finché manca |
| Prova A/A (7 compiti × 3 × 2 = 42 turni) | **Manca**, e l'esecutore non ha ancora un braccio A′ | Va fatta prima: senza, non si conosce il rumore e un effetto d'ordine passerebbe per effetto del controllo |
| Configurazione reale di Basalt | **In parte**: si salvano modello, percorso, slot, finestra e versione, se il server li espone. Vanno letti a mano opzioni di avvio, formato KV, drafter e limite di potenza della GPU | Sì, prima del primo turno |
| Telemetria del modello | C'è: `telemetria.json` per ogni turno, con primo token, prefill, cache e token | No |
| Quota del tempo spiegata (almeno 95%) | **Non verificata**: si calcola sui turni dell'A/A | No |
| VRAM, RAM ed energia | **Mancano** | No, servono solo per i costi |

Prima di portare il ramo su `main` c'è anche una scelta da fare: lì `controllo_regole` è **acceso di serie**. Finché E1 non dà un GO, il valore coerente con questo protocollo è spento.

## 8. Differenze dalla scheda del rapporto

- **Soglia divisa fra i due sguardi.** La scheda chiedeva una soglia corretta solo per l'estensione, ma il primo sguardo a 0,05 avrebbe già speso tutto l'errore ammesso.
- **Compiti saturi scartati prima**, con turni a parte, e non guardando la baseline di E1.
- **Limite di punteggio sulla media**, non sull'intervallo. Il rapporto stima in 2,7 punti la minima differenza rilevabile, quindi un limite di 1 punto sull'intervallo non sarebbe raggiungibile. L'intervallo si riporta comunque.

L'A/B da 36 turni in pausa non va ripreso: usa in gran parte i compiti da cui il controllo è nato, e il suo unico turno non si può unire a questi, perché il codice è diverso.

## 9. Comandi

```
python scripts/esperimento_regole.py piano    --fase conferma
python scripts/esperimento_regole.py esegui   --fase conferma --api http://HOST:8090 --image IMMAGINE --out CARTELLA
python scripts/esperimento_regole.py curva    --image IMMAGINE --out CARTELLA
python scripts/esperimento_regole.py analizza --out CARTELLA
```

`piano` stampa solo l'ordine dei turni. `esegui` è l'unico che usa il modello, e si può interrompere e riprendere. `--sguardo 2` è l'estensione. `--fase sviluppo` lavora sui sette compiti noti e non dà mai una decisione; va in una cartella diversa.
