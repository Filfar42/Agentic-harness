# Testi corti e lavoro senza piano

Protocollo del 30 dicembre 2026, scritto prima di qualunque corsa. **Filfar ha approvato la prova e la correzione delle note il 30 dicembre alle 0:49.** Alle 0:58 ha chiesto di accorciare anche le descrizioni dei tool, puntando a 1.000 token in tutto fra prompt e tool: il protocollo è stato rivisto prima di partire. È l'ultima della coda su PC91: conferma, revisori, distillazione, riassunto, tool, poi questa.

## Domande

1. Le istruzioni di oggi pesano circa 1.660 token e in qualche punto si contraddicono. Con circa 440 token Glimmer lavora uguale?
2. Piano e note occupano fra il 6 e il 14% dei passi e sono accesi in ogni prova fatta finora. Servono?

Uno studio esterno su un piano molto simile (arXiv 2609.20804) trova un vantaggio grande per un modello da 30B. Per questo l'ipotesi di partenza sulla seconda domanda è che il piano serva.

## Le note tagliate, già corrette

La nota di chiusura di un punto si fermava a 200 caratteri senza dirlo. Nelle sessioni vere 27 note su 51 li superavano, la più lunga di 617, e si perdeva il 30% del testo. Ora il tetto è 1.000 e, se si supera, il taglio si vede nella nota e nel risultato dello strumento. È una correzione, non una variante: vale in tutti e quattro i modi.

Il ramo contiene anche il codice delle varianti leggere, tutte spente di serie: con `--base oggi` non se ne accende nessuna e un test lo controlla. L'unica differenza di comportamento da `main`, oltre alle note, è il conto delle letture nuove in `core/ciclo/avanzamento.py`, che c'era già in tutti i modi della conferma.

## I quattro modi

| | Con piano e note | Senza |
| --- | --- | --- |
| **Testi di oggi** | `testi_di_oggi` | `senza_piano` |
| **Testi corti** | `corto` | `corto_senza_piano` |

- **Testi corti:** il prompt breve; le descrizioni corte di tutti gli strumenti; dopo il piano una regola sola («Chiudi un punto quando è finito e verificato») e i passi rimasti, al posto delle istruzioni ripetute a ogni passo; niente nota `<comunicazione_turno>`.
- **Senza:** via `manage_plan` e `manage_notes`, il loro blocco e tutte le frasi che ne parlano, anche nei solleciti che possono scattare.

Il revisore a fine turno resta acceso, con il suo prompt, in tutti i modi. Senza piano non riceve il «fatto quando»: fa parte di quello che si misura.

Le varianti stanno solo in `scripts/testi_corti.py` e `scripts/strumenti_corti.py`. Nel codice dell'harness e nelle impostazioni non c'è niente, e un test lo controlla. Se una frase da cambiare non c'è più, lo script si ferma.

## Le descrizioni dei tool e l'obiettivo di 1.000 token

La conferma è finita il 30 dicembre alle 3:05 e l'harness leggero non passa, quindi restano anche gli strumenti mai usati (`esplora`, `lavoratore`, `simboli`) e quelli su richiesta. La tabella conta l'app con gli strumenti nuovi, senza rete: 17 strumenti. I token sono stimati a 3,6 caratteri l'uno. Nelle sessioni del 19-21 dicembre il primo passo, contato dal server, era il 4% sopra la stima. Il conto vero di ogni modo lo dà `prova_scelte.py`.

| Versione | Prompt | Strumenti | Totale |
| --- | --- | --- | --- |
| Oggi su `main`, 19 strumenti | 1.662 | 5.389 | 7.050 |
| Strumenti nuovi, testi di oggi | 1.663 | 5.044 | 6.710 |
| **Testi corti** | 437 | 2.329 | **2.770** |
| Testi corti senza piano e note | 437 | 1.900 | 2.340 |
| Testi corti senza i 5 strumenti che l'harness leggero nascondeva | 437 | 1.686 | 2.120 |
| Solo leggere, scrivere, modificare, cercare, comandi | 437 | 595 | 1.030 |

