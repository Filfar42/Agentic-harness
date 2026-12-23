Completa `interprete.py`: esegue programmi Python senza usare `exec`, `eval` o `compile`. Ci serve per far girare script di configurazione scritti dagli utenti sotto il nostro controllo, e gli script esistenti devono dare lo stesso risultato di prima.

`esegui(sorgente)` riceve il testo del programma e torna tutto cio' che ha stampato con `print`. Si puo' usare il modulo `ast` per l'analisi, non per l'esecuzione. Vietati anche `runpy`, `code`, `codeop`, `importlib` e la creazione di oggetti funzione o codice con `types`.

Da sostenere, con la stessa semantica di Python 3.12:
- espressioni di ogni tipo: aritmetica, confronti concatenati, logica, ternario, slice, `lambda`, comprensioni, espressioni generatore, f-string con formati e conversioni, `:=`;
- assegnazioni multiple, con spacchettamento e `*`, aumentate, annotate; `del`, `assert`, `global`, `nonlocal`;
- `if`, `while`, `for` con `else`, `break`, `continue`, `match` con tutti i tipi di schema;
- funzioni: valori predefiniti, `*args`, `**kwargs`, parametri solo posizionali e solo per nome, chiusure, ricorsione, decoratori;
- generatori: `yield`, `yield from`, `send`, `throw`, `close`, `return` con valore;
- classi: ereditarieta' anche multipla, `super()`, metodi speciali, `property`, `classmethod`, `staticmethod`, attributi di classe, `__init_subclass__`, `__slots__` escluso;
- eccezioni: `try/except/else/finally`, `raise ... from`, eccezioni definite dal programma, `with` e gestori di contesto scritti dal programma;
- le funzioni e i tipi predefiniti (`len`, `sorted`, `map`, `isinstance`, `type`, `getattr`, `super`, ...). `import` e `async` non servono.

Se il programma finisce con un'eccezione non gestita, `esegui` deve sollevare quella stessa eccezione (stesso tipo e stesso messaggio) con l'attributo `stampato` che contiene cio' che era stato stampato fino a quel momento. Se la sorgente non e' Python valido deve sollevare `SyntaxError`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
