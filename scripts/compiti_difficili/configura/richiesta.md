Completa `configura.py`: legge file di configurazione in formato INI, scritto da zero, senza il modulo `configparser` (ne' altri che lo usano). Sostituisce `configparser` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

`leggi(testo, interpolazione="base", **opzioni)` torna un dizionario `sezione -> {chiave: valore}`. Contiene le stesse sezioni di `lettore.sections()` e, per ognuna, le stesse chiavi di `lettore.options(sezione)` con i valori di `lettore.get(sezione, chiave)`, dove `lettore` e' un `configparser.ConfigParser(interpolation=..., **opzioni)` che ha letto il testo con `read_string`. `interpolazione` vale:
- `None`: nessuna (`interpolation=None`);
- `"base"`: `BasicInterpolation()`, cioe' `%(chiave)s`;
- `"estesa"`: `ExtendedInterpolation()`, cioe' `${chiave}` e `${sezione:chiave}`.

Le opzioni, con gli stessi valori di partenza di `ConfigParser`, si possono combinare in ogni modo: `allow_no_value`, `delimiters`, `comment_prefixes`, `inline_comment_prefixes`, `strict`, `empty_lines_in_values`, `default_section`.

Il testo e' ASCII e le righe finiscono con `\n`. Dove `configparser` solleva una sua eccezione (`configparser.Error`) o `ValueError`, sia leggendo il testo sia prendendo i valori, il modulo deve sollevare `ValueError`. Non capitano mai righe rientrate che continuano una chiave senza valore, ne' interpolazioni che richiamano una chiave senza valore. Deve leggere in pochi secondi un file di 100.000 righe.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
