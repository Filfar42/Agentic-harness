# Dataset

`scripts/decisioni/estrai.py` legge le conversazioni salvate e le corse giudicate, senza chiamare modelli.
Scrive in `dati_decisioni/`, **ignorata da git**: contiene testo vero. Le stringhe che sembrano credenziali
vengono mascherate. Nel repository ci sono solo aggregati.

| Parte | Famiglie | Turni | Passi | Chiamate |
|---|---|---|---|---|
| Sviluppo | 19 | 109 | 3.678 | 3.675 |
| Holdout: scadenze, regex, lavori, csvmini | 4 | 27 | 2.177 | 2.462 |

**Divisione.** Per famiglia intera, decisa prima di vedere risultati, cosi' passi dello stesso compito non stanno
da due parti. La convalida sullo sviluppo lascia fuori una famiglia alla volta.

**Record per passo.** Mossa, strumento, argomenti, bersagli, esito, durata, secondi di generazione, caratteri di
pensiero, risposta e argomenti, solleciti dell'harness, posizione, e se il bersaglio era noto un passo prima.

| Compito | Etichetta | Quanto e' affidabile |
|---|---|---|
| Mossa successiva | quella fatta da Glimmer | esatta, ma e' accordo e non correttezza |
| Passo leggero | meno di 800 caratteri generati | esatta |
| Contesto da tenere | lo stesso file viene riletto dopo 3 passi | buona; non vede l'uso a memoria |
| Triage degli errori | cosa ha rimesso verde lo stesso comando entro 6 passi | debole: "cambia" raccoglie anche i casi ambigui |
| Successo del turno | giudice nascosto, 55 corse | la migliore, ma sono poche |

**Mancano:** esempi di "riprova" (uno solo), di delega (tre turni) e di scelte buone diverse da quella di Glimmer.
Per questo un fine-tuning oggi imparerebbe a imitare Glimmer, errori compresi. Non e' motivato.

**In futuro.** Con `decisioni_ombra` acceso ogni turno aggiunge righe in `chat_sessions/.decisioni/`: solo
categorie, confidenza e tempi.
