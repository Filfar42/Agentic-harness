# Testi corti e lavoro senza piano

Protocollo del 30 dicembre 2026, scritto prima di qualunque corsa. **Filfar ha approvato la prova e la correzione delle note il 30 dicembre alle 0:49.** È l'ultima della coda su PC91: conferma, revisori, distillazione, riassunto, tool, poi questa.

## Domande

1. Le istruzioni di oggi pesano circa 1.660 token e in qualche punto si contraddicono. Con circa 440 token Glimmer lavora uguale?
2. Piano e note occupano fra il 6 e il 14% dei passi e sono accesi in ogni prova fatta finora. Servono?

Uno studio esterno su un piano molto simile (arXiv 2609.20804) trova un vantaggio grande per un modello da 30B. Per questo l'ipotesi di partenza sulla seconda domanda è che il piano serva.

## Le note tagliate, già corrette

La nota di chiusura di un punto si fermava a 200 caratteri senza dirlo. Nelle sessioni vere 27 note su 51 li superavano, la più lunga di 617, e si perdeva il 30% del testo. Ora il tetto è 1.000 e, se si supera, il taglio si vede nella nota e nel risultato dello strumento. È una correzione, non una variante: vale in tutti e quattro i modi.

## I quattro modi

| | Con piano e note | Senza |
| --- | --- | --- |
| **Testi di oggi** | `testi_di_oggi` | `senza_piano` |
| **Testi corti** | `corto` | `corto_senza_piano` |

- **Testi corti:** il prompt breve; dopo il piano una regola sola («Chiudi un punto quando è finito e verificato») e i passi rimasti, al posto delle istruzioni ripetute a ogni passo; descrizione di `manage_plan` allineata; niente nota `<comunicazione_turno>`.
- **Senza:** via `manage_plan` e `manage_notes`, il loro blocco e tutte le frasi che ne parlano, anche nei solleciti che possono scattare.

Il revisore a fine turno resta acceso, con il suo prompt, in tutti i modi. Senza piano non riceve il «fatto quando»: fa parte di quello che si misura.

Le varianti stanno solo in `scripts/testi_corti.py`. Nel codice dell'harness e nelle impostazioni non c'è niente, e un test lo controlla. Se una frase da cambiare non c'è più, lo script si ferma.

## La base

Si parte dal codice che esce dalle prove precedenti: il modo della conferma che ha vinto (`--base`), con gli strumenti nuovi e il riassunto nuovo se sono passati. Prima della prima corsa si scrive qui sotto il commit e si congelano i testi. Dopo non si toccano più.

- **Compiti:** i 12 della conferma, turni interi, un turno per modo, a rotazione. 48 turni.
- **Durata:** da 7 a 12 ore, con un tetto di un'ora per turno. Non serve riavviare Basalt.

## Criteri

Ogni fattore ha 24 coppie. Per coppia si confronta la quota di casi nascosti falliti; il saldo è migliorati meno peggiorati.

| Fattore | Si adotta se | Altrimenti |
| --- | --- | --- |
| Testi corti | Saldo almeno −2, consegne perfette non meno di prima, al massimo un turno in più che non chiude da solo, tempo mediano al massimo +10% | Restano i testi di oggi e si correggono solo le contraddizioni |
| Senza piano e note | Consegne perfette non meno di prima e: saldo almeno +5, oppure saldo almeno −2 con tempo mediano più basso di almeno il 10% | Il piano resta |

- Se il piano resta, le note libere (`manage_notes`) si tolgono comunque se compaiono in meno di 3 turni dei 24 che le hanno.
- Se i due fattori passano da soli ma `corto_senza_piano` è il peggiore dei quattro per consegne perfette, si adottano solo i testi corti.
- Se «senza piano» passa, non si toglie subito: prima qualche lavoro vero di Filfar.
- L'unione su `main` la decide Filfar.

## Limiti

- Un cambiamento neutro supera la soglia di −2 circa tre volte su quattro. Uno che peggiora il 35% delle coppie e ne migliora il 15% la supera circa una volta su quattro. La prova ferma i danni grossi, non quelli piccoli.
- I compiti durano al massimo un'ora e stanno in una sola richiesta. Il piano potrebbe servire di più nelle sessioni lunghe, dove la conversazione si riassume: qui non si vede.
- «Testi corti» cambia più cose insieme: se passa o no, non si sa quale sia stata.

## Comandi

```
python scripts/prova_campagna.py testi --a-secco --base MODO --out CARTELLA
python scripts/prova_campagna.py testi --base MODO --api http://10.0.48.135:8090 --image IMMAGINE --out CARTELLA
python scripts/prova_campagna.py testi --riepilogo --out CARTELLA
```

`--repo` indica un altro checkout, se gli strumenti nuovi sono ancora su un ramo a parte: deve contenere anche la correzione delle note. La corsa si può fermare e riprendere.

## Controllo a secco, 30 dicembre

Senza modello, token stimati. I quattro turni interi sono stati provati anche contro un server finto.

| Modo | Prompt | Strumenti, base `oggi` | Strumenti, base `leggero` |
| --- | --- | --- | --- |
| `testi_di_oggi` | 1.662 (1.641 con `leggero`) | 4.479 | 3.337 |
| `senza_piano` | 1.604 (1.582) | 3.385 | 2.244 |
| `corto` | 437 | 4.415 | 3.274 |
| `corto_senza_piano` | 437 | 3.385 | 2.244 |

I testi si adattano anche al ramo degli strumenti nuovi (`claude/project-thread-2lbk78`).

## Esiti

Ancora nessuno.
