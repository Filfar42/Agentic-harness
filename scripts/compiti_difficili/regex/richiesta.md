Completa `motore.py`: un motore di espressioni regolari scritto da zero, senza il modulo `re` (e senza `sre_*` o altri moduli che lo usano). Lo useremo dove `re` non c'e', quindi deve dare gli stessi risultati.

`cerca(schema, testo)` cerca la prima corrispondenza e torna `None` oppure `(inizio, fine, gruppi)`, dove `gruppi` e' la tupla dei gruppi (`None` per quelli che non hanno partecipato). Il risultato deve essere identico a quello di `re.search` di Python 3.12, compresi i gruppi dentro le ripetizioni.

Da sostenere, su testo ASCII:
- caratteri, `.`, `\d \w \s \D \W \S`, `\n \t \r`, caratteri speciali con la barra;
- classi `[...]` con intervalli, negazione e le abbreviazioni sopra;
- `* + ? {m} {m,} {,n} {m,n}` e le versioni pigre con `?`;
- gruppi `(...)`, `(?:...)`, `(?P<nome>...)`, riferimenti `\1` e `(?P=nome)`, alternativa `|`;
- `^ $ \b \B \A \Z`;
- `(?=...) (?!...) (?<=...) (?<!...)`;
- opzioni all'inizio dello schema: `(?i) (?s) (?m)`, anche insieme come `(?is)`.

Uno schema che per `re` non e' valido deve dare `ValueError`. Il motore deve reggere testi di 100.000 caratteri con schemi semplici come `a*b` o `(?:ab|c)+`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
