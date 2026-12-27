Completa `acapo.py`: manda a capo i testi, scritto da zero, senza i moduli `textwrap` e `re` (ne' altri che li usano). Sostituisce `textwrap` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

- `avvolgi(testo, **opzioni)` torna la lista di righe di `textwrap.wrap(testo, **opzioni)`.
- `accorcia(testo, larghezza, **opzioni)` torna la stringa di `textwrap.shorten(testo, larghezza, **opzioni)`.
- `togli_margine(testo)` torna la stringa di `textwrap.dedent(testo)`.
- `rientra(testo, prefisso)` torna la stringa di `textwrap.indent(testo, prefisso)`.

Le opzioni hanno nomi, significato e valori di partenza di `textwrap` e si possono combinare in ogni modo: `width`, `initial_indent`, `subsequent_indent`, `expand_tabs`, `tabsize`, `replace_whitespace`, `fix_sentence_endings`, `break_long_words`, `break_on_hyphens`, `drop_whitespace`, `max_lines` e `placeholder`. I rientri non sono mai piu' lunghi della larghezza.

I testi sono ASCII, con spazi di ogni tipo, a capo, tabulazioni, trattini e punteggiatura. Dove `textwrap` solleva `ValueError` il modulo deve sollevare `ValueError`. Deve avvolgere in pochi secondi un testo di 1 milione di caratteri.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
