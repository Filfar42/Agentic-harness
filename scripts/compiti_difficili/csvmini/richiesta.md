Completa `csvmini.py`: lettura e scrittura di CSV scritte da zero, senza il modulo `csv` (ne' `_csv` o altri che lo usano). Sostituisce `csv` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

- `leggi(testo, **opzioni)` torna la lista delle righe che darebbe `list(csv.reader(io.StringIO(testo, newline=""), **opzioni))`.
- `scrivi(righe, **opzioni)` torna il testo che scriverebbe `csv.writer(uscita, **opzioni).writerows(righe)`. I valori sono `str`, `int`, `float` o `None`.

Le opzioni, con gli stessi valori di partenza di `csv` (dialetto `excel`), si possono combinare in ogni modo:
- `delimiter`, `quotechar` (anche `None`), `escapechar` (anche `None`): un carattere;
- `doublequote`, `skipinitialspace`, `strict`: logici;
- `quoting`: `0` minimo, `1` tutto, `2` non numerici, `3` niente, `4` stringhe, `5` non nulli, con lo stesso significato delle costanti di `csv`;
- `lineterminator`: solo per la scrittura.

I campi possono contenere virgolette, delimitatori, a capo (`\n`, `\r`, `\r\n`) e spazi. Dove `csv` solleva `csv.Error` o `ValueError` il modulo deve sollevare `ValueError`. Le opzioni ricevute sono sempre valide per `csv`. Deve leggere in pochi secondi un testo di 5 milioni di caratteri, anche se e' un solo campo tra virgolette.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
