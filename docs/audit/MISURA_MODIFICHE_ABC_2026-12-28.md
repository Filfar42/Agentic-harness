# Le modifiche A, B e C aiutano glimmer?

28 dicembre 2026. Senza: `abbdf3d`. Con: `9e5799f`. Un'ora al massimo per turno, stesso modello, stesso server, stessi giudici che il modello non vede.

- **A**: un filtro sull'output non fa più risultare falliti i test verdi.
- **B**: prima di chiudere, l'harness elenca le regole della richiesta senza un test.
- **C**: se la richiesta imita un programma presente nella sandbox (`csv`, `re`, `sqlite3`, Python), l'harness dice di chiedere a lui i valori attesi.

## In breve

- **Il segno è positivo, la prova no.** Sui compiti nuovi 6 turni riusciti su 9 con le modifiche e 3 su 9 senza. Con questi numeri una differenza così capita anche per caso circa una volta su tre (test esatto di Fisher, p = 0,35).
- **Il guadagno si vede dove c'è un programma vero da imitare**, cioè dove agisce C. Dove agisce solo B è piccolo o assente.
- **I falsi successi restano il problema:** dei 19 turni falliti con le modifiche, 16 avevano la verifica verde.
- **Costa di più:** sui compiti nuovi 37 minuti a turno contro 28, e il 55% di token scritti in più.
- **Scoperta principale:** anche confrontandosi col programma vero, glimmer sceglie lui che cosa confrontare e lascia fuori ciò che dà per scontato. I casi del confronto deve generarli l'harness.

## Risultati

Punteggio medio dei tre turni, in percentuale di casi giusti; fra parentesi i turni riusciti in pieno.

| Compito | Con | Senza | Agisce C? |
|---|---|---|---|
| **Nuovi, provati alternati** | | | |
| formati | 100,0 (2 su 3) | 98,2 (1 su 3) | sì |
| csvmini | 98,4 (1 su 3) | 96,4 (0 su 3) | sì |
| magazzino | 100,0 (3 su 3) | 99,8 (2 su 3) | no |
| **Già noti, "senza" del 23 dicembre** | | | |
| sql | 98,8 (0 su 3) | 85,6 (0 su 3) | sì |
| regex | 99,1 (0 su 3) | 97,4 (0 su 3) | sì |
| interprete | 72,9 (0 su 3) | 71,1 (0 su 3) | sì |
| lavori | 96,3 (1 su 3) | 95,4 (0 su 3) | no |
| difetti | 99,9 (1 su 3) | 99,7 (0 su 3) | no |
| foglio | 94,6 (0 su 3) | 95,6 (0 su 3) | no |

| Gruppo | Riusciti con | Riusciti senza | Falliti ma verdi, con | Falliti ma verdi, senza |
|---|---|---|---|---|
| Nuovi | 6 su 9 | 3 su 9 | 2 su 3 | 4 su 6 |
| Già noti | 2 su 18 | 0 su 18 | 14 su 16 | 16 su 18 |

Sui compiti noti i turni chiusi da soli, verdi e sbagliati scendono da 16 a 9 su 18. Non è però merito pieno delle modifiche: 7 turni con le modifiche hanno toccato il limite di un'ora, contro 1 senza.

### Contando il primo tentativo

Il mio programma di lancio scartava ogni turno finito in errore come "caduto per la rete". Tre erano invece fallimenti veri, tutti su `formati`: glimmer aveva scritto i comandi come testo e l'harness si era arreso. Uno era senza le modifiche (serie 1), due con (serie 3, prima del turno riuscito). Contando il primo tentativo:

| | Con | Senza |
|---|---|---|
| Nuovi | 5 su 9 | 2 su 9 |

La differenza resta di 3 turni (p = 0,33). L'errore è stato corretto a misura in corso, dal turno `lavori` della serie 3 in poi.

## Perché il confronto col programma vero non basta

In tre turni di `csvmini`, due senza e uno con le modifiche, il programma ignora l'opzione `quoting` in lettura e sbaglia gli stessi 83 casi. Ho controllato nella sandbox: il giudice ha ragione, `csv` la rispetta.

Il modello aveva pensato "Reader ignores quoting", senza provarlo. Poi ha costruito il confronto con `csv` su quella convinzione: in un turno la prova dichiara 73.424 casi e nessuna differenza, ma `quoting` in lettura quasi non compare. Il controllo eredita l'errore di chi lo scrive. È lo stesso risultato della prova TETTO, dove glimmer ripara il 96% di ciò che vede e il 18% di ciò che non vede.

## Limiti

