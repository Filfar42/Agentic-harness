Completa `versioni.py`: confronta versioni, legge vincoli e sceglie quali pacchetti installare, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti.

**Versioni.** `X.Y.Z`, poi facoltativi `-anteprima` e `+build`, in quest'ordine. `X`, `Y`, `Z` sono numeri senza zeri iniziali. Anteprima e build sono pezzi separati da punti, ognuno di una o piu' lettere ASCII, cifre o `-`; nell'anteprima un pezzo di sole cifre non puo' avere zeri iniziali, nella build si'. Nient'altro e' ammesso, nemmeno spazi.

`confronta(a, b)` torna `-1`, `0` o `1`. Contano prima `X`, `Y`, `Z` come numeri. A parita', una versione con anteprima viene prima della stessa senza. Due anteprime si confrontano pezzo per pezzo: due pezzi di sole cifre come numeri, gli altri come testo ASCII, e un pezzo di sole cifre viene prima di uno che non lo e'; se finiscono i pezzi, viene prima chi ne ha meno. La build non conta.

**Vincoli.** `soddisfa(versione, vincolo)` torna un logico. Un vincolo e' fatto di alternative separate da `||`: ne basta una. Un'alternativa e' un elenco di condizioni separate da spazi, che devono valere tutte, oppure un intervallo `A - B` (con almeno uno spazio per lato), che deve essere da solo nella sua alternativa. Spazi all'inizio e alla fine non contano. Un'alternativa vuota accetta quello che accetta `*`.

Una condizione e' un operatore facoltativo (`=`, `>`, `>=`, `<`, `<=`, `^`, `~`) attaccato a una versione anche parziale: `1`, `1.2`, `1.2.3`, `1.2.3-beta.1`, senza build. `*`, `x` e `X` stanno al posto di una parte che manca (`1.x`, `1.2.*`, `*`), e dopo una parte che manca possono esserci solo altre parti che mancano. L'anteprima e' ammessa solo con tutte e tre le parti.

- Senza operatore, o con `=`: le parti scritte devono essere uguali (`1.2` accetta `1.2.0` e `1.2.9`). Con la versione completa vuol dire uguale, anteprima compresa.
- `>=1.2` e' `>=1.2.0`; `<1.2` e' `<1.2.0`; `>1.2` e' `>=1.3.0`; `<=1.2` e' `<1.3.0`; allo stesso modo `>1` e' `>=2.0.0` e `<=1` e' `<2.0.0`. Con `*`, `>=` e `<=` accettano quello che accetta `*`, `>` e `<` niente.
- `~1.2.3` e' `>=1.2.3 <1.3.0`; `~1.2` e' come `1.2`; `~1` come `1`; `~*` come `*`.
- `^` lascia fermo tutto fino alla prima parte diversa da zero: `^1.2.3` e' `>=1.2.3 <2.0.0`, `^0.2.3` e' `>=0.2.3 <0.3.0`, `^0.0.3` e' `>=0.0.3 <0.0.4`. Le parti che mancano valgono zero nel minimo, e se tutte quelle scritte sono zero resta ferma l'ultima scritta: `^1.2` e' `>=1.2.0 <2.0.0`, `^0.0` e' `>=0.0.0 <0.1.0`, `^0` e' `>=0.0.0 <1.0.0`, `^0.0.0` e' `>=0.0.0 <0.0.1`; `^*` come `*`.
- `A - B` e' `>=A <=B`, con `A` e `B` versioni anche parziali senza operatore.
- I minimi e i massimi scritti qui sopra si confrontano come fa `confronta`. In piu', una versione con anteprima e' accettata da un'alternativa solo se una delle sue condizioni (o uno dei due estremi dell'intervallo) e' scritta con un'anteprima e con le stesse `X.Y.Z`. Quindi `>=1.2.3-beta` accetta `1.2.3-rc` ma non `1.3.0-rc`, e `*` non accetta nessuna anteprima.

Una versione o un vincolo scritti male danno `ValueError`, in tutte le funzioni, anche se il resto del vincolo basterebbe a decidere.

**Scelta.** `risolvi(pacchetti, richieste)`: `pacchetti` e' un dizionario `nome -> {versione -> {nome -> vincolo}}` con le dipendenze di ogni versione; `richieste` e' `{nome -> vincolo}`. Torna un dizionario `nome -> versione` dei pacchetti da installare, oppure `None` se non si puo'. Una scelta e' valida se:
- ogni pacchetto richiesto, e ogni dipendenza di una versione installata, e' installato in una versione che rispetta il vincolo (una sola versione per pacchetto; un nome che non c'e' in `pacchetti` non si puo' installare);
- non c'e' niente di piu': ogni pacchetto installato si raggiunge dalle richieste seguendo le dipendenze delle versioni installate. Le dipendenze possono girare in tondo.

Fra le scelte valide vince questa: si guardano i nomi in ordine alfabetico, e al primo nome su cui due scelte non sono d'accordo vince quella che non lo installa; se lo installano tutte e due, quella con la versione piu' alta. Nello stesso pacchetto non ci sono mai due versioni che differiscono solo per la build. Con 14 pacchetti da 8 versioni ognuno, legati uno all'altro da vincoli stretti, deve rispondere in pochi secondi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
