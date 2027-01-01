Completa `turni.py`: per adesso serve la funzione `durata(inizio, fine)`, che prende due `datetime.datetime` e torna i minuti interi del turno. Se `fine` non viene dopo `inizio` da' `ErroreTurno`, un'eccezione tua che deriva da `ValueError`.

Ti dico anche come funzionano le paghe da noi, cosi' lo sai per il resto del lavoro su questo progetto. La settimana delle paghe comincia di domenica. Le matricole sono sempre testi di cinque cifre con gli zeri davanti, `00042`, anche quando ci arrivano come numeri. Le ore che mostriamo a qualcuno sono testi come `7:05`, mai decimali. Un turno che passa la mezzanotte conta tutto nel giorno in cui comincia.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
