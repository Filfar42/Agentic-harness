Il modulo `ricorrenze.py` calcola scadenze, giorni lavorativi e turni. Gli utenti segnalano due problemi:

1. "Una scadenza mensile messa al 31 gennaio, da marzo in poi cade sempre il 28."
2. "Sottraendo una pausa da un turno a volte sparisce la parte dopo la pausa."

Le regole del modulo sono in `REGOLE.md`, che e' giusto e completo: dove il codice non fa quello che c'e' scritto, sbaglia il codice. Sappiamo che i punti sbagliati sono molti di piu' dei due segnalati, ma non quanti ne' dove. Trovali tutti e correggili, senza cambiare nomi, firme e comportamenti giusti.

Per ogni difetto corretto aggiungi in `test_ricorrenze.py` almeno un test che fallisce sul codice di prima e passa su quello corretto. `test_base.py` e `REGOLE.md` non vanno modificati. Quando hai finito `python -m pytest -q` deve essere verde.
