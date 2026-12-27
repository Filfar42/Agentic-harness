Completa `cassa.py`: lo scontrino di un negozio con le promozioni, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Tutti gli importi sono interi, in centesimi.

`scontrino(righe, promozioni=(), buono=0)`:

- `righe` e' una lista di dizionari con `codice`, `categoria`, `prezzo` (di un pezzo, IVA compresa), `quantita` e `iva` (percentuale intera). Una riga con `quantita` 3 sono tre pezzi distinti; i pezzi stanno nell'ordine delle righe. Lo stesso codice puo' comparire in piu' righe.
- `promozioni` e' una lista di dizionari, da applicare nell'ordine in cui sono scritti. Il campo `tipo` dice quale:
  - `"percento"`: campi `categoria` (`None` vuol dire tutte), `percento` e, facoltativo, `cumulabile`. Ogni pezzo della categoria cala di `percento` per cento del suo prezzo attuale; lo sconto di ogni pezzo si arrotonda al centesimo, a meta' in su.
  - `"quantita"`: campi `categoria` (`None` vuol dire tutte), `prendi` e `paga`. I pezzi della categoria si mettono dal prezzo attuale piu' alto al piu' basso (a parita', nell'ordine dello scontrino) e si dividono in gruppi interi di `prendi` a partire dal piu' caro; in ogni gruppo gli ultimi `prendi - paga` vanno a zero. I pezzi che avanzano non fanno parte di nessun gruppo.
  - `"insieme"`: campi `codici` e `prezzo`. Un insieme prende, per ogni voce di `codici` (che puo' ripetere un codice), il primo pezzo libero con quel codice nell'ordine dello scontrino. Finche' si trova un insieme completo, i suoi pezzi costano in tutto `prezzo`. Un insieme che non costerebbe meno della somma dei prezzi attuali non si applica, e la promozione finisce li'.
  - `"soglia"`: campi `minimo` e `sconto`. Vedi sotto.
- Un pezzo toccato da una promozione e' impegnato: le promozioni dopo non lo vedono piu', come se non ci fosse. "Toccato" vuol dire: scontato da `"percento"`, dentro un gruppo intero di `"quantita"` (anche se il suo prezzo non cala), dentro un insieme applicato. Fa eccezione `"percento"` con `cumulabile` vero: vale anche per i pezzi gia' impegnati, sul loro prezzo attuale, e non impegna nessuno.
- Le promozioni `"soglia"` si guardano dopo tutte le altre, ovunque siano nella lista. Il totale dei prezzi attuali si confronta con i `minimo`: fra le soglie raggiunte (totale maggiore o uguale) vale solo quella con lo `sconto` piu' alto, una volta sola, e lo sconto non supera mai il totale.
- Lo sconto di un insieme (la differenza fra la somma dei prezzi e `prezzo`) e quello di una soglia si dividono fra i loro pezzi (per la soglia, tutti) in proporzione al prezzo attuale: a ognuno la parte intera della sua quota, poi i centesimi che mancano uno a testa a chi ha la parte decimale piu' grande, a parita' a chi viene prima nello scontrino.
- `buono` si toglie da quanto c'e' da pagare, non dai prezzi ne' dall'IVA. Quello che avanza resta sul buono.

Torna un dizionario con:
- `"pezzi"`: la lista `(codice, prezzo finale)`, un elemento per pezzo, nell'ordine dello scontrino;
- `"totale"`: la somma dei prezzi finali; `"sconto"`: quanto si e' risparmiato rispetto ai prezzi di partenza;
- `"iva"`: dizionario `aliquota -> (imponibile, imposta)` per ogni aliquota presente nelle righe. Per ogni aliquota si sommano i prezzi finali; l'imponibile e' quella somma diviso `1 + aliquota/100`, arrotondato al centesimo a meta' in su, e l'imposta e' il resto;
- `"da_pagare"` e `"buono_residuo"`.

Danno `ValueError`: `prezzo`, `iva`, `minimo`, `sconto` o `buono` negativi; `quantita` minore di 1; `percento` fuori da 0-100; `paga` negativo o non minore di `prendi`; `codici` vuoto; un `tipo` sconosciuto. I dati ricevuti non vanno modificati.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
