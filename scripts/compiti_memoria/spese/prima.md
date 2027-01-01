Completa `spese.py`: per adesso serve la funzione `totali(righe)`. Ogni riga e' un dizionario con `data` (`datetime.date`), `categoria` (testo) e `importo` (intero, in centesimi). Torna un dizionario categoria -> somma in centesimi.

Qualche cosa su come lavoriamo in questo progetto, che vale anche per i pezzi che ti chiedero' piu' avanti. I nostri testi li apre la contabilita' con Excel italiano: campi separati da `;`, importi scritti `1.234,50` senza simbolo, date scritte `31/12/2026`, righe che finiscono con `\r\n`. E una spesa con la categoria vuota per noi si chiama sempre `da classificare`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
