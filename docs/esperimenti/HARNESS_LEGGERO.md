# L'harness leggero

Protocollo del 29 dicembre 2026, scritto prima di qualunque corsa. **Filfar ha approvato la conferma il 29 dicembre alle 19:37.** Gira su `main` del 29 dicembre (`6dc7867`), quella con il menu pulito.

## Da dove viene

L'esame delle funzioni del 29 dicembre ha guardato 89 turni di prova e 26 sessioni vere. Il danno viene da poche funzioni, e soprattutto da quello che l'harness toglie al modello. Filfar ha approvato cinque cambiamenti, più un sesto da misurare da solo.

| Cambiamento | Che cosa fa | Perché |
| --- | --- | --- |
| Ragionamento restituito | I passi del turno in corso tornano al modello con il loro ragionamento | Prova 1: 69% di token in meno alla prima stesura |
| Riscritture salvate | Un `write_file` con un errore di sintassi si salva, con l'errore segnalato. `edit_file` resta protetto | Un file da circa 1.000 righe riscritto tre volte |
| Niente controprove né regole senza test (già tolte da `main` il 29/12) | Spente | 65 attivazioni e nessun difetto; 2 turni migliorati e 3 peggiorati |
| Strumenti su misura | Via `esplora`, `lavoratore` e `simboli`; `sculta` e `manage_memory` solo se la conversazione ne parla | Mai usati da Glimmer, o in una sessione sola. Gli schemi scendono di circa 1.140 token |
| Ricontrollo permesso | Via dalle istruzioni «non ricontrollare una decisione già presa» | È il contrario di quello che si chiede a chi deve trovare i suoi errori |
| **Da solo:** niente invito a chiudere | Dopo una verifica verde il comando non dice più «chiudi adesso il turno» | 483 inviti in 88 turni. Glimmer chiude subito in 43 casi, 34 con il lavoro ancora sbagliato |

## Regola: nessun interruttore

Le varianti non sono impostazioni. Non stanno in `DEFAULTS`, nel menu o nel server: le accendono solo gli script di prova (`scripts/harness_leggero.py`). Quella che passa diventa il comportamento fisso, quella che non passa si toglie dal codice. Un test controlla che nessuna rientri nelle impostazioni.

## La conferma

Turni interi, dalla richiesta alla consegna, su 12 compiti. Dieci sono quelli dove a dicembre qualcosa falliva; `agenda` e `versioni` riuscivano sempre, e dicono solo se una variante rovina quello che funzionava. Fuori i quattro più lunghi, oltre 42 minuti di media: `sql`, `csvmini`, `interprete` e `decimali`.

Ogni compito gira in quattro modi, a rotazione:

| | Con l'invito a chiudere | Senza |
| --- | --- | --- |
| **Harness di oggi** | `oggi` | `oggi_senza_invito` |
| **Harness leggero** | `leggero` | `leggero_senza_invito` |

Così 48 turni bastano per due domande separate, ognuna con 24 coppie. `oggi` è `main` del 29 dicembre: le controprove non ci sono più in nessun braccio, quindi il fattore «leggero» misura gli altri quattro cambiamenti. In `oggi` il modello vede anche `sculta`, `processo` e `manage_memory`.

**Durata:** con i tempi di dicembre 14 ore e mezza, con un tetto di un'ora per turno. Le prime stesure della prova 3 hanno impiegato 0,79 volte il tempo di dicembre (mediana su cinque compiti), quindi la stima è di circa 12 ore.

### Criteri

Per ogni coppia si confronta la quota di casi nascosti falliti.

- **Harness leggero, passa se** migliorati meno peggiorati è almeno 5 su 24 e le consegne perfette non calano. Passa anche alla pari (differenza fra −2 e +4, consegne perfette non meno di prima) se il tempo mediano scende almeno del 20%: stesso risultato con meno codice e meno attesa.
- **Senza invito, passa se** migliorati meno peggiorati è almeno 5 su 24, le consegne perfette non calano, i turni che non chiudono da soli crescono al massimo di uno e i passi mediani al massimo del 20%.
- **Non passa** in tutti gli altri casi. Con un esito non passato per l'harness leggero, i quattro cambiamenti si provano uno alla volta prima di toglierli.

Cinque su 24 non è una prova statistica: con metà delle coppie pari, il caso da solo lo supera circa una volta su dieci. È la soglia per adottare una semplificazione, non per dichiarare un effetto.

## Comandi

```
python scripts/prova_campagna.py conferma --api http://10.0.48.135:8090 --image IMMAGINE --out CARTELLA
python scripts/prova_campagna.py conferma --riepilogo --out CARTELLA
```

La corsa si può fermare e riprendere: i turni già finiti non si rifanno.

## Esiti

Ancora nessuno.
