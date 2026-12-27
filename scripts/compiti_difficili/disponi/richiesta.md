Completa `disponi.py`: scrive un valore Python in modo leggibile, scritto da zero, senza i moduli `pprint` e `reprlib` (ne' altri che li usano). Sostituisce `pprint` dove non c'e', quindi deve dare lo stesso testo, carattere per carattere, del modulo di Python 3.12.

`disponi(oggetto, **opzioni)` torna la stringa di `pprint.pformat(oggetto, **opzioni)`. Le opzioni sono `indent`, `width`, `depth`, `compact`, `sort_dicts` e `underscore_numbers`, con nomi, significato e valori di partenza di `pprint`, e si possono combinare in ogni modo.

`oggetto` e' fatto di `dict`, `list`, `tuple`, `set`, `frozenset`, `str`, `bytes`, `int`, `float`, `bool` e `None`, annidati quanto si vuole ma mai dentro se stessi. Le stringhe sono ASCII e possono contenere spazi e a capo. Le chiavi di un dizionario e gli elementi di un insieme possono essere di tipi diversi. `repr` si puo' usare.

Dove `pprint` solleva `ValueError` il modulo deve sollevare `ValueError`. Deve scrivere in pochi secondi una lista di 50.000 elementi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
