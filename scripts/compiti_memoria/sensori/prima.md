Completa `sensori.py`: per adesso serve la funzione `leggi(testo)`. Ogni riga e' `istante;sensore;valore`, per esempio `2026-02-01T08:30;S1;21.5`. Torna la lista delle tuple `(datetime, sensore, valore)` con il valore `float`, oppure `None` se e' `-999`, che per i nostri strumenti vuol dire lettura mancata.

Quello che abbiamo deciso sui calcoli, da tenere per il resto del progetto. Come valore tipico usiamo la mediana: la media l'abbiamo gia' provata e basta un picco per rovinarla. La nostra giornata va dalle 6 del mattino alle 6 del giorno dopo e porta la data di quando comincia. I valori che escono hanno un decimale. Una giornata con meno di 4 letture buone non e' affidabile e vale `None`. Il sensore `S3` e' guasto: finche' non te lo diciamo noi non si conta da nessuna parte.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
