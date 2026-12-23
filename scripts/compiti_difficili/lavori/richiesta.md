Completa `lavori.py`: un esecutore di lavori con dipendenze, su thread, solo con la libreria standard. Girera' dentro un servizio che resta acceso per mesi, quindi contano la correttezza sotto carico, nessun blocco e nessun thread lasciato in giro.

`Esecutore(operai)` esegue al massimo `operai` lavori insieme (almeno 1, altrimenti `ValueError`). I metodi si possono chiamare da qualunque thread, anche da dentro un lavoro:

- `aggiungi(nome, funzione, dopo=(), priorita=0, tentativi=1)`: mette in coda il lavoro, che parte quando tutti i lavori in `dopo` sono riusciti. `funzione` riceve un dizionario `nome -> risultato` dei soli lavori in `dopo`. Un nome gia' usato, una dipendenza sconosciuta o `tentativi` minore di 1 danno `ValueError` e non cambiano niente. Dopo `chiudi` da' `RuntimeError`.
- Fra i lavori pronti parte prima quello con `priorita` piu' alta; a parita', quello aggiunto prima.
- Se la funzione solleva un'eccezione (`Exception`) si riprova fino a `tentativi` volte in tutto. Fra un tentativo e l'altro il lavoro torna in coda, con la sua priorita' e il suo posto. Finiti i tentativi il lavoro e' `"fallito"`.
- Se un lavoro fallisce o viene annullato, tutti quelli che ne dipendono, anche indirettamente, diventano subito `"saltato"` senza essere eseguiti. Aggiungere un lavoro che dipende da uno gia' fallito, annullato o saltato lo rende subito `"saltato"`.
- `stato(nome)`: `"in attesa"`, `"in corso"`, `"riuscito"`, `"fallito"`, `"annullato"` o `"saltato"`. Fra un tentativo e l'altro e' `"in attesa"`. Nome sconosciuto: `KeyError`, qui e negli altri metodi.
- `risultato(nome, attesa=None)`: aspetta la fine del lavoro e torna il risultato. Se e' fallito solleva l'eccezione originale dell'ultimo tentativo; se e' annullato o saltato solleva `LavoroNonEseguito` (da definire nel modulo, sottoclasse di `Exception`); se passano `attesa` secondi solleva `TimeoutError`. Un lavoro puo' chiamare `risultato` su un altro lavoro: finche' aspetta non occupa un posto fra gli operai, cosi' anche con un solo operaio non ci si blocca. Quando l'attesa finisce il lavoro riprende solo se c'e' un posto libero, e ha la precedenza sui lavori non ancora partiti.
- `annulla(nome)`: se il lavoro e' in attesa lo annulla e torna `True`, altrimenti `False`.
- `chiudi(attendi=True)`: non accetta piu' lavori. Con `attendi=True` aspetta che finiscano tutti quelli gia' aggiunti; con `attendi=False` annulla quelli in attesa e aspetta solo quelli in corso. In entrambi i casi al ritorno nessun thread dell'esecutore e' vivo. Si puo' chiamare piu' volte. Chiamato da dentro un lavoro da' `RuntimeError`.
- `Esecutore` si usa anche con `with`: all'uscita normale chiude aspettando, all'uscita con eccezione chiude con `attendi=False`.

Un esecutore fermo non deve consumare CPU (niente attese a giri).

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