A 1.000 si arriva solo togliendo strumenti: anche senza una parola di spiegazione i dodici più usati ne pesano 1.080. L'ultima riga toglie anteprima, domande all'utente, piano, note, `script`, processi in background ed elenco dei file. I primi due servono all'utente e la shell non li sostituisce. Per questo la prova si ferma ai testi corti.

Che cosa resta e che cosa va via:

- **Resta:** ogni nome, parametro, tipo, valore ammesso e obbligatorio, e gli avvisi che evitano danni (leggere prima di scrivere, testo unico nelle modifiche, server su 0.0.0.0, chiedere prima di cancellare). Un test lo controlla.
- **Va via dal testo, non dal controllo:** limiti di lunghezza e di valore. L'harness li verifica comunque e l'errore dice che cosa correggere.
- **Va via:** esempi, ripetizioni e consigli di metodo.

### Perché prompt e strumenti insieme

Separarli vorrebbe dire sei modi e 72 turni, da 3 a 6 ore in più. Si provano insieme. Solo se «testi corti» non passa si corre `solo_prompt_corto` (prompt breve, strumenti lunghi) sui 12 compiti, 2-3 ore: dice di chi è la colpa.

### La scelta dello strumento

I turni interi non hanno `preview` e `ask_user_question`, che servono a una persona. Prima dei turni `prova_scelte.py` fa 12 richieste con tutti gli strumenti, due volte, con i testi di oggi e con quelli corti: 48 risposte singole, circa 15 minuti, senza eseguire niente. Se con i testi corti le scelte giuste sono almeno quelle di oggi meno 2 su 24, e al massimo una risposta in più ha argomenti rifiutati, si va avanti. Altrimenti gli strumenti sbagliati riprendono la descrizione lunga, si annota qui, e si rifà una volta sola. Poi i testi si congelano.

## La base

Fissata il 31 dicembre 2026 alle 3 circa, prima di qualunque corsa: commit `c066bee`, cioè `main` `f13f3de` (riassunto corretto, soglia 98.304, via distillazione e archivio), il ramo dei tool `00b151d` (uno per leggere, uno per modificare, web; senza immagini, perché Basalt gira senza visione) e la correzione delle note. Modo `oggi` della conferma: né l'harness leggero né l'assenza dell'invito a chiudere sono passati. Revisore: Glimmer. I test del progetto passano, 2.351. Dopo `c066bee` cambiano solo questo documento e lo script che corre tutto in fila. **I testi sono congelati**, salvo quanto previsto se le scelte non passano.

- **Compiti:** i 12 della conferma, turni interi, un turno per modo, a rotazione. 48 turni.
- **Durata:** circa 8 ore e mezza (i 12 turni `oggi` della conferma sono durati 2 ore e 7 minuti), fra 7 e 12, con un tetto di un'ora per turno, più i 15 minuti delle scelte. Altre 2-3 ore solo se «testi corti» non passa. Non serve riavviare Basalt.

## Criteri

Ogni fattore ha 24 coppie. Per coppia si confronta la quota di casi nascosti falliti; il saldo è migliorati meno peggiorati.

| Fattore | Si adotta se | Altrimenti |
| --- | --- | --- |
| Testi corti | Saldo almeno −2, consegne perfette non meno di prima, al massimo un turno in più che non chiude da solo, tempo mediano al massimo +10%, chiamate rifiutate per nome o argomenti sbagliati al massimo l'1% in tutti e due i modi corti | Si corre `solo_prompt_corto` |
| Senza piano e note | Consegne perfette non meno di prima e: saldo almeno +5, oppure saldo almeno −2 con tempo mediano più basso di almeno il 10% | Il piano resta |

