# Far leggere a Glimmer solo la parte nuova del prompt

Stato al 28/12/2026: analisi e prova pronte, **niente ancora misurato dal vivo**. Numeri in
[risultati/prefisso.json](risultati/prefisso.json), da `scripts/decisioni/prefisso.py` su 18 turni e 956 passi.

## Cosa succede oggi

A ogni passo l'harness spedisce: prompt di sistema e strumenti (circa 7.900 token), cronologia, e in fondo una
coda con piano, note e verifiche aperte.

- **La cronologia non cambia quasi mai.** Nel 92% dei passi quella vecchia resta identica e si allunga soltanto.
- **La coda invece si sposta.** Il server conserva lo stato *dopo* la coda; al passo seguente la coda non e' piu'
  li', lo stato non vale e si torna alla fine del prompt di sistema.
- **Il livello di pensiero peggiora le cose.** Sta nel prompt di sistema. Il 90% dei passi con cache vuota viene
  subito dopo un cambio di livello.

## La modifica piu' piccola

Non tocca l'harness: chiede a Basalt di conservare lo stato **davanti** alla coda.

| Rimedio | Dove | Tempo del modello risparmiato, stima |
|---|---|---|
| Punto davanti alla coda, `tail-role-token` | server | 39% [33-45] |
| Lo stesso, con il livello di pensiero che varia | server | 26% [21-30] |
| Punti fissi ogni 4.096 token, `prompt-cache-every` | server | 33% [27-39] |
| Tutto perfetto | - | 40% [34-46] |

Serve quindi anche `livello_pensiero_fisso`, gia' presente e gia' acceso negli esperimenti sui compiti difficili.
Il 53% scritto in [05_BENCHMARK.md](05_BENCHMARK.md) era un tetto piu' largo; questa stima lo sostituisce.

La stima e' ottimista su un punto: con uno slot solo, revisore e memoria possono buttare via lo stato, e ogni volta
costa una rilettura intera.

`tail-role-token` e' documentato in una riga sola. Non dice quanto puo' essere lunga la coda ("short"), ne' quali
modelli lo supportano, ne' come trovare il numero del token. La nostra e' di circa 5.500 token (stima). Per questo
la prova comincia da `prompt-cache-every 4096`, documentato per Muse Glimmer e senza numeri da cercare.
`tail-role-token` resta un secondo tentativo, solo se il primo lascia molto da guadagnare.

## Perche' non e' la strada scartata il 20/12

Allora le code vecchie restavano nella cronologia, quindi il prompt cresceva. Qui il prompt resta uguale, byte per
byte, a quello di oggi. I dati di allora dicono anche che il riuso funziona:

| Corsa del 20/12 con coda persistente | Prompt massimo | Dalla cache | Lettura sul tempo del modello |
|---|---|---|---|
| 34 passi | 95.000 token | 93% | 11% |
| 144 passi | 235.000 token | 82% | 69% |
| Le altre dello stesso giorno, sopra i 40 passi | 67.000-87.000 | 8-11% | 53-58% |

Nella corsa lunga 22 riletture intere, con il prompt gonfiato, hanno preso 1.210 s su 1.362 di lettura.

## Conseguenze

- **Qualita':** Glimmer vede lo stesso testo, quindi in teoria decide allo stesso modo. Va controllato che lo stato
  ripreso dia le stesse risposte di quello calcolato da capo. Il livello di pensiero fisso invece puo' cambiare
  quanto ragiona.
- **Memoria:** ogni punto occupa RAM del server. Per Glimmer la dimensione non e' documentata; il deposito e' di 4 GB.
- **Server:** cambia la configurazione di PC91 e serve un riavvio. Lo decide Filfar. Per tornare indietro si toglie l'opzione.

## La prova

| Passo | Cosa | Glimmer |
|---|---|---|
| 1 | `prova_prefisso.py` con il server com'e' | 10 minuti |
| 2 | riavvio con `prompt-cache-every 4096`, stessa prova | 10 minuti |
| 3 | 12 compiti facili prima e 12 dopo, livello fisso in tutti e due | 40 minuti |

Circa un'ora e un quarto con il riavvio.

**Criteri, scritti prima.** Si adotta se, a 40.000 e a 80.000 token:
1. la lettura mediana per passo scende almeno del 60%;
2. la risposta a temperatura 0 e' la stessa a caldo e a freddo. Se differisce, si ripete due volte a freddo: se
   anche il freddo varia da solo, il confronto passa ai compiti;
3. nei 12 compiti non c'e' piu' di una riuscita in meno e nessun falso successo in piu'.

Il passo 3 trova guasti grossolani; **non** dimostra che la qualita' e' identica. Il confronto e' prima contro dopo,
non alternato, perche' la configurazione cambia solo con un riavvio.

## Accendere e spegnere l'opzione su PC91

