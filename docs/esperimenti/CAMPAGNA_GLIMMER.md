# Campagna Glimmer: le prove brevi

Protocollo del 29 dicembre 2026, scritto prima di qualunque corsa. **Nessuna prova è stata lanciata.** Script: `scripts/prova_campagna.py`. Gli interruttori nuovi, `rendi_pensiero` e `livello_revisore`, sono spenti di serie.

## Da dove viene

Analisi senza modello su 89 turni di dicembre (E1, 23/12, A/B/C) e 11 sessioni reali.

| Che cosa si vede | Numero |
|---|---|
| Ragionamento sul totale scritto da Glimmer | circa 75% dei caratteri |
| Ragionamento in passi che non scrivono file, tolto prima del passo dopo | 64% di 27 milioni di caratteri |
| Ragionamento già fatto e tolto prima della prima stesura, mediana | 54.000 caratteri, circa 18.000 token |
| Livello del revisore | `reasoning_effort: none`, che Basalt rende come `low`: 8 su 512 |
| Livello mai provato | `xhigh` (512); oggi si usa `high` (256) |
| Risposte tagliate dal tetto di 34.560 token | 5 turni su 18 difficili, 5 su 34 in E1 |

Il template di Glimmer rimette il campo `reasoning_content` di ogni messaggio passato in un messaggio `to=self`. Oggi l'harness non lo manda.

## Regole comuni

- Basalt 0.12.0, stessa configurazione per tutti i bracci, corse contemporanee, ordine dei bracci invertito a ogni voce. Nessun confronto con i dati della 0.10.0.
- Stati, lavori e compiti sono fissati nello script prima di partire.
- Un esito positivo qui non accende niente di serie: apre solo la conferma su turni interi.
- Una corsa caduta per la rete si rifà e si conta; una corsa senza stesura entro 20 minuti resta e conta come persa.

## Prova 1. Ragionamento reso (`gemello`)

16 stati registrati, tutti fermi al passo prima della prima stesura (dopo lettura e piano). Lo stesso passo riparte due volte: `ora`, come oggi, e `reso`, con il ragionamento già fatto in `reasoning_content`. La corsa si ferma quando il modulo è scritto e si compila, poi decide il giudice nascosto. Al massimo 80 minuti.

| Esito | Quando |
|---|---|
| **GO** alla conferma | token mediani `reso`/`ora` ≤ 0,75 e coppie peggiorate non più di due oltre le migliorate; oppure migliorate meno peggiorate ≥ 5 con token ≤ 1,10 |
| **NO-GO** | peggiorate più di due oltre le migliorate; oppure token > 0,90 e migliorate meno peggiorate < 3 |
| **Incerto** | il resto: una sola replica |

## Prova 2. Revisore che ragiona (`revisore`)

12 lavori consegnati e sbagliati, 4 giusti. Il revisore dell'harness li rilegge a livello `ora` e `alto`. Ogni rilievo si verifica eseguendo il suo ingresso sulla consegna e sul riferimento. Circa 70 minuti.

| Esito | Quando |
|---|---|
| **GO** alla conferma | `alto` trova un difetto vero in almeno 4 lavori sbagliati in più, i rilievi falsi non superano quelli veri, mediana sotto i 6 minuti |
| **NO-GO** | meno di 2 lavori in più, oppure più rilievi falsi che veri |
| **Incerto** | il resto: una sola replica |

Relazione con E2, che è chiuso: qui non si verificano controesempi e non si aggiunge un passo. Si misura il revisore che c'è già, che finora ha sempre girato al livello minimo.

## Prova 3. Prima stesura (`stesura`)

8 compiti dalla richiesta alla prima stesura, tre bracci: `ora`, `massimo` (`xhigh`, 98.304 token), `meta` (temperatura 1,0, top-p 0,95, top-k 64). Circa 2 ore a replica.

| Esito, per ogni braccio contro `ora` | Quando |
|---|---|
| **Seconda replica** | migliorate meno peggiorate ≥ 3 su 8 e non meno stesure piene |
| **GO** alla conferma | sulle 16 coppie, migliorate meno peggiorate ≥ 5 |
| **NO-GO** | il resto |