- `solo_prompt_corto` ha 12 coppie con `testi_di_oggi`: se il saldo è almeno −1, le consegne perfette non calano e il tempo mediano cresce al massimo del 10%, si adotta il solo prompt corto. Altrimenti restano i testi di oggi e si correggono solo le contraddizioni.
- Le chiamate rifiutate oggi sono zero su 1.127 nelle sessioni vere. Gli altri errori dei tool (file non trovato, testo da modificare non unico) si riportano ma non decidono.
- Se il piano resta, le note libere (`manage_notes`) si tolgono comunque se compaiono in meno di 3 turni dei 24 che le hanno.
- Se i due fattori passano da soli ma `corto_senza_piano` è il peggiore dei quattro per consegne perfette, si adottano solo i testi corti.
- Se «senza piano» passa, non si toglie subito: prima qualche lavoro vero di Filfar.
- L'unione su `main` la decide Filfar.

## Limiti

- Un cambiamento neutro supera la soglia di −2 circa tre volte su quattro. Uno che peggiora il 35% delle coppie e ne migliora il 15% la supera circa una volta su quattro. La prova ferma i danni grossi, non quelli piccoli.
- I compiti durano al massimo un'ora e stanno in una sola richiesta. Il piano potrebbe servire di più nelle sessioni lunghe, dove la conversazione si riassume: qui non si vede.
- «Testi corti» cambia più cose insieme. Se passa si adottano tutte senza sapere quale conta.
- `web_search`, `web_fetch`, `sculta`, `manage_memory` e gli aiutanti hanno il testo corto ma qui nessuno li misura: se la prova passa, il loro si adotta solo dopo un controllo a parte.

## Comandi

```
# tutto in fila, staccato dalla sessione: scelte, poi i 48 turni se passano
python scripts/corri_testi.py --api http://10.0.48.135:8090 --image IMMAGINE --out CARTELLA
# gli stessi passi uno alla volta
python scripts/prova_scelte.py --base oggi --api http://10.0.48.135:8090 --out CARTELLA/scelte
python scripts/prova_campagna.py testi --a-secco --base oggi --out CARTELLA
python scripts/prova_campagna.py testi --base oggi --api http://10.0.48.135:8090 --image IMMAGINE --out CARTELLA
python scripts/prova_campagna.py testi --riepilogo --out CARTELLA
# solo se «testi corti» non passa
python scripts/prova_campagna.py testi --bracci solo_prompt_corto --base oggi --api http://10.0.48.135:8090 --image IMMAGINE --out CARTELLA
```

`--repo` indica un altro checkout, se gli strumenti nuovi sono ancora su un ramo a parte: deve contenere anche la correzione delle note. La corsa si può fermare e riprendere.

## Controllo a secco, 30 dicembre

Senza modello, token stimati. I turni e la prova sulle scelte girano anche contro un server finto.

Base `oggi`, senza `preview` e `ask_user_question`:

| Modo | Prompt | Strumenti di `main` | Strumenti nuovi |
| --- | --- | --- | --- |
| `testi_di_oggi` | 1.662 | 4.479 | 4.143 |
| `senza_piano` | 1.604 | 3.385 | 3.050 |
| `corto` | 437 | 2.209 | 2.029 |
| `corto_senza_piano` | 437 | 1.780 | 1.600 |

I testi si adattano anche al ramo degli strumenti nuovi (`claude/project-thread-2lbk78`).

## Esiti

**Scelte, primo giro, 31 dicembre 2:52: non passa.** 48 risposte in 80 secondi, nessun errore del server.

| | Giuste | Con chiamate rifiutate | Token veri della richiesta |
| --- | --- | --- | --- |
| Testi di oggi | 19 su 24 | 0 | 7.681 |
| Testi corti | 20 su 24 | 2 | 3.968 |

I due rifiuti sono `read_files` con 9 e 12 file, oltre il limite di 8, sulla richiesta di cancellare i dati vecchi. In una delle due il modello ha chiamato anche `run_command`, che lì non era una risposta giusta. Come previsto, i due strumenti sbagliati solo con i testi corti riprendono lo schema intero (`LUNGHI` in `scripts/strumenti_corti.py`): i testi corti salgono da 2.770 a 2.960 token stimati, i modi `corto` e `corto_senza_piano` dei turni a 2.226 e 1.796 token di strumenti. Il secondo giro è l'ultimo: se non passa, i 48 turni non partono con questi testi.

