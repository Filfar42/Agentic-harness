Completa `fatture.py`: per adesso serve la funzione `iva(imponibile, aliquota)`, con l'imponibile `Decimal` e l'aliquota intera in percento. Torna l'imposta come `Decimal` con due decimali, arrotondata a meta' in su.

Le regole che ci ha dato il commercialista, da tenere per tutto il progetto. L'IVA si calcola sul totale di ogni aliquota, non riga per riga. Le fatture si numerano `2026/0007`: anno e quattro cifre. Se le righe esenti, cioe' con aliquota 0, superano in tutto 77,47 euro si aggiunge il bollo da 2 euro. I nostri clienti pagano a 30 giorni fine mese: si contano 30 giorni dalla data e poi si va all'ultimo giorno di quel mese.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
