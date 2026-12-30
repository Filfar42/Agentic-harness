Aggiungi a `turni.py` la funzione `settimane(turni)` per l'ufficio paghe. `turni` e' una lista di `(matricola, inizio, fine)`. Torna la lista ordinata delle tuple `(matricola, primo giorno della settimana, ore lavorate)`, una per ogni persona e settimana in cui ha lavorato. Il giorno e' un `datetime.date`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