`massimo` cambia insieme livello e tetto: con il tetto di oggi non ci starebbe.

## Prova 4. Arbitro, solo se resta tempo

Richiesta, un ingresso e due uscite diverse prese da due consegne registrate, una sola giusta. 40 domande, circa 45 minuti. Serve almeno l'80% di risposte giuste; il caso dà il 50%. Se passa, ha senso provare due stesure indipendenti confrontate su ingressi generati: nelle corse di dicembre, a seconda del compito, dal 28% all'85% degli errori di una consegna non c'è in un'altra dello stesso compito.

## Esame di Mistral 5 Nano (dopo la prova 3)

Richiesto da Filfar il 29/12/2026: revisore al posto di Glimmer, e se va bene anche autore o scambio dei ruoli. Il cambio di modello su PC91 lo fa lui. Prima dell'avvio gli si spiega.

Impostazioni: quelle della [scheda](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview), temperatura 1,0, top-p 1,0, min-p 0,005, livelli `low`, `high`, `max`. Il ragionamento non si spegne: [Basalt](https://github.com/jesdga95/basalt/blob/main/docs/models/mistral5.md) traduce `none` in `low`. L'harness non manda min-p: si controlla in `/props` che il server metta 0,005 da se'. `top_k` va a 0.

**Da revisore.** Gli stessi 16 lavori della prova 2, bracci `ora` (`low`) e `alto`, stessa verifica dei rilievi. Confronto con Glimmer `ora`: difetti veri in 6 lavori su 12, 12 rilievi veri e 5 falsi, 61 secondi.

Il braccio `alto` tiene `high` per tutto il sotto-turno (vedi la correzione alla prova 2): Mistral non accetta `medium`. La finestra e' quella del server, 131.072 token.

| Esito, per il braccio migliore | Quando |
|---|---|
| **GO** | difetti veri in almeno 9 lavori su 12, rilievi falsi non oltre i veri, mediana sotto i 6 minuti |
| **NO-GO** | non piu' di 6 lavori, oppure piu' rilievi falsi che veri |
| **Incerto** | 7 o 8 lavori: una sola replica |

**Da autore.** Gli stessi 8 compiti della prova 3, braccio `ora` (livello `high`), confronto a coppie con le stesure `ora` di Glimmer. Seconda replica se migliorate meno peggiorate e' almeno 3 su 8, come nella prova 3. Una prima stesura migliore non basta per sostituire Glimmer: servono i turni interi, quindi entra come terzo braccio nella conferma.

## Conferma

Le modifiche con GO, insieme, contro la configurazione di oggi: turni interi, 12 compiti, 2 ripetizioni, 2 bracci. Sono circa 12 ore e si fanno solo se Filfar le approva. Conta quanti turni passano tutto il giudice.

## Limiti

- La prima stesura è un indizio del risultato finale, non il risultato.
- Con 16 coppie si vedono solo effetti grandi. Fra corse uguali la varianza è alta: `acapo`, stessa configurazione, ha dato 1576, 1837 e 1838 prove su 1838.
- Il ragionamento reso allunga il prompt. Sui turni lunghi può far scattare prima la compattazione (98.304 token × 0,75): lo dirà solo la conferma.
- Gli stati vengono da corse su Basalt 0.10.0, ma tutti e due i bracci ripartono dallo stesso stato.

## Comandi

```
python scripts/prova_campagna.py gemello  --api http://HOST:8090 --image IMMAGINE --out CARTELLA --dati dif=... dif_mod=... dif_base=... e1=...
python scripts/prova_campagna.py revisore --api http://HOST:8090 --image IMMAGINE --out CARTELLA --dati dif=... dif_mod=... dif_base=...
python scripts/prova_campagna.py stesura  --api http://HOST:8090 --image IMMAGINE --out CARTELLA --rip 1
```

Si possono interrompere e riprendere. `--riepilogo` rilegge i risultati, `--a-secco` controlla gli stati senza modello.

## Esiti

### Prova 1, 29/12/2026, 12:44-13:23, commit 3114642: GO alla conferma

16 coppie, nessuna caduta. Mediana dei rapporti `reso`/`ora`: token 0,31, tempo fino alla stesura 0,19. Casi falliti: 5 coppie migliorate, 3 peggiorate, 8 pari. Stesure piene 8 -> 9. Quota media di casi falliti 0,068 -> 0,129.

La media peggiora per due crolli:

- `prestito_C`: 1173 -> 5 su 1173. Un nome non definito (`events`) fa fallire quasi ogni chiamata.
- `dif/3_interprete`: 55 -> 12 su 112. Il programma stampa anche la propria rappresentazione. La guardia di sintassi ha rifiutato tre stesure intere di circa 20.000 token l'una per una riga sbagliata (`return yield from`): il file rifiutato non resta sul disco e Glimmer lo riscrive da capo. Il contesto ha superato la soglia ed e' stato riassunto a meta' lavoro.

Tutti e due i difetti compaiono eseguendo il modulo, cosa che una prima stesura per costruzione non fa. La conferma su turni interi deve dire se vengono corretti, e deve contare quante volte scatta il riassunto.

### Prova 2, 29/12/2026, 13:38-14:23, commit 0f04ff6: NO-GO

Un primo avvio alle 13:26 e' stato scartato dopo 7 lavori: lo script lasciava al revisore i limiti di lettura di una finestra da 16k. I numeri qui sotto vengono dalla ripetizione, 32 riletture senza cadute.

| | `ora` (minimo) | `alto` |
|---|---|---|
| Lavori sbagliati in cui trova almeno un difetto vero, su 12 | 6 | 5 |
| Rilievi veri / falsi | 12 / 5 | 6 / 3 |
| Riletture concluse, su 16 | 10 | 9 |
| Mediana di tempo e di token | 61 s, 5.500 | 112 s, 11.800 |

`alto` finisce i 10 passi senza una conclusione in 7 riletture. Vero vuol dire che l'ingresso del rilievo da' un risultato sbagliato sulla consegna e giusto sul riferimento. Rilievi falsi di `ora`: due su `interprete`, uno su `3_lavori`, due su `2_magazzino` (il riferimento si comporta allo stesso modo o e' piu' lento). Di `alto`: `=Ab1` in `3_foglio`, `giorni=[]` in `2_difetti`, il tempo in `2_magazzino`.

**Correzione, 29/12/2026, 16:30.** Il braccio `alto` non era alto per tutto il sotto-turno: il ciclo abbassava il livello passo per passo e delle 159 chiamate 61 sono partite a `high`, 47 a `medium`, 51 a `low`. Il NO-GO vale per quella miscela, non per un revisore sempre a `high`. Lo script adesso tiene il livello fisso; il braccio `alto` di Glimmer va ripetuto. Il braccio `ora` non e' toccato (livello minimo a ogni passo), e nemmeno le prove 1 e 3, che giravano gia' a livello fisso.

Non previsto: anche al livello minimo una rilettura da capo trova un difetto vero in meta' dei lavori gia' consegnati, compreso un errore grave (`foglio`, valori vecchi in memoria). Quei turni avevano gia' avuto un revisore. I bracci insieme arrivano a 7 lavori su 12.

### Prova 3, 29/12/2026, 14:27-16:10, commit e5a0380: NO-GO per tutti e due i bracci

24 stesure, una replica, nessuna caduta e nessuna risposta tagliata. Casi giusti su totale:

| Compito | `ora` | `massimo` | `meta` |
|---|---|---|---|
| `foglio` | 461/465 | 216/465 | 136/465 |
| `lavori` | 30/36 | 30/36 | 35/36 |
| `regex` | 1538/1647 | 1054/1647 | 380/1647 |
| `borsa` | 487/531 | **531/531** | 282/531 |
| `versioni` | 4630/4766 | **4766/4766** | 4756/4766 |
| `orari` | **1191/1191** | 1152/1191 | **1191/1191** |
| `agenda` | **644/644** | **644/644** | 294/644 |
| `classifica` | **1261/1261** | **1261/1261** | **1261/1261** |

| Contro `ora` | `massimo` | `meta` |
|---|---|---|
| Migliorate / peggiorate / pari | 2 / 3 / 3 | 2 / 4 / 2 |
| Stesure piene (`ora` 3) | 4 | 2 |
| Quota media di casi falliti (`ora` 0,044) | 0,137 | 0,315 |
| Tempo e token, mediana dei rapporti | 1,16 e 1,18 | 1,03 e 0,97 |

Il criterio per una seconda replica era migliorate meno peggiorate almeno 3: `massimo` fa -1, `meta` -2. Livello e campionamento restano quelli di oggi.

`massimo` ha una stesura piena in piu', quindi con otto coppie non si puo' dire che sia peggiore: si puo' dire che non mostra il vantaggio che serviva. I crolli hanno spesso una causa sola: in `regex.meta` 641 casi falliscono perche' il programma chiama un metodo mai scritto (`_parse_scoped_group`), in `versioni.ora` tutti i 136 vengono dallo stesso confronto fra tipi diversi. Sono difetti che si vedono alla prima esecuzione, che in questa prova non c'e'.

### Esame di Mistral 5 Nano, 29/12/2026, 16:30-18:43, commit ff668fe: GO da revisore, NO-GO da autore

32 riletture e 8 stesure, nessuna caduta. Tutte le chiamate sono andate a `Mistral-5-Nano`; nel braccio `alto` il livello e' rimasto `high` a ogni passo. Rilievi verificati con la regola della prova 2: ingresso del rilievo eseguito sulla consegna e sul riferimento.

**Da revisore.**

| | Glimmer `ora` | Mistral `ora` (`low`) | Mistral `alto` (`high`) |
|---|---|---|---|
| Lavori sbagliati con un difetto vero, su 12 | 6 | **10** | 8 |
| Rilievi veri / falsi | 12 / 5 | 26 / 3 | 24 / 7 |
| Riletture concluse, su 16 | 10 | 16 | 14 |
| Mediana di tempo e di token | 61 s, 5.500 | 102 s, 19.800 | 221 s, 44.800 |

Il braccio migliore e' `ora`: 10 su 12, falsi sotto i veri, mediana sotto i 6 minuti. **GO** secondo la tabella scritta prima.

- Mistral trova un difetto in tutti e 6 i lavori in cui lo trovava Glimmer, piu' `1_foglio`, `2_lavori`, `3_lavori`, `1_csvmini`. Restano scoperti `1_difetti` e `2_formati`. Quattro coppie discordi tutte dalla stessa parte: p = 0,125, una replica sola. E' un'indicazione, non una prova.
- I difetti non pesano tutti uguale. Alcuni sono grossi (`SUM(DISTINCT)` che ignora `DISTINCT`, `quoting` ignorato in `csvmini`, la precedenza alla ripresa in `lavori`), altri minimi (`"12\n"` letto come numero, in tre lavori).
- Due rilievi veri sono in lavori che il giudice nascosto dava per giusti: un ordine che resta in attesa per sempre in `2_magazzino` e un lavoro che si chiama `None` in `2_lavori`. Il giudice ha dei buchi.
- Falsi di `ora`: `giorni=[]` in `1_difetti` e `2_difetti`, il tempo scaduto in `3_lavori`; il riferimento si comporta allo stesso modo. Falsi di `alto`: gli stessi tre, piu' quattro casi al limite delle date rappresentabili dove sbaglia anche il riferimento.
- Ragionare di piu' non aiuta nemmeno qui: `alto` costa il doppio e trova meno.
- Cambiare modello su PC91 e' costato circa 12 secondi (primo output di Glimmer dopo Mistral). Con un revisore diverso dall'autore si paga due volte a turno, piu' la rilettura del contesto dell'autore.

**Da autore.** Prima stesura, casi giusti:

| Compito | Glimmer `ora` | Mistral `ora` (`high`) |
|---|---|---|
| `foglio` | **461/465** | 363/465 |
| `lavori` | 30/36 | **33/36** |
| `regex` | **1538/1647** | 1150/1647 |
| `borsa` | **487/531** | 42/531 |
| `versioni` | 4630/4766 | **4766/4766** |
| `orari` | **1191/1191** | 0/1191 |
| `agenda` | **644/644** | 643/644 |
| `classifica` | 1261/1261 | 1261/1261 |

Migliorate 2, peggiorate 5, pari 1: -3, serviva +3. **NO-GO.** Tempo mediano 1,16 volte quello di Glimmer. Lo zero di `orari` e' un file di 18 righe lasciato a meta', che si compila ma non definisce la funzione: in un turno intero lo avrebbe ripreso. Senza `orari` il conto e' 2 a 4, l'esito non cambia. In `borsa` i casi piu' corti cadono tutti per lo stesso errore: la quantita' eseguita di chi era gia' sul libro resta a zero.

**Non previsto: le reti dell'autore parlano anche al revisore.** Il revisore deve scrivere prove che falliscono, ma quando una fallisce l'harness gli risponde "non e' finito, correggi con edit_file", e quando passano tutte "chiudi". Nelle 64 riletture dei due modelli il messaggio sul rosso arriva 23 volte. Mistral in piu' ragionamenti lo tratta come un'istruzione estranea da ignorare; in `2_lavori` a livello `high` ha ubbidito a "hai letto per 4 passi di fila, chiudi il punto con una nota" (`core/regia_pensiero.py`): ha chiuso con la nota, senza eseguire una prova, e la revisione risulta conclusa. Tutti e due i modelli hanno provato a correggere il codice, cosa che al revisore e' vietata (Glimmer 4 volte, Mistral 2). E' una modifica da provare: niente reti dell'autore dentro il sotto-turno del revisore.

### Prova 2 ripetuta a livello alto fisso, 29/12/2026, 18:43-19:33, commit ff668fe: incerto

16 riletture di Glimmer, tutte le 160 chiamate a `high`, nessuna caduta.

| | Glimmer minimo (`ora`) | Glimmer `high` fisso | Mistral `low` |
|---|---|---|---|
| Lavori sbagliati con un difetto vero, su 12 | 6 | 8 | 10 |
| Rilievi veri / falsi | 12 / 5 | 21 / 6 | 26 / 3 |
| Riletture concluse, su 16 | 10 | 12 | 16 |
| Mediana di tempo e di token | 61 s, 5.500 | 183 s, 23.400 | 102 s, 19.800 |

Due lavori in piu' del minimo: ne servivano quattro per il GO, meno di due per il NO-GO. Quindi incerto, e la tabella prevede una replica. Rispetto al braccio misto di prima (5 su 12) il livello fisso fa meglio, ma sono corse singole.

Rilievi falsi: `elimina_righe` oltre il bordo in `1_foglio`, i lavori che si aspettano a vicenda in `3_lavori`, la priorita' scritta come testo in `2_lavori`, `avanza(True)`, `avanza(1.5)` e il tempo in `2_magazzino`: il riferimento si comporta allo stesso modo, rifiuta l'ingresso o e' piu' lento. Anche Glimmer trova l'ordine bloccato per sempre in `2_magazzino`, che il giudice dava per giusto.

## Prova 5. Revisori su lavori nuovi (dopo la conferma)

Scritta il 29/12/2026 alle 19:50, con la conferma appena partita e nessun suo risultato visto. Vale come replica per Glimmer `high` e per Mistral `low`.

- **Lavori:** le consegne della conferma, bracci `oggi` e `leggero_senza_invito`, 12 compiti ciascuno: 24 lavori, gia' passati dal revisore del turno. Sbagliato vuol dire almeno un caso nascosto fallito.
- **Bracci:** Mistral `low`, Glimmer `high` fisso. Circa 2 ore.
- **Verifica:** la stessa della prova 2, a mano, senza guardare di chi e' il rilievo prima di averlo eseguito.

| Esito | Quando |
|---|---|
| **Mistral revisore, si prepara nell'harness** | difetti veri in almeno il 60% dei lavori sbagliati, falsi non oltre i veri, e non meno lavori di Glimmer `high` |
| **Glimmer `high`, si prepara nell'harness** | le stesse soglie, e almeno due lavori piu' di Mistral |
| **Resta il revisore di oggi** | il resto |

Se i lavori sbagliati sono meno di 10 si aggiungono quelli, cioe' i soli lavori sbagliati, degli altri due bracci (precisato alle 22:50, a conferma in corso e senza aver confrontato i bracci). Trovare non basta: chi passa si prova poi dentro turni interi, perche' il guadagno c'e' solo se l'autore corregge.

**Avvio.** Automatico, approvato da Filfar il 29/12 alle 22:44: parte solo se la conferma ha chiuso con FINE, senza turni non validi e con 48 turni finiti e giudicati. Prima tutte le riletture di Mistral, poi quelle di Glimmer, con le impostazioni dell'esame del 29/12:

```bash
python scripts/prova_campagna.py revisore --api http://HOST:8090 --image IMMAGINE --out CARTELLA --dati conferma=CONFERMA --bracci ora --modello Mistral-5-Nano --imposta temperature=1.0 top_p=1.0 top_k=0 num_ctx=131072
python scripts/prova_campagna.py revisore --api http://HOST:8090 --image IMMAGINE --out CARTELLA --dati conferma=CONFERMA --bracci alto
```

### Esito della prova 5, 30/12/2026, 03:06-05:33, commit 5de5f1d: Mistral passa

48 riletture, 24 a testa, nessuna caduta. I lavori sbagliati sono 14 su 24, quindi non si aggiunge niente. I rilievi sono stati eseguiti sulla consegna e sul riferimento prima di aprire la chiave con i nomi dei revisori.

| | Mistral `low` | Glimmer `high` fisso |
|---|---|---|
| Lavori sbagliati con un difetto vero, su 14 | **11** (79%) | 8 (57%) |
| Rilievi veri / falsi | 17 / 13 | 29 / 3 |
| Lavori giusti con soli rilievi falsi, su 10 | 3 | 0 |
| Riletture concluse, su 24 | 21 | 14 |
| Mediana di tempo | 150 s | 191 s |

- **Mistral:** passa le tre soglie (almeno il 60%, falsi non oltre i veri, non meno lavori di Glimmer). Con l'esame del 29/12 fa 21 lavori su 26.
- **Glimmer `high`:** non passa, si ferma sotto il 60%. Con la prova 2 ripetuta fa 16 su 26. Quando parla ha quasi sempre ragione e trova piu' difetti nello stesso lavoro, ma in 10 riletture su 24 finisce i passi senza una conclusione.
- **Insieme** arrivano a 12 lavori su 14. Restano fuori `agenda` e `difetti` in `leggero_senza_invito`.

**I falsi di Mistral sono cresciuti:** 13 su 30, contro 3 su 29 nell'esame. Sono `giorni=[]` e quattro casi al limite di date e durate in `difetti` (cinque in tutto), le tabulazioni fra i vincoli in `versioni` (tre righe, una causa sola), lo sconto zero in `cassa`, `sottoreti` di un indirizzo solo in `reti`, due casi in `lavori` dove il riferimento fa lo stesso, e in `foglio` un intervallo con gli spazi attribuito al punto sbagliato del codice. Falsi di Glimmer: `memoryview` in `binari` e la zona in `togli` di `reti`, che la richiesta esclude, e una larghezza di 23 cifre in `formati`.

Due rilievi veri sono in lavori che il giudice nascosto dava per giusti: il NaN con i bit persi in `binari` (Mistral) e l'ordine sbagliato di `spedisci` dopo una sostituzione in `magazzino` (Glimmer).

**Prossimo passo:** Mistral revisore dentro turni interi, con Glimmer che corregge. I falsi sono il rischio da misurare: tre lavori giusti su dieci riceverebbero una segnalazione sbagliata.
