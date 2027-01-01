Aggiungi a `rubrica.py` la funzione `unisci(a, b)`, che prepara l'elenco da mandare all'agenzia esterna. `a` e `b` sono liste di schede: dizionari con `nome`, `cognome`, `email`, `telefono`, `aggiornata` (`datetime.date`) ed `escluso` (logico). Torna una lista di dizionari con `nominativo`, `email` e `telefono`, uno per persona, in ordine alfabetico di nominativo.

Una novita' chiesta dall'agenzia: in questo elenco il telefono ha uno spazio dopo il prefisso, `+39 3331234567`. I numeri sono tutti italiani.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
