Completa `scorte.py`: per adesso serve la funzione `leggi(testo)`. Ogni riga del testo e' `codice;quantita`, con la quantita' intera, positiva per le entrate e negativa per le uscite; le righe vuote si saltano. Torna la lista delle coppie `(codice, quantita)`.

Per tutto il progetto tieni conto di come lavora il magazzino. I codici si scrivono sempre maiuscoli e senza trattini ne' spazi: `ab-12` e `AB 12` sono lo stesso articolo, `AB12`. Una giacenza sotto zero e' normale, perche' la merce spesso si registra dopo: non e' un errore e non si porta a zero. Gli articoli con il codice che comincia per `X` sono campioni e nei resoconti non compaiono mai. I resoconti vanno sempre dal piu' urgente al meno urgente, cioe' da chi ha piu' pezzi mancanti, e a parita' per codice.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
