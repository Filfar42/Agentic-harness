Aggiungi a `scorte.py` la funzione `sotto_scorta(movimenti, minimi)` per il resoconto del magazzino. `movimenti` e' quello che torna `leggi`, `minimi` e' un dizionario codice -> scorta minima, scritto a mano dai magazzinieri. Torna la lista delle tuple `(codice, giacenza, mancanti)` degli articoli che stanno sotto il loro minimo. Un articolo senza movimenti ha giacenza 0; un articolo senza minimo non interessa.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
