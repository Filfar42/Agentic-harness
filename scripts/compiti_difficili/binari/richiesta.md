Completa `binari.py`: converte valori in byte e viceversa, scritto da zero, senza il modulo `struct` (ne' `array`, `ctypes`, `memoryview`, `pickle`, `marshal` o altri che facciano la conversione al posto tuo). Sostituisce `struct` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12 su Linux x86-64.

- `impacchetta(formato, *valori)` torna i byte di `struct.pack(formato, *valori)`.
- `spacchetta(formato, dati)` torna la tupla di `struct.unpack(formato, dati)`.
- `dimensione(formato)` torna il numero di `struct.calcsize(formato)`.

`formato` e' una stringa con la stessa grammatica di `struct`: il primo carattere facoltativo `@ = < > !`, che decide ordine dei byte, dimensioni e allineamento; i codici `x c b B ? h H i I l L q Q n N e f d s p P`; i numeri di ripetizione; gli spazi fra un elemento e l'altro.

I valori sono `int`, `float` (anche `inf` e `nan`), `bool`, `bytes`, `str` o `None`; `dati` e' `bytes`. Dove `struct` solleva `struct.error` o `OverflowError` il modulo deve sollevare `ValueError`. Il codice `p` ha sempre un numero maggiore di zero, e `P` riceve solo interi non negativi. Deve impacchettare e spacchettare in pochi secondi 200.000 numeri in una chiamata sola.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
