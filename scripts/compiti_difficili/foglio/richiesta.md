Completa `foglio.py`: il motore di un foglio di calcolo, solo con la libreria standard e senza `eval`/`exec`. Le regole qui sotto sono complete e vincolanti.

Classe `Foglio` con questi metodi (le celle si indicano come `"B12"`, colonne da `A` a `ZZZ`, righe da 1 a 1.000.000):
- `metti(cella, testo)`: `""` svuota la cella; un testo che comincia con `=` e' una formula; un testo come `12`, `-3`, `4.50` (segno meno facoltativo, cifre, punto e cifre facoltativi) e' un numero; tutto il resto e' testo. Una formula scritta male o una cella non valida danno `ValueError` e il foglio resta com'era.
- `valore(cella)`: `None` se vuota, altrimenti `float`, `str` o `bool`. Gli errori sono le stringhe `#DIV/0!`, `#VALORE!`, `#NOME?`, `#RIF!`, `#CICLO!`.
- `contenuto(cella)`: il testo scritto nella cella (`""` se vuota). Quando un'operazione cambia un riferimento, cambia solo quello: spazi e resto della formula restano come scritti.
- `copia(da, a)`: copia il contenuto spostando i riferimenti relativi; quelli con `$` restano fermi (`$A1`, `A$1`, `$A$1`). Un riferimento che esce dal foglio diventa `#RIF!`; un intervallo con un estremo che esce diventa un solo `#RIF!`.
- `inserisci_righe(prima, quante)`, `elimina_righe(prima, quante)`, `inserisci_colonne(prima, quante)`, `elimina_colonne(prima, quante)`: `prima` e' un numero (la colonna A e' 1). Le celle si spostano e tutti i riferimenti, anche con `$`, seguono le celle a cui puntavano. Un riferimento a una cella eliminata diventa `#RIF!`. Un intervallo si allarga se si inserisce fra il suo primo e il suo ultimo elemento, si restringe se se ne elimina una parte, diventa un solo `#RIF!` se sparisce tutto.
- `annulla()` e `ripeti()`: annullano o ripetono l'ultima operazione che ha cambiato il foglio (tutte quelle sopra) e tornano `True`, oppure `False` se non c'e' niente da fare. Una nuova operazione cancella cio' che si poteva ripetere. Un'operazione finita in `ValueError`, o che lascia tutte le celle com'erano, non conta.

Formule:
- numeri (`2`, `0.5`), testi (`"a"`, con `""` per le virgolette), `VERO`, `FALSO`, celle, intervalli `A1:B3` (solo come argomento di funzione, altrimenti la formula e' scritta male; gli estremi possono stare in qualunque ordine), `#RIF!`, parentesi, spazi ovunque fra gli elementi. Nomi e celle non distinguono maiuscole e minuscole.
- operatori dal piu' debole al piu' forte: `= <> < <= > >=`, poi `&`, poi `+ -`, poi `* /`, poi `^`, poi il meno davanti a un valore. Tutti associano a sinistra; quindi `-2^2` fa 4 e `2^3^2` fa 64.
- nei calcoli una cella vuota vale 0, `VERO` vale 1 e `FALSO` 0, un testo da' `#VALORE!` anche se sembra un numero. I numeri sono `float`. Dividere per zero, o elevare zero a un numero negativo, da' `#DIV/0!`; una potenza che non e' un numero reale o che trabocca da' `#VALORE!`.
- `&` unisce testi: un numero intero si scrive senza decimali (`3`), gli altri come `repr`; la cella vuota e' `""`; i logici sono `VERO` e `FALSO`.
- nei confronti i testi non distinguono maiuscole e minuscole; fra tipi diversi numero < testo < logico; una cella vuota vale `0`, `""` o `FALSO` secondo il tipo dell'altro lato, e due vuote sono uguali.
- un errore in un operando si propaga; se ci sono due errori vince quello a sinistra.
- una formula che e' solo il riferimento a una cella vuota vale `0.0`.

Funzioni (argomenti separati da `;`), con un numero sbagliato di argomenti danno `#VALORE!`; un nome sconosciuto da' `#NOME?`, senza guardare gli argomenti:
- `SOMMA MEDIA CONTA MIN MAX` (almeno un argomento). Di celle e intervalli contano solo i numeri: testi, logici e vuote si saltano. Gli altri argomenti si trattano come nei calcoli. `CONTA` conta i numeri. `MEDIA` senza numeri da' `#DIV/0!`, `MIN` e `MAX` senza numeri danno 0. Un errore in un argomento si propaga, anche per `CONTA`: vince il primo, leggendo gli intervalli riga per riga.
- `SE(condizione; a; b)`, con `b` facoltativo (`FALSO` se manca): calcola solo il ramo scelto. La condizione e' un logico o un numero (diverso da zero); un testo da' `#VALORE!`; la cella vuota e' falsa.
- `SEERRORE(a; b)`: `a`, oppure `b` se `a` e' un errore.
- `E(...)`, `O(...)`, `NON(x)`: argomenti come la condizione di `SE`; `E` e `O` calcolano sempre tutti gli argomenti.
- `LUNGHEZZA(x)`: caratteri del testo, scritto come farebbe `&`.
- un intervallo passato a una funzione che vuole un valore singolo da' `#VALORE!`. Un ramo di `SE` o `SEERRORE` che e' una cella vuota vale `0.0`.

Cicli: una cella che dipende da se stessa, anche tramite altre, e ogni cella che ne dipende valgono `#CICLO!`, qualunque cosa ci sia nella formula (anche `SEERRORE` o un ramo di `SE` non scelto: contano i riferimenti scritti). Rotto il ciclo, i valori tornano normali.

Prestazioni: deve reggere una catena di 20.000 celle che dipendono ognuna dalla precedente, e con 20.000 formule indipendenti cambiare una cella e rileggere chi ne dipende non deve ricalcolare tutto il foglio.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
