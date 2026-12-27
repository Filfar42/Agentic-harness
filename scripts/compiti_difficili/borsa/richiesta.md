Completa `borsa.py`: il libro degli ordini di un mercato, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Prezzi e quantita' sono interi. Un'operazione che finisce in errore non cambia niente.

Classe `Borsa`:

- `inserisci(ordine, lato, quantita, prezzo=None, tipo="normale", visibile=None, conto=None)`: arriva un ordine; `lato` e' `"compra"` o `"vende"`. Torna la lista degli scambi fatti subito, in ordine di tempo: `(ordine sul libro, prezzo, quantita)`.
- Danno `ValueError`: un nome d'ordine gia' usato (anche se l'ordine e' finito), un lato o un tipo sconosciuto, `quantita` o `prezzo` minori di 1, un prezzo dato a un ordine `"mercato"` o mancante negli altri tipi, `visibile` con un tipo diverso da `"normale"`, minore di 1 o maggiore di `quantita`.
- Un ordine che arriva si scambia con quelli del lato opposto gia' sul libro: prima il prezzo migliore per chi arriva, a parita' di prezzo chi e' in coda da prima. Lo scambio avviene al prezzo dell'ordine sul libro. Chi compra non paga mai piu' del suo `prezzo`, chi vende non prende mai meno.
- Tipi:
  - `"normale"`: cio' che non si scambia resta sul libro, in fondo alla coda del suo prezzo.
  - `"mercato"`: accetta qualunque prezzo; cio' che non si scambia si annulla.
  - `"subito"`: come `"normale"`, ma cio' che non si scambia si annulla.
  - `"tutto"`: se non si puo' scambiare per intero e subito, viene rifiutato e non succede niente.
  - `"solo_libro"`: se il suo prezzo permetterebbe uno scambio con il miglior ordine opposto, di chiunque sia, viene rifiutato; altrimenti va sul libro.
- `visibile` e' la parte che si mostra di un ordine sul libro. Chi arriva scambia solo con la parte mostrata; quando questa finisce, se resta altro l'ordine ne mostra una nuova, di `visibile` pezzi o di quelli che restano se sono meno, e va in fondo alla coda del suo prezzo. Chi sta arrivando puo' quindi incontrarlo di nuovo: ogni parte mostrata colpita e' uno scambio a se'. Un ordine con `visibile` che arriva scambia con tutta la sua quantita', e mostra la prima parte solo quando si ferma sul libro.
- `conto`: due ordini con lo stesso `conto` (diverso da `None`) non si scambiano mai. Quando chi arriva incontra un ordine del suo stesso conto, quello sul libro si annulla per intero e si va avanti con il successivo. Per decidere se un ordine `"tutto"` si puo' scambiare si contano anche le parti non mostrate, ma non gli ordini del suo stesso conto.
- `annulla(ordine)`: toglie dal libro un ordine aperto; altrimenti `ValueError`.
- `modifica(ordine, quantita, prezzo)`: cambia un ordine aperto (altrimenti `ValueError`); `quantita` e' quanto deve restare da scambiare, e i valori minori di 1 danno `ValueError`. Se il prezzo e' lo stesso e la quantita' non aumenta, l'ordine tiene il suo posto e la parte mostrata cala solo se supera cio' che resta. Altrimenti l'ordine esce dal libro e arriva di nuovo come se fosse appena inserito, con lo stesso nome, conto e `visibile` (al massimo la nuova quantita'), e puo' scambiarsi subito. Un ordine `"solo_libro"` che cosi' verrebbe rifiutato da' invece `ValueError` e resta com'era. Torna la lista degli scambi.
- `stato(ordine)`: `(stato, scambiata, da scambiare)`. Lo stato e' `"aperto"`, `"eseguito"` (scambiato tutto), `"annullato"` (anche solo in parte, anche per colpa del conto o del tipo) o `"rifiutato"`. `scambiata` e' il totale degli scambi dall'inizio, anche prima di una modifica. `da scambiare` conta anche le parti non mostrate, ed e' 0 se l'ordine non e' aperto.
- Un ordine sconosciuto da' `KeyError` in `stato`, `annulla` e `modifica`.
- `libro()`: dizionario con `"compra"` e `"vende"`; per ognuno la lista `(prezzo, quantita' mostrata in tutto)` dal prezzo migliore al peggiore.

Prestazioni: 40.000 ordini allo stesso prezzo, annullati o scambiati uno alla volta, devono finire in pochi secondi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