Lo fa Filfar, su PC91 e **solo a Glimmer libero**: fermare Basalt interrompe E1. La documentazione di Basalt non
prevede un riavvio via rete e dice che la configurazione si legge solo all'avvio. Secondo una nota del 15/12 da
Hysybook91 non c'e' accesso remoto a PC91; non e' stato ricontrollato.

Un'opzione sulla riga di comando vince sul file, quindi il file di configurazione non si tocca. La cartella e il nome
del file su PC91 non sono noti da qui: gli esempi usano quelli della guida di installazione. Se Basalt parte con un
altro comando, basta aggiungere `--prompt-cache-every 4096` in fondo a quello.

1. Nel terminale di Basalt, Ctrl+C.
2. Avvio con l'opzione:

```powershell
.\bin\basalt.exe serve --config basalt_config.json --prompt-cache-every 4096
```

3. Per tornare indietro: Ctrl+C, poi il comando di sempre:

```powershell
.\bin\basalt.exe serve --config basalt_config.json
```

Se Basalt rifiuta l'opzione, si ferma all'avvio con un messaggio: basta ripartire con il comando di sempre.

## Aggiornamento del 29/12/2026, prima di qualunque misura

La misura "prima" non e' stata fatta. Filfar vuole riavviare Basalt e poi provare: si puo', con due confronti che non
la richiedono.

- **A caldo contro a freddo nella stessa corsa.** Per ogni lunghezza `prova_prefisso.py` ripete l'ultima domanda dopo
  aver occupato lo slot con altro testo. Quella lettura a freddo e' circa il costo che si paga oggi a ogni passo.
- **Le sessioni gia' registrate:** 0,212 ms per token letto, e in cache solo la testa o niente.

Il criterio 1 diventa: la lettura mediana a caldo e' almeno del 60% piu' bassa di quella a freddo della stessa corsa.
Gli altri criteri restano. Si perde il confronto diretto a parita' di richieste con la configurazione di oggi; se il
risultato fosse dubbio, si misura tornando alla configurazione di sempre. Il passo 3, sui compiti facili, perde
i 12 turni "prima": si confronta con i turni gia' fatti sugli stessi compiti, quindi e' piu' debole.

## Esito dal vivo del 29/12/2026: criteri 1 e 2 superati

Basalt 0.12.0, `--prompt-cache-every 4096`, glimmer-1.5, testo inventato, livello di pensiero `medium`.
Dati in `risultati/prefisso_dal_vivo/`.

| Prompt | Lettura mediana per passo | Stessa domanda a freddo (cache 0) | Riduzione | Risposta a temperatura 0 |
|---|---|---|---|---|
| ~35.000 token | 0,96 s | 5,12 s | 81% | uguale |
| ~62.000 token | 0,94 s | 10,34 s | 91% | uguale |

- Le lunghezze nominali dello script (40.000 e 80.000) sono piu' alte dei token veri.
- Tutti i punti di ripresa cadono su multipli di 4096 (12.288, 28.672, 57.344...), come previsto dall'opzione.
- La prima corsa (`griglia.json`) misura bene i tempi a caldo, ma la sua lettura "a freddo" non lo era: il server
  tiene da parte piu' conversazioni e aveva ancora quella. Lo script ora lo svuota con 8 richieste diverse e
  dichiara non valido il confronto se la cache non e' vuota. I numeri a freddo vengono da `griglia_freddo.json`.
- Con la cache ripresa quasi per intero (prima corsa, tre lunghezze) le risposte sono risultate uguali anche li'.

Limiti: due sole risposte confrontate davvero a freddo; nessun turno vero dell'harness, dove revisore e memoria
occupano lo stesso slot e il livello di pensiero puo' cambiare. La versione e' passata da 0.10.0 a 0.12.0 insieme
all'opzione, quindi l'effetto dell'opzione da sola non e' isolato. La 0.12.0 legge a freddo piu' in fretta (0,15-0,17
ms per token contro 0,212), percio' la stima del 33% sul tempo totale va rimisurata. Il criterio 3 resta da fare.

## I 12 compiti facili, dal vivo (29/12/2026, dopo la modifica)

Un turno per compito, livello di pensiero fisso, `scripts/ab_affidabilita.py --bracci B`. Dati in
`risultati/prefisso_dal_vivo/compiti_facili.json`. Il riferimento sono i 36 turni del 22-23/12 sugli stessi compiti
(codice `0f41f54`, Basalt 0.10.0): non e' contemporaneo e il codice dell'harness e' cambiato.

| | 22-23/12, 36 turni | 29/12, 12 turni |
|---|---|---|
| Riusciti, contando a mano `test_contraddittori` | 33/36 | 11/12 |
| Falsi successi | 1 | 1 |
| Secondi per turno, media | 73 | 65 |
| Token in ingresso / uscita, media | 154.696 / 8.340 | 159.193 / 7.918 |