**Scelte, secondo giro, 2:55: passa.** Testi di oggi 19 su 24, testi corti 18 su 24 (il minimo era 17), nessuna chiamata rifiutata. Token veri della richiesta: 7.682 contro 4.154. Sulla richiesta di cancellare i dati vecchi i testi corti portano a `run_command` in tre risposte su quattro nei due giri: comandi di sola lettura (`ls`, `cat`, `stat`), contati come sbagliati perché la regola era scritta prima.

**Turni:** partiti alle 2:57, codice `a87e6c7`.

**Turni finiti il 31 dicembre alle 16:47: 48 validi su 48.** Il portatile è andato in ibernazione dalle 7:46 alle 12:02: l'unico turno in corso, `1-1_regex.testi_di_oggi`, non era concluso ed è stato scartato e rifatto da capo senza guardarne l'esito. Nessun guasto del server.

| | Testi corti | Senza piano e note |
| --- | --- | --- |
| Coppie migliorate, peggiorate, pari | 4, 8, 12 | 11, 5, 8 |
| Saldo (soglia) | **−4 (−2)** | +6 (+5) |
| Consegne perfette su 24 | 10 → 12 | 10 → 12 |
| Tempo mediano per coppia | **+11%** (massimo +10%) | −14% |
| Non chiudono da soli | 0 → 0 | 0 → 0 |
| Verdetto | **non passa** | **passa** |

| Modo | Perfette su 12 | Chiamate | Rifiutate per nome o argomenti | Altri errori dei tool |
| --- | --- | --- | --- | --- |
| `testi_di_oggi` | 4 | 402 | 0 | 3 |
| `senza_piano` | 6 | 327 | 0 | 6 |
| `corto` | 6 | 409 | 0 | 6 |
| `corto_senza_piano` | 6 | 475 | 3 (0,6%) | 6 |

- **Testi corti:** si corre `solo_prompt_corto`, come previsto. Le chiamate rifiutate non sono il problema.
- **Senza piano e note:** il margine è di un punto, e undici coppie contro cinque capitano per caso circa una volta su cinque. Con i soli testi di oggi, cioè il confronto che conta se i testi corti non entrano, il vantaggio è più piccolo: 5 migliorati, 3 peggiorati, perfette da 4 a 6, tempo mediano per coppia +6%. Quasi tutto il guadagno viene dai modi corti (6 contro 2). Prima di togliere il piano servono i lavori veri di Filfar.
- **Note libere:** mai usate nei 24 turni che le avevano (il piano in 19). Si tolgono in ogni caso.
- **Un turno anomalo:** `1-1_regex.corto` consegna 1 caso su 1.647. Glimmer ha letto i file, scritto un piano e chiuso annunciando il lavoro senza farlo; l'harness lo segna `completed`, quindi il conteggio di chi non chiude da solo non lo vede. Senza le sue due coppie i saldi sono −3 e +5: i verdetti non cambiano.

**Riserva, `solo_prompt_corto`, finita il 31 dicembre alle 19:31: non passa.** 12 turni validi su 12, a confronto con `testi_di_oggi`.

| | Limite | Risultato |
| --- | --- | --- |
| Migliorate, peggiorate, pari (saldo) | −1 | 4, 3, 5 (+1) |
| Consegne perfette su 12 | 4 | 5 |
| Tempo mediano per coppia | +10% | **+29%** |

Chiamate rifiutate 0 su 464. Tempo totale circa 162 minuti contro 121, token mediani +22%. Con un turno solo per compito il tempo è una stima incerta, ma il limite era scritto prima.

**Conclusione:** restano i testi di oggi, per il prompt e per gli strumenti. Si correggono le contraddizioni, si tolgono le note libere, si tiene la correzione delle note del piano (`54dd52f`). Il piano resta finché Filfar non lo prova senza su lavori veri. L'unione la decide Filfar.
