Completa `rubrica.py`: per adesso serve la funzione `telefono(testo)`. Toglie spazi, punti e trattini e torna il numero con il prefisso: `333 123.4567` diventa `+393331234567`; se comincia gia' con `+` o con `00` il prefisso c'e' (e `00` diventa `+`). Un testo vuoto resta vuoto.

Le regole della nostra rubrica, che ti serviranno anche per i prossimi pezzi. Due schede con la stessa email sono la stessa persona, senza badare a maiuscole e minuscole: vale la scheda con la data `aggiornata` piu' recente, ma i suoi campi vuoti si riempiono con quelli dell'altra. Le email si scrivono minuscole. Il nominativo e' sempre cognome e poi nome, `Rossi Anna`. Chi ha `escluso` vero ha chiesto di non essere contattato: non va mai in un elenco che esce dall'ufficio.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