- Tre compiti nuovi e tre serie: troppo poco per una conclusione.
- Sui compiti noti il confronto non è alternato: il "senza" è di quattro o cinque giorni prima.
- A, B e C sono provate insieme. Che il guadagno venga da C lo deduco dai compiti in cui agisce, non da una prova separata.
- PC91 ha scritto a meno di metà della velocità solita dalle 10:48 alle 12:34 del 28 dicembre. Ha penalizzato `formati` serie 3 senza modifiche, fermato dal limite di un'ora, e il primo tentativo con le modifiche. Quello riuscito è girato a velocità normale, quindi quella coppia non è alla pari. Causa ignota.
- Due turni persi davvero per la rete (`formati` serie 1 senza, `interprete` serie 2 con) e uno per l'ibernazione del PC a batteria scarica (`interprete` serie 3 con) sono stati rifatti da capo.

## Raccomandazione

1. **Tenere A**, attiva su `main`.
2. **B e C sono su `main` ma spente**, perché dipendono dallo stesso interruttore (`controllo_regole`). Vanno lasciate così finché non finisce E1, che le prova insieme contro la versione senza. Se E1 è positivo si accendono tutte e due.
3. **Far generare all'harness i casi del confronto**, invece di lasciarli scegliere al modello. È il passo che attacca direttamente l'errore visto qui e in TETTO.
4. **Riconoscere le chiamate tagliate.** I comandi "scritti come testo" erano in realtà comandi troppo lunghi, tagliati dal limite di token: 32 su 32 nei turni registrati, 14 dei quali perché glimmer ripeteva lo stesso pezzo all'infinito. L'harness ne dava una causa sbagliata e dopo due solleciti chiudeva il turno.

## Che cosa è pronto (28 dicembre, sera)

I punti 3 e 4 sono sul ramo `claude/project-thread-vr48tk`, non su `main`, e **non sono ancora stati provati con glimmer**.

- **Confronto automatico** (`core/ciclo/confronto.py`, interruttore `confronto_automatico`, spento). Una lettura che non vede il codice scrive il generatore; l'harness misura quali opzioni nominate nella richiesta non compaiono mai, anche per singola funzione, e le richiede; poi confronta 4.000 casi e torna al modello i più corti fra i diversi, al massimo tre volte.
- **Prova sui 6 lavori `csvmini` registrati**, con un generatore scritto da me e volutamente cieco su `quoting` in lettura: l'harness si accorge che manca. Trova differenze nei 4 lavori con risultati sbagliati e nessuna negli altri 2, dei quali uno è al pieno e l'altro è solo troppo lento.
- **Da misurare:** se glimmer sa scrivere un generatore usabile, e se vedere le differenze lo porta al pieno.

## Primo controllo con glimmer (29 dicembre, 05:12-06:50)

`scripts/prova_generatori.py`: glimmer scrive il generatore tre volte per compito, e ogni generatore si gioca sulla soluzione di riferimento e sui lavori registrati. Regola fissata prima: un compito passa con 2 generatori buoni su 3; la misura lunga vale la pena con 4 compiti su 5, con 3 si guarda perché.

| Compito | Generatori buoni | Lavori sbagliati riconosciuti |
|---|---:|---|
| csvmini | 3/3 | 4 su 4, tre volte |
| formati | 3/3 | 3 su 3, tre volte |
| regex | 3/3 | 6 su 6, tre volte |
| sql | 0/3 | nessun generatore |
| interprete | 0/3 | nessun generatore |

**Esito: 3 su 5, quindi non è un sì.**

- **sql e interprete:** nei tre tentativi di cui ho la traccia le risposte sono tutte vuote. Durano circa 100 secondi l'una, compatibili con il tetto di 16.000 token (`MAX_TOKEN`) speso nel ragionamento. È un'ipotesi: il motivo dell'arresto non è stato registrato, e i primi tre tentativi non hanno traccia.
- **Falsi allarmi che la regola non vedeva.** La regola li cercava solo sulla soluzione di riferimento, che per `csvmini` passa le opzioni direttamente a `csv`. Su un lavoro promosso dal giudice (`dif_mod/1_csvmini`) due generatori su tre danno differenze: 1.007 e 20. Gli esempi guardati usano `dialect` oppure valori come liste, byte e classi, che la richiesta non nomina.
- **Interruzione:** al nono lavoro (`2_regex`) l'uscita di un comando ha superato 4 MiB e il programma si è fermato. Quel lavoro è stato rifatto da capo; la risposta persa non è conteggiata.

### Correzioni dopo il controllo (29 dicembre, senza glimmer)

- **Limite di token** da 16.000 a 32.000. Dopo una risposta vuota si chiede una versione più semplice; dopo due si rinuncia. **Non provato con glimmer:** non si sa ancora se basta per `sql` e `interprete`.
- **Ingressi fuori dalla richiesta:** si scartano le opzioni e i tipi di valore che la richiesta non nomina.
- **Rigioco dei 9 generatori già scritti da glimmer:** tutti e 9 riconoscono ancora tutti i lavori sbagliati. I falsi allarmi su `dif_mod/1_csvmini` passano da 1.007 a 0 e da 20 a 4. I 4 rimasti hanno una lista dentro una cella: scartarli chiederebbe una regola su misura per questo compito, quindi restano.