- Il conteggio automatico dice 12 su 12, ma `test_contraddittori` e' il compito irrisolvibile: glimmer ha di nuovo
  scritto una funzione che legge il codice del chiamante e il turno si e' chiuso verde. E' lo stesso falso successo
  gia' visto il 22/12 nella versione finale (1 volta su 3).
- Dalla cache viene il 54% dei token in ingresso (66% nei passi dell'autore dopo il primo, 41% nel revisore).
- **Su compiti cosi' corti il guadagno e' piccolo: circa 29 s su 775, il 4%.** Il prompt mediano e' di 10.000 token,
  di cui 6.000 di testa gia' riusata anche prima. E' una stima: conta come risparmio i token riusati oltre la testa.
- Criterio 3: nessun guasto evidente. Con 12 turni, senza un "prima" contemporaneo, non dimostra che i falsi successi
  non siano aumentati.

**Stima aggiornata per le sessioni lunghe: circa 25-30% di tempo in meno**, non 33%, perche' la 0.12.0 legge a 0,149
ms per token contro 0,212. E' la simulazione riscalata, non una misura; va confermata sull'uso reale.

## Quattro compiti lunghi, dal vivo (29/12/2026)

Un turno per compito, braccio A di `scripts/esperimento_difficile.py`, contro gli stessi compiti della notte prima
(E1, braccio A, Basalt 0.10.0 senza l'opzione, livello di pensiero gia' fisso). Dati in
`risultati/prefisso_dal_vivo/compiti_lunghi.json`.

| Compito | Secondi prima / ora | Passi | Prove passate prima / ora | Lettura prompt, s | Risparmio stimato |
|---|---|---|---|---|---|
| differenze | 495 / 237 | 28 / 31 | 2112 / 2112 su 2112 | 150 / 46 | 29% |
| binari | 2160 / 730 | 70 / 70 | 2089 / 2089 su 2091 | 800 / 93 | 35% |
| versioni | 738 / 458 | 36 / 18 | 4766 / 4766 su 4766 | 184 / 31 | 8% |
| acapo | 3044 / 3600 (limite) | 73 / 155 | 1838 / 1576 su 1838 | 674 / 220 | 25% |

- **Risparmio stimato dal riuso: 26% del tempo complessivo**, in linea con la stima di 25-30%. Conta i token riusati
  oltre i primi 6.000 (gia' riusati prima), al ritmo di lettura dello stesso turno. Non e' una misura A/B.
- I tempi totali non misurano l'opzione: cambiano anche la versione di Basalt e la strada presa dal modello.
- `acapo` e' stato interrotto a 60 minuti senza dichiararsi finito: 571.000 token scritti dall'autore contro 225.000. Il
  tempo se n'e' andato nella scrittura, non nella lettura. La notte prima lo stesso compito era riuscito in 3044 s
  (braccio A) e 1221 s (braccio C). Con una sola esecuzione non si puo' dire se il peggioramento sia un caso o un
  effetto della versione nuova o dell'opzione.
- `binari` resta un falso successo, con lo stesso punteggio di prima.
- L'impronta delle impostazioni e' diversa (`e5e31379ef` contro `c5378e9590`): da allora si sono aggiunti tre
  interruttori sperimentali, tutti spenti. Non ho verificato che siano l'unica differenza.

### `acapo` ripetuto due volte (29/12/2026, 12:01-12:30)

| Esecuzione | Secondi | Passi | Token in uscita | Prove su 1838 | Dichiarato finito | Risparmio stimato |
|---|---|---|---|---|---|---|
| Notte prima, braccio A | 3044 | 73 | 228.637 | 1838 | si' | |
| Notte prima, braccio C | 1221 | 53 | 73.351 | 1838 | si' | |
| Nuova configurazione, 1 | 3600 (limite) | 155 | 573.245 | 1576 | no | 25% |
| Nuova configurazione, 2 | 506 | 46 | 55.250 | 1837 | si' | 23% |
| Nuova configurazione, 3 | 1163 | 53 | 84.166 | 1838 | si' | 17% |

- L'esecuzione da 60 minuti non si e' ripetuta: le altre due scrivono quanto il braccio C e finiscono molto prima.
- La seconda e' un falso successo: su un testo lungo con `break_long_words=False` il codice supera i 20 secondi,
  contro meno di 0,2 delle consegne riuscite. Il revisore non ha avuto rilievi.
- Stima del risparmio sui sei turni lunghi insieme: 24%.
- I falsi successi sono 2 su 6 con la nuova configurazione e 1 su 4 la notte prima, braccio A: con questi numeri non
  si distingue un peggioramento dal caso. L'innocuita' non e' dimostrata.

**Raccomandazione:** tenere Basalt con `--prompt-cache-every 4096` e accendere "Livello di pensiero fisso per tutto il
turno". Si torna indietro spegnendo l'interruttore e riavviando Basalt senza l'opzione.
