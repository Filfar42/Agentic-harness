# Riassunto della cronologia: che cosa fa oggi e se serve ancora

Esame del 29/12/2026, senza chiamate ai modelli: codice (`core/compaction.py`,
`core/ciclo/cronologia.py`), 98 riassunti registrati nelle sessioni vere (41 con
Glimmer, 37 con qwen4, 20 con il modello precedente) e una simulazione del codice di oggi su
84 conversazioni registrate, con un riassuntore finto.

## Quando scatta

- Con il tetto delle impostazioni di Filfar (98.304) i tre turni che lo hanno
  raggiunto dal 20/12 avevano prompt fra 83 e 96 mila token.
- Con il valore di serie (32.768) scatta di continuo: 28 conversazioni su 84 nella
  simulazione, contro 0 su 84 a 98.304 senza ragionamento reso.
- Conferma in corso: nessun riassunto nei primi 29 turni. Prompt massimo 70 mila
  token con l'harness di oggi, 89 mila con quello leggero, che rende il
  ragionamento: il margine li' e' sottile. La simulazione con il ragionamento reso
  supera il tetto in 47 conversazioni su 84, quindi stima piu' di quanto si vede.

## Fallimenti

- 20/12, prima della PR 26: cinque riassunti su cinque tagliati a 1.200 token e
  buttati, prompt salito fino a 63 mila.
- Dopo la PR 26: 20 chiamate, una sola tagliata, e la ripresa con il tetto pieno e'
  riuscita. La correzione si e' vista funzionare dal vivo.
- Un turno del 20/12 e' finito con HTTP 400 subito dopo un riassunto. La causa era la
  coda persistente, tolta lo stesso giorno. Nella simulazione 167 riassunti, nessuna
  cronologia rotta.
- I 18 riassunti di fila del 20/12, con il prompt fino a 235 mila token, vengono dalla
  stessa coda persistente.

## Che cosa si perde

- Chi riassume vede il 5,7% dei caratteri del tratto tolto (287 mila su 5 milioni).
  Il contenuto dei file si puo' rileggere dal disco. Il ragionamento (365 mila
  caratteri in 36 riassunti) non arriva mai a chi riassume.
- Restano alla lettera le richieste dell'utente. Piano e note stanno altrove.
- Vincoli e punti aperti sono scritti due volte nello stesso messaggio: il 27% del
  testo e' una ripetizione.
- Gli errori si trascinano: "senza affidarsi alla memoria delle letture compattate",
  nato in un riassunto, e' rimasto fra i punti aperti in 13 riassunti su 14 della
  stessa sessione. In un altro un sollecito dell'harness e' diventato un vincolo
  dell'utente.

## Che cosa succede dopo

- Riletture di file gia' letti nei dieci passi dopo un riassunto: 590, contro 579 nei
  dieci passi prima. Il riassunto non le aumenta; a 32 mila token il modello rilegge
  gia' di continuo.
- Turni di Glimmer con almeno un riassunto: 11, di cui 5 fermi per stallo, 1 fermato,
  1 in errore. Senza riassunti: 12, nessuno stallo. Non prova che la colpa sia del
  riassunto, perche' sono anche i turni piu' lunghi, e quattro stalli su cinque sono
  della stessa sessione a 32 mila token.
- Costo: circa 6 secondi a riassunto, piu' la rilettura del prompt (da 23 secondi a 94
  mila token a circa 95 a 226 mila).

## Giudizio

La finestra da un milione di token non rende inutile il taglio: a 200 mila token ogni
passo che non riusa la cache costa piu' di un minuto. E' invece vecchio il valore di
serie, tarato su finestre piccole, ed e' debole il contenuto.

## Proposta, da approvare

1. Valore di serie da 32.768 a 98.304, quello che Filfar usa gia'.
2. Togliere la ripetizione di vincoli e punti aperti.
3. Una prova con Glimmer, dalle stesse conversazioni lunghe portate avanti in tre modi:
   riassunto di oggi; scheda scritta dall'harness senza modello (richieste, piano con
   note, file toccati, ultimo esito dei test); nessun taglio. Otto lavori, 24 turni,
   circa due ore. Se la scheda va almeno come il riassunto, il riassunto si toglie.
