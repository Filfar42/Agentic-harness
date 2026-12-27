Completa `prestito.py`: il piano di rimborso di un prestito a rate, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Gli importi sono interi, in centesimi; i giorni sono `datetime.date`; il tasso annuo e' un intero in centesimi di punto (450 vuol dire 4,50%).

`piano(capitale, tasso, rate, erogato, prima, eventi=())` torna la lista delle righe `(numero, giorno, pagato, interessi, quota, extra, residuo)`.

- Ogni arrotondamento e' al centesimo, a meta' in su, fatto una volta sola sul valore esatto.
- **Scadenze.** La prima e' il giorno `prima`, le altre ogni mese nello stesso giorno del mese; dove quel giorno manca si usa l'ultimo del mese, e il mese dopo si torna al giorno giusto (31 gennaio, 28 febbraio, 31 marzo).
- **Interessi** di una riga: residuo prima della riga × tasso × giorni / 360. Fra una scadenza e l'altra i giorni sono sempre 30. Per la prima riga sono quelli fra `erogato` e `prima` contati con mesi di 30 giorni: `360 × anni + 30 × mesi + giorni` di differenza, dove un giorno 31 vale 30.
- **Rata.** E' quella costante: con `i` = tasso di un mese (un dodicesimo dell'annuo) e `n` rate che restano, `residuo × i / (1 - (1 + i)^-n)`, arrotondata; con tasso zero `residuo / n`, arrotondata. All'inizio si calcola su `capitale` e `rate`, come se il primo periodo fosse di un mese.
- **Ogni riga**: `quota` e' la rata meno gli interessi, `pagato` e' la rata, `residuo` cala di `quota`. Se gli interessi superano la rata, si pagano solo gli interessi e `quota` e' 0. Se residuo piu' interessi non superano la rata, o se e' l'ultima delle rate che restano, si paga tutto: `quota` e' il residuo e `pagato` e' residuo piu' interessi. Quando il residuo arriva a zero il piano finisce, anche prima del previsto.
- **Rate che restano**: all'inizio `rate`; ogni riga pagata ne toglie una.

`eventi` e' una lista di tuple:

- `("tasso", giorno, nuovo)`: vale dalla prima scadenza dopo `giorno` (non il giorno stesso), per tutto il periodo di quella riga. La rata si ricalcola sul residuo prima di quella riga, con le rate che restano, quella compresa.
- `("salta", giorno)`: la prima scadenza da `giorno` in poi (compreso) non si paga: `pagato` e' 0, `quota` e' meno gli interessi, che cosi' si aggiungono al residuo. La rata non cambia, e le rate che restano non calano: il piano si allunga di un mese. Due salti sulla stessa scadenza valgono come uno.
- `("extra", giorno, importo, modo)`: alla prima scadenza da `giorno` in poi (compreso), dopo la riga, si versa in piu' `importo`, o il residuo se e' meno; il versamento va nella colonna `extra` della riga, e `residuo` ne tiene conto. Se resta ancora qualcosa da rimborsare:
  - `modo` `"rata"`: le rate che restano non cambiano e la rata si ricalcola sul nuovo residuo;
  - `modo` `"durata"`: la rata non cambia, e le rate che restano diventano quelle che servono a finire con quella rata e il tasso di adesso, se non succede altro (mai piu' di prima).
- Sulla stessa scadenza si applicano prima i tassi, in ordine di giorno e a parita' nell'ordine della lista (conta l'ultimo), poi il salto, poi gli extra nell'ordine della lista, uno dopo l'altro; la colonna `extra` e' la loro somma. Con un salto l'extra si versa sul residuo aumentato. Un extra dopo l'ultima riga pagata (le rate che restano sono finite) non cambia niente, e gli eventi dopo la fine del piano si ignorano.
- La riga di un salto ha il suo numero come le altre.

Danno `ValueError`: `capitale` o `rate` minori di 1, tassi negativi, `prima` non dopo `erogato`, `importo` minore di 1, un tipo di evento o un `modo` sconosciuto.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
