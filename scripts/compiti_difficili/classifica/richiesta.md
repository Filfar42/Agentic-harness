Completa `classifica.py`: la classifica di un campionato, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti.

`classifica(squadre, partite, penalita={}, ritirate=())` torna la lista delle righe `(posizione, squadra, punti, giocate, vinte, pari, perse, fatti, subiti)`, dalla prima all'ultima.

- `squadre` e' la lista dei nomi. `partite` e' la lista di tutte le partite in calendario, ognuna un dizionario: `casa` e `ospite` (nomi) ci sono sempre; `gol` e' la coppia `(casa, ospite)`; `tavolino` e' `"casa"` o `"ospite"`, cioe' chi ha perso a tavolino; `gialli` e `rossi` sono coppie `(casa, ospite)`. Quello che non c'e' o vale `None` manca; i cartellini che mancano sono zero.
- Una partita senza `gol` e senza `tavolino` e' ancora da giocare e non conta niente, cartellini compresi.
- Una partita vinta vale 3 punti, una pari 1.
- `tavolino`: chi ha perso a tavolino perde 0-3. Se pero' sul campo (`gol`) aveva gia' perso con almeno 3 gol di scarto, resta il risultato del campo. I cartellini della partita valgono lo stesso.
- `ritirate` sono le squadre che si sono ritirate. Per ognuna si guarda il calendario com'e' arrivato: se ha gia' giocato almeno meta' delle sue partite (quelle a tavolino contano come giocate), le sue partite ancora da giocare sono perse 0-3 a tavolino; altrimenti tutte le sue partite, anche quelle giocate, si annullano e non contano per nessuno. L'annullamento vince sempre, anche se l'avversaria e' una ritirata dell'altro tipo. Se due ritirate che hanno giocato almeno meta' delle partite devono ancora incontrarsi, perdono tutte e due: ognuna ha 0 gol fatti e 3 subiti. Le ritirate restano in classifica con quello che hanno.
- `penalita` e' un dizionario `squadra -> punti da togliere` (interi non negativi); i punti possono diventare negativi.

L'ordine:

1. Prima chi ha piu' punti, penalita' comprese.
2. Un gruppo di squadre a pari punti si ordina con la classifica avulsa, cioe' solo con le partite fra le squadre del gruppo: punti fatti in quelle partite (senza penalita'), poi differenza reti in quelle partite, poi gol fatti in quelle partite. I tre dati si guardano tutti insieme, uno dopo l'altro; chi resta pari su tutti e tre forma un gruppo piu' piccolo, che ricomincia dal punto 2 con le sole partite fra le sue squadre. Se nessuna squadra del gruppo si stacca dalle altre, si passa al punto 3.
3. La classifica avulsa si usa solo se fra le squadre del gruppo c'e' almeno una partita che conta e nessuna ancora da giocare (le partite annullate non ci sono; quelle perse per ritiro contano). Se non si puo' usare, o non ha separato nessuno, il gruppo si ordina con: differenza reti in tutto il campionato, poi gol fatti in tutto, poi partite vinte, poi meno punti di cartellino (giallo 1, rosso 3). Da qui non si torna piu' al punto 2.
4. Chi e' pari anche cosi' ha la stessa posizione, e le righe vanno in ordine alfabetico. La posizione dopo salta i posti occupati: 1, 2, 2, 4.

Danno `ValueError`: due squadre con lo stesso nome, un nome sconosciuto in `partite`, `penalita` o `ritirate`, una squadra contro se stessa, `tavolino` con un altro valore, gol o cartellini negativi. I dati ricevuti non vanno modificati.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
