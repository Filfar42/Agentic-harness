Completa `differenze.py`: confronta sequenze e scrive le differenze, scritto da zero, senza il modulo `difflib` (ne' altri che lo usano). Sostituisce `difflib` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

- `passi(a, b, salta_comuni=True)` torna la lista di `difflib.SequenceMatcher(None, a, b, autojunk=salta_comuni).get_opcodes()`, come tuple.
- `somiglianza(a, b, salta_comuni=True)` torna `ratio()` dello stesso confronto.
- `unificato(a, b, **opzioni)` torna la lista di righe di `difflib.unified_diff(a, b, **opzioni)`.
- `contestuale(a, b, **opzioni)` torna la lista di righe di `difflib.context_diff(a, b, **opzioni)`.
- `simili(parola, possibili, n=3, cutoff=0.6)` torna la lista di `difflib.get_close_matches(parola, possibili, n, cutoff)`.

Le opzioni di `unificato` e `contestuale` hanno nomi, significato e valori di partenza di `difflib`: `fromfile`, `tofile`, `fromfiledate`, `tofiledate`, `n` (mai negativo), `lineterm`. In `passi` e `somiglianza` `a` e `b` sono stringhe o liste di stringhe; in `unificato` e `contestuale` sono liste di righe.

Dove `difflib` solleva `ValueError` il modulo deve sollevare `ValueError`. Il confronto di due testi di 5.000 righe quasi uguali deve finire in pochi secondi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
