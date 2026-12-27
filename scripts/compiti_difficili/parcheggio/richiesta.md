Completa `parcheggio.py`: quanto costa una sosta, solo con la libreria standard. Le regole qui sotto sono complete e vincolanti. Gli importi sono interi, in centesimi; date e ore sono `datetime.datetime` senza fuso.

`sosta(ingresso, uscita, abbonamenti=(), gratis=0, perso=False)` torna `(totale, giornate)`.

- Di `ingresso` e `uscita` si ignorano secondi e microsecondi: 10:15:59 vale 10:15. Un'uscita prima dell'ingresso, o `gratis` negativo, danno `ValueError`.
- Una sosta fino a 15 minuti compresi non costa niente: torna `(0, [])`, salvo il biglietto perso.
- Oltre i 15 minuti si paga dall'ingresso, a frazioni di 30 minuti contate dal minuto dell'ingresso: ogni frazione cominciata si paga intera. Il prezzo di una frazione lo decide il minuto in cui comincia:
  - di notte, dalle 20:00 alle 8:00 (le 20:00 sono notte, le 8:00 no): 30, in qualunque giorno;
  - di giorno, da lunedi' a venerdi': 120; di sabato: 90; di domenica e nei festivi, anche se cadono di sabato: 60.
- Sono festivi: 1 e 6 gennaio, il lunedi' dopo Pasqua, 25 aprile, 1 maggio, 2 giugno, 15 agosto, 1 novembre, 8, 25 e 26 dicembre, di ogni anno (Pasqua secondo il calendario gregoriano).
- `gratis`: le frazioni che cominciano nei primi `gratis` minuti dall'ingresso non costano niente (con 30 e' gratis solo la prima).
- `abbonamenti` e' una lista di `(giorni, inizio, fine)`: `giorni` e' un insieme di numeri (0 lunedi', 6 domenica), `inizio` e `fine` sono `datetime.time`. Una frazione che comincia dentro la fascia (`inizio` compreso, `fine` escluso) non costa niente. Se `fine` e' prima di `inizio` la fascia passa la mezzanotte e finisce il giorno dopo; il giorno che conta e' quello in cui la fascia comincia. Se sono uguali la fascia dura 24 ore.
- Tetto della notte: in una stessa notte, cioe' dalle 20:00 alle 8:00 del giorno dopo, le frazioni che cominciano di notte costano al massimo 200 in tutto. Si contano in ordine di tempo: la frazione che supera il tetto costa solo quello che manca per arrivarci, le successive niente. Le frazioni gratis non consumano il tetto.
- Tetto della giornata: dopo il tetto della notte, ogni giornata di 24 ore contata dall'ingresso (non dalla mezzanotte) costa al massimo 1000. Il tetto della notte non riparte se la notte sta a cavallo di due giornate. Una frazione appartiene alla giornata in cui comincia.
- `giornate` e' la lista degli importi delle giornate, in ordine, dopo questi due tetti; ha una voce per ogni giornata in cui comincia almeno una frazione, anche se costa 0.
- Tetto della settimana: ogni gruppo di 7 giornate contate dall'ingresso (dalla prima alla settima, dall'ottava alla quattordicesima...) costa al massimo 4500. Questo tetto cambia il totale ma non `giornate`.
- `perso`: con il biglietto perso il totale e' almeno 2000, qualunque sia la durata. `giornate` non cambia.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
