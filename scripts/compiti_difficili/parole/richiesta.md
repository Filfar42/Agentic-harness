Completa `parole.py`: divide in parole una riga di comando, scritto da zero, senza il modulo `shlex` (e senza `re`). Sostituisce `shlex` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

- `dividi(testo, commenti=False, posix=True)` torna la lista di `shlex.split(testo, comments=commenti, posix=posix)`.
- `gettoni(testo, posix=False, punteggiatura=False, **attributi)` torna `list(lettore)`, dove `lettore = shlex.shlex(testo, posix=posix, punctuation_chars=punteggiatura)` e poi ogni voce di `attributi` e' stata assegnata al lettore prima di leggere. Gli attributi possibili sono `whitespace`, `whitespace_split`, `commenters`, `quotes`, `escape` ed `escapedquotes`, con gli stessi valori di partenza di `shlex`. `punteggiatura` e' un logico o una stringa di caratteri.
- `unisci(parti)` torna la stringa di `shlex.join(parti)`.

Il testo e' ASCII e puo' contenere a capo. Le opzioni si possono combinare in ogni modo; nessun carattere compare in due attributi diversi. Dove `shlex` solleva `ValueError` il modulo deve sollevare `ValueError`. Deve dividere in pochi secondi un testo di 1 milione di caratteri.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
