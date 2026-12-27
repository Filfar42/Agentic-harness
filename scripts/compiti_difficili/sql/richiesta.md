Completa `mini_sql.py`: un esecutore di `SELECT` su tabelle in memoria, scritto da zero, senza `sqlite3` ne' altri motori. Sostituira' SQLite in un programma che gira dove SQLite non c'e', quindi i risultati devono essere identici ai suoi.

`esegui(tabelle, query)` torna la lista delle righe, come tuple. `tabelle` e' un dizionario `nome -> (colonne, righe)`; `colonne` e' una lista di `(nome, tipo)` con tipo `INTEGER`, `REAL` o `TEXT`, e i valori delle righe rispettano gia' il tipo oppure sono `None`. Una query non valida (sintassi, tabella o colonna che non esiste, colonna ambigua, aggregato dove non si puo') deve dare `ValueError`.

Da sostenere:
- `SELECT [DISTINCT]` di espressioni con `[AS] alias`, `*` e `tabella.*`; anche senza `FROM`;
- `FROM` con alias, elenco con la virgola, `[INNER] JOIN ... ON`, `LEFT [OUTER] JOIN ... ON`, `CROSS JOIN`, sottoquery nel `FROM`;
- `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY` (espressione, alias, posizione, `ASC`/`DESC`), `LIMIT` e `OFFSET`;
- `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT`;
- `+ - * / % ||`, confronti `= == != <> < <= > >=`, `AND OR NOT`, `IS [NOT] NULL`, `[NOT] IN` (elenco o sottoquery), `[NOT] BETWEEN`, `[NOT] LIKE`, `CASE` nelle due forme, `EXISTS`, sottoquery scalari, sottoquery correlate;
- `COUNT(*)`, `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `TOTAL`, `GROUP_CONCAT(x[, sep])`, anche con `DISTINCT`;
- `ABS COALESCE IFNULL NULLIF LENGTH UPPER LOWER SUBSTR TRIM ROUND TYPEOF REPLACE INSTR`;
- numeri interi e decimali, stringhe `'...'` con `''`, `NULL`, nomi tra virgolette doppie, commenti `--`.

Parole chiave e nomi non distinguono maiuscole e minuscole. Contano anche la logica a tre valori di `NULL`, la divisione fra interi, l'ordine fra tipi diversi e il tipo Python del risultato (`1` e `1.0` sono diversi). L'ordine delle righe conta solo quando c'e' `ORDER BY`.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
