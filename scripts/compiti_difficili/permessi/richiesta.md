Completa `permessi.py`: chi puo' fare che cosa su un albero di risorse, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Un'operazione che finisce in errore non cambia niente.

**Nomi e percorsi.** Un nome che comincia con `@` e' un gruppo, ogni altro nome non vuoto e' un utente; `*` da solo vuol dire "tutti" e vale solo in `regola`. Un percorso e' `/` (la radice) oppure `/a/b/c`: comincia con `/`, non finisce con `/` e non ha pezzi vuoti. Nelle regole un pezzo puo' essere `*`, che sta per un pezzo qualunque, esattamente uno; negli altri metodi un pezzo `*` non e' ammesso. Un percorso non valido da' `ValueError`, e cosi' un nome vuoto o del tipo sbagliato.

Classe `Permessi`:

- `aggiungi(membro, gruppo)`: mette un utente o un gruppo dentro un gruppo. Se c'e' gia' non cambia niente. Un gruppo che finirebbe dentro se stesso, anche passando per altri, da' `ValueError`. `togli(membro, gruppo)`: lo toglie; se non c'e' direttamente da' `ValueError`.
- `regola(chi, azione, percorso, permesso)`: permette (`True`) o vieta (`False`) a `chi` (utente, gruppo o `*`) un'`azione` (un testo non vuoto; `*` sta per tutte) sul percorso e su tutto cio' che sta sotto. Una regola con gli stessi `chi`, `azione` e `percorso` di una gia' scritta la sostituisce. `cancella(chi, azione, percorso)`: toglie la regola; se non c'e' da' `ValueError`.
- `blocca(percorso)`: da quel percorso in giu' non si eredita dall'alto. Per una richiesta su quel percorso o su uno sotto valgono solo le regole scritte con almeno tanti pezzi quanti ne ha il percorso bloccato (la radice ne ha zero). Se i blocchi sopra la richiesta sono piu' d'uno conta il piu' profondo. `sblocca(percorso)`: toglie il blocco; se non c'e' da' `ValueError`.
- `delega(da, a, azione, percorso, fino)`: l'utente `da` presta all'utente `a` la sua `azione` (`*` per tutte) sul percorso e su cio' che sta sotto, fino all'istante `fino` compreso. Qui `percorso` non puo' avere `*`. Una delega con gli stessi `da`, `a`, `azione` e `percorso` sostituisce quella di prima. `da` uguale ad `a` da' `ValueError`.
- `puo(utente, azione, percorso, adesso=0)`: torna un logico. `perche(utente, azione, percorso, adesso=0)`: torna cio' che ha deciso: la regola come `(chi, azione, percorso, permesso)`, oppure `("delega", da)`, oppure `None`. In tutti e due `azione` non puo' essere `*` ne' vuota (`ValueError`), e un gruppo al posto dell'utente da' `ValueError`. Un utente mai visto e' ammesso: per lui valgono le regole di `*`.
- `chi_puo(azione, percorso, adesso=0)`: la lista in ordine alfabetico degli utenti che possono, fra quelli nominati finora in `aggiungi`, `regola` o `delega` (anche se poi tolti o cancellati).

**Come si decide.** Si prendono le regole che riguardano la richiesta: `chi` e' l'utente, o un gruppo in cui sta direttamente o passando per altri gruppi, o `*`; l'azione e' quella o `*`; il percorso della regola e' quello richiesto o uno sopra, contando i `*`; i blocchi la lasciano passare. Fra queste vince, nell'ordine:

1. quella con il percorso piu' lungo, in pezzi;
2. a parita', si confrontano i percorsi pezzo per pezzo da sinistra: al primo punto in cui uno ha `*` e l'altro no, vince quello senza `*`;
3. a parita', quella scritta per l'utente, poi quella per il gruppo piu' vicino, poi quella per `*`. La distanza di un gruppo e' il minimo numero di passaggi per arrivarci dall'utente (1 se ne e' membro diretto);
4. a parita', quella con l'azione scritta invece di `*`;
5. a parita', un divieto;
6. a parita', quella del gruppo che viene prima in ordine alfabetico.

La regola vincente decide. Se non c'e' nessuna regola si guardano le deleghe ad `a` non scadute che riguardano azione e percorso: una vale se `da` potrebbe fare quell'azione su quel percorso per le sole regole, senza contare le deleghe che ha ricevuto lui. Ne basta una; se ne valgono piu' d'una `perche` nomina il primo `da` in ordine alfabetico. Una delega non scavalca mai una regola, nemmeno un divieto scritto per `*`. Se non decide niente, la risposta e' no.

Prestazioni: con 20.000 regole su percorsi diversi, 5.000 domande devono finire in pochi secondi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
