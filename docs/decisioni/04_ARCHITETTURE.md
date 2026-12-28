# Architetture

| | Architettura | Stato |
|---|---|---|
| A | Glimmer decide tutto | baseline, invariata |
| B | Prima il codice deterministico | fatta: verifica automatica, strumenti del turno |
| C | Strato appreso | fatto offline con il classificatore lineare |
| D | Encoder condiviso con piu' teste | progettata, **non eseguita**: servono pesi e runtime |
| E | Cascata con astensione | contratto fatto e provato; gradini neurali **non eseguiti** |

```mermaid
flowchart LR
  S[Fatti gia' noti all'harness] --> R[Regole]
  R -- sicure --> V[Controllo: classi ammesse, probabilita' valide]
  R -- si astengono --> C[Classificatore]
  C -- sicuro --> V
  C -- si astiene --> P[Piccolo LLM, opzionale]
  P -- sicuro --> V
  P -- astenuto, guasto o fuori tempo --> G[Glimmer, come oggi]
  V -- valida --> A[Azione]
  V -- non valida --> C
  A --> Z[Permessi, sandbox e guardie di sempre]
  G --> Z
```

## Il contratto (`core/decisioni/strato.py`)

- **Ingresso:** pochi fatti gia' noti. Mai la conversazione.
- **Uscita:** `Decisione` con scelta, confidenza, fonte, tempo e motivi degli scarti; oppure astenuta.
- **Guasti:** eccezione, tempo scaduto, classe inventata o probabilita' non valide contano come astensione.
  Dopo tre guasti di fila il decisore si spegne per quel turno.
- **Sicurezza:** permessi, sandbox e guardie sui comandi non passano da qui e non si possono scavalcare.

## Gli interruttori, tutti spenti di serie

| Impostazione | Cosa fa |
|---|---|
| `decisioni_ombra` | prevede la mossa e annota se Glimmer la fa; il turno non cambia |
| `verifica_automatica` | dopo una scrittura rilancia l'ultimo test, lint o controllo di sintassi gia' lanciato nel turno |
| `strumenti_essenziali` | per tutto il turno nasconde gli strumenti di nicchia che la richiesta non nomina |

La verifica automatica passa da `dispatch`, quindi con le stesse guardie e la stessa sandbox. Rilancia solo
comandi su una riga senza operatori di shell, che non riparano file e durano al massimo 20 secondi. L'esito
entra nel registro delle verifiche: un rosso resta rosso.

## Scegliere lo strumento con un modello dedicato, o mostrarne meno al principale?

Nessuna delle due conviene qui. Il modello dedicato risparmierebbe al massimo il 2,4% del tempo. Mostrarne meno
taglia 2.400 token di schema, ma quei token stanno nella parte del prompt quasi sempre in cache: il
guadagno e' circa lo 0,9%, e in 5 turni su 27 sarebbe sparito uno strumento poi usato.
