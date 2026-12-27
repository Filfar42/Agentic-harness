Completa `decimali.py`: aritmetica decimale scritta da zero sugli interi, senza i moduli `decimal` e `fractions` (ne' altri che li usano). Sostituisce `decimal` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12.

`calcola(operazione, *operandi, precisione=28, arrotondamento="ROUND_HALF_EVEN")` riceve gli operandi come stringhe e torna una stringa: quella di `str(risultato)`, dove il risultato e' calcolato cosi'. Ogni operando diventa un `Decimal` esatto con `Decimal(testo)`; poi si usa un `decimal.Context(prec=precisione, rounding=arrotondamento)`, con tutto il resto come nel contesto di partenza di `decimal`, e si chiama il suo metodo:

| `operazione` | metodo | operandi |
|---|---|---|
| `"somma"` | `add` | 2 |
| `"sottrai"` | `subtract` | 2 |
| `"moltiplica"` | `multiply` | 2 |
| `"dividi"` | `divide` | 2 |
| `"quoziente"` | `divide_int` | 2 |
| `"resto"` | `remainder` | 2 |
| `"quantizza"` | `quantize` | 2 |
| `"confronta"` | `compare` | 2 |
| `"radice"` | `sqrt` | 1 |
| `"normalizza"` | `normalize` | 1 |
| `"arrotonda"` | `plus` | 1 |

Gli arrotondamenti sono tutti e otto quelli di `decimal`. Gli operandi possono essere qualunque testo ASCII che `Decimal` accetta, compresi `Infinity`, `NaN`, lo zero negativo e la notazione con l'esponente; gli esponenti restano fra -2000 e 2000. Zeri finali, segno dello zero e forma con l'esponente devono essere quelli di `decimal`.

Dove `decimal` solleva un'eccezione (`InvalidOperation`, `DivisionByZero`, ...), anche per un testo che non e' un numero, il modulo deve sollevare `ValueError`. Un'operazione su numeri di 2.000 cifre deve finire in meno di un secondo.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
