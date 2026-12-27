Completa `magazzino.py`: tiene i lotti di un magazzino e gli ordini che li prenotano, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Un'operazione che finisce in errore non cambia niente.

Classe `Magazzino`; il giorno di partenza e' 0, prodotti lotti e ordini hanno un nome (`str`), le quantita' sono interi:

- `carica(prodotto, lotto, quantita, scadenza=None)`: aggiunge pezzi liberi. Il nome di un lotto vale dentro il suo prodotto. Lo stesso lotto si puo' caricare piu' volte, ma solo con la stessa `scadenza` della prima (altrimenti `ValueError`), anche se intanto si e' svuotato: i pezzi si sommano e il lotto tiene il suo posto nell'ordine di arrivo. `quantita` minore di 1 o `scadenza` gia' passata: `ValueError`.
- Un lotto e' buono fino al giorno di `scadenza` compreso; `None` non scade mai.
- `ordina(ordine, righe, priorita=0)`: `righe` e' un dizionario `prodotto -> quantita`. Un nome d'ordine gia' usato, `righe` vuoto o una quantita' minore di 1 danno `ValueError`. Se i pezzi liberi bastano per **tutte** le righe l'ordine li prenota ed e' `"pronto"`, anche se altri ordini aspettano da prima; altrimenti e' `"in attesa"` e non tiene fermo niente. Un prodotto mai caricato ha zero pezzi. Torna lo stato.
- I pezzi si prendono dal lotto che scade prima; quelli che non scadono per ultimi; a parita' dal lotto caricato prima.
- `spedisci(ordine)`: solo un ordine pronto, altrimenti `ValueError`. I suoi pezzi escono, l'ordine diventa `"spedito"`. Torna la lista `(prodotto, lotto, quantita)`, prodotti in ordine alfabetico e, per ogni prodotto, i lotti nell'ordine in cui si prendono; un lotto compare una volta sola.
- `annulla(ordine)`: un ordine pronto o in attesa diventa `"annullato"` e i suoi pezzi tornano liberi; altrimenti `ValueError`.
- `avanza(giorni)`: passano `giorni` giorni (almeno 1, altrimenti `ValueError`) in un salto solo. I pezzi dei lotti scaduti spariscono, liberi e prenotati. Poi gli ordini pronti che hanno perso pezzi, dal piu' vecchio, li rimpiazzano con pezzi liberi, sempre con la regola dei lotti, tenendo quelli buoni che avevano. Se non riescono a rimpiazzarli tutti tornano `"in attesa"` e lasciano liberi tutti i loro pezzi, subito disponibili per gli ordini dopo.
- Ogni volta che un'operazione (`carica`, `annulla`, `avanza`) puo' aver liberato pezzi, alla fine si riprovano gli ordini in attesa: prima la `priorita` piu' alta, a parita' il piu' vecchio. Chi puo' essere coperto per intero diventa pronto; chi non puo' si salta e si passa al successivo. Un ordine tornato in attesa conserva priorita' ed eta'.
- `stato(ordine)`: `"pronto"`, `"in attesa"`, `"spedito"` o `"annullato"`. Ordine sconosciuto: `KeyError`, qui, in `spedisci` e in `annulla`.
- `disponibile(prodotto)`: i pezzi liberi. `giacenza(prodotto)`: dizionario `lotto -> (liberi, prenotati)` dei soli lotti con almeno un pezzo. Un prodotto mai caricato da' `0` e `{}`.

Prestazioni: con 20.000 ordini in attesa, 5.000 carichi di un prodotto che nessuno di loro aspetta devono finire in pochi secondi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
