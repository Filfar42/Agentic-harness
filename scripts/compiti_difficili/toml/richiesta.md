Completa `letturatoml.py`: un lettore di TOML 1.0 scritto da zero, senza `tomllib`, `tomli` o altri lettori gia' pronti (nemmeno quelli dentro pip). Serve per un Python ridotto che non li ha.

`carica(testo)` riceve una stringa e torna un dizionario identico, valori e tipi, a quello di `tomllib.loads` di Python 3.12. Un documento che per la specifica TOML 1.0 non e' valido deve dare `ValueError`: rifiutare i documenti sbagliati conta quanto leggere quelli giusti, perche' sono file di configurazione scritti a mano.

Va coperta tutta la specifica: chiavi semplici, tra virgolette e puntate; stringhe di tutti e quattro i tipi con gli escape; interi in tutte le basi; decimali, `inf` e `nan`; date e ore in tutte e quattro le forme; array; tabelle, tabelle in linea e array di tabelle, con le regole su cosa si puo' ridefinire.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
