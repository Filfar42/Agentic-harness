# Benchmark offline

IC 95% con bootstrap per turno. Holdout aperto una volta, dopo il commit dei criteri (`f91ca0e`).

## Accuratezza sull'holdout

| Compito | Piu' frequente | Regole | Bigramma | Lineare | Esito |
|---|---|---|---|---|---|
| Mossa successiva (2.177) | 28,6% | 47,0% [38,9-55,6] | 51,3% [43,9-57,2] | 49,4% [43,1-57,9] | non passa |
| Passo leggero (2.177) | 59,0% | 46,1% | 57,3% | 63,2% [59,9-66,9] | non passa |
| Contesto da tenere (940) | 82,1% | 76,2% [65,0-79,5] | - | 89,3% [74,5-93,0] | passa la copertura, non la soglia sull'IC |
| Triage degli errori (128) | 77,3% | 28,1% | - | 81,3% [72,0-88,0] | non passa |

Sullo sviluppo il contesto diceva il contrario: regole 78,5%, lineare 74,1%.

| Compito, lineare | Coperti a precisione 80% | Coperti a precisione 90% | ECE | AUC | Costo |
|---|---|---|---|---|---|
| Mossa successiva | 12,7% | 1,0% | 0,035 | - | 13 µs |
| Passo leggero | 4,0% | 0% | 0,031 | 0,65 | 5 µs |
| Contesto da tenere | 100% | 97,3% | 0,100 | 0,82 | 3 µs |
| Triage degli errori | 100% | 28,9% | 0,085 | - | 9 µs |

La copertura del contesto va letta con prudenza: rispondere sempre "serve" copre gia' il 71% a precisione 90%.

## Riflessi, strumenti, file

| Candidato | Sviluppo | Holdout | Soglia | Esito |
|---|---|---|---|---|
| Verifica automatica, vale solo se identica | -0,5% [-1,4, +0,2] | -1,1% [-1,9, -0,5] | sopra 0 | non passa |
| La stessa, se bastasse qualunque verifica | +3,9% [2,6, 5,2] | +6,5% [4,4, 8,6] | - | ipotesi ottimista |
| Spunta del piano senza pensiero | 0,5% | 0,6% | 3% | non passa |
| Turni in cui la regola toglie uno strumento usato | 13 su 109 | 5 su 27 | al massimo 1% | non passa |
| File successivo, primo indovinato | 63% | 50% [39-70] | - | nessuna azione utile |
| File successivo, nei primi tre | 85% | 76% | - | nessuna azione utile |

La prelettura dei file nominati nella richiesta **non e' misurata bene**: il primo passo di un turno non ha un
tempo di generazione registrato. Sull'holdout toglierebbe 19 passi iniziali; quanto tempo valgano non si sa.

## Riuso del prompt (Glimmer, 1.148 chiamate, tutte le sessioni)

| Misura | Valore |
|---|---|
| Token di prompt dalla cache | 40% |
| Passi con in cache solo la testa | 66% |
| Passi con cache vuota | 20% |
| Costo di lettura | 0,229 ms per token |
| Tetto se si rileggessero solo i token nuovi | 53% del tempo del modello principale [45-62] |

Il tetto suppone che il prompt cresca solo in coda. Oggi l'harness ne riscrive la fine a ogni passo. Il 20/12 si
era provato a tenere la coda in cronologia: la cache funzionava, ma il prompt arrivava a 226.000 token.

## Rifare i numeri

```powershell
python scripts/decisioni/estrai.py --sessioni chat_sessions --prove <cartelle delle corse> --out dati_decisioni
python scripts/decisioni/profila.py dati_decisioni --parte sviluppo
python scripts/decisioni/costi.py --sessioni chat_sessions --dati dati_decisioni
python scripts/decisioni/banco.py dati_decisioni --compito prossima_mossa
python scripts/decisioni/riflessi.py dati_decisioni
python scripts/decisioni/strumenti.py dati_decisioni
python scripts/decisioni/famiglie.py dati_decisioni --sessioni chat_sessions
python scripts/decisioni/peso_contesto.py dati_decisioni
```

Le corse giudicate stanno in una cartella temporanea di questo PC. Se viene pulita, il dataset non si rigenera
per intero: restano `dati_decisioni/` su questo PC e gli aggregati nel repository.

Dal vivo: `scripts/ab_affidabilita.py --scelte-a ... --scelte-b ...`, con `ombra`, `verifica`, `strumenti`.
**Non ancora lanciato.**
