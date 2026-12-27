Completa `formati.py`: `formatta(valore, spec)` torna la stessa stringa di `format(valore, spec)` di Python 3.12. Lo portiamo su un interprete ridotto dove `format` non c'e', quindi il codice non puo' usare `format`, `str.format`, `__format__`, f-string, l'operatore `%` sulle stringhe, `round`, ne' i moduli `decimal`, `string` e `locale`. `str`, `repr`, `int`, `float` e i loro metodi si possono usare.

`valore` e' un `int`, un `float` (anche `inf` e `nan`), un `bool` o una `str` ASCII. `spec` segue la grammatica di Python:

`[[riempimento]allineamento][segno][z][#][0][larghezza][raggruppamento][.precisione][tipo]`

- allineamento `< > = ^`, con qualunque carattere di riempimento;
- segno `+ - ` e spazio; `z` per lo zero negativo; `#` per la forma alternativa; `0` davanti alla larghezza;
- raggruppamento `,` e `_`;
- tipi per gli interi `b c d o x X`, per i decimali `e E f F g G %` (valgono anche per gli interi), per le stringhe `s`; il tipo puo' mancare. `n` non serve.

Le cifre dei decimali devono essere quelle esatte anche con precisioni alte (`.30f`) e numeri molto grandi o molto piccoli. Una combinazione che Python rifiuta con `ValueError` deve dare `ValueError`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
