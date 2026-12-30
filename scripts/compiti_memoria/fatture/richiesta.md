Aggiungi a `fatture.py` la funzione `fattura(righe, progressivo, data)`. `righe` e' una lista di `(descrizione, importo, aliquota)` con l'importo `Decimal` e l'aliquota intera, `progressivo` un intero, `data` un `datetime.date`. Torna un dizionario con `numero` (testo), `imponibile`, `iva`, `bollo` e `totale` (`Decimal`, il totale comprende tutto) e `scadenza` (`datetime.date`). Numero, bollo e scadenza sono quelli che usiamo di solito.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
