# Conferma della doppia lettura, su 18 bozze mai usate

Protocollo del 1° gennaio 2027, ore 18:10, scritto prima di qualunque rilettura o correzione di questa prova. Filfar ha approvato la prova il 1° gennaio alle 18:03.

## La domanda

La [prova con due riletture](PROVA_DUE_RILETTURE.md) è passata esattamente sul limite. Guardando i risultati dopo, il guadagno veniva solo dai lavori in cui una delle due riletture non aveva segnalato niente. **Su lavori nuovi, una seconda rilettura migliora ancora i lavori finiti? E basta farla solo quando la prima non segnala niente?**

## Che cosa si prova

| Modo | Come funziona |
| --- | --- |
| `una` | una rilettura, come oggi |
| `seconda se serve` | se la prima rilettura non segnala niente, se ne fa un'altra. Glimmer corregge con quella che ha segnalato qualcosa |
| `due sempre` | due riletture, segnalazioni sommate in una correzione sola |

- **Bozze:** tutte le 18 della conferma del 30 dicembre che le prove sul revisore non hanno mai usato, 9 sbagliate e 9 giuste. Non c'è scelta a mano.
- **Corse:** tre riletture indipendenti per bozza (A, B, C), una correzione per ogni rilettura che segnala qualcosa, e una con A e B sommate quando segnalano tutte e due.
- **Come si ricavano i modi:** `una` è la media di A, B e C. `seconda se serve` è la media dei sei ordini possibili (A poi B, B poi A, e così via), ognuno contro la sua prima rilettura. `due sempre` è A più B, contro A e contro B.
- **Codice:** quello congelato delle prove precedenti. Main nel frattempo è cambiato.
- **Visione accesa:** dal 1° gennaio alle 17:25 Basalt gira con la visione. Qui tutti i confronti sono fra corse nuove, fatte con lo stesso server, quindi non li tocca. Non si sommano i conti con le prove precedenti.
- **Durata:** fra 2 ore e 2 ore e mezza.

## Misure

1. **Saldo:** bozze migliorate meno peggiorate rispetto a `una`, sui casi nascosti.
2. **Lavori giusti alla fine**, e bozze giuste rovinate.
3. **Tempo** di riletture e correzione.

## Criteri

| Esito | Quando |
| --- | --- |
| **`seconda se serve` è confermata** | saldo medio almeno +1 su 18, lavori giusti non meno di `una`, e in media al massimo una bozza giusta rovinata in più di `una` |
| **Si preferisce `due sempre`** | rispetta le stesse tre condizioni e il suo saldo supera quello di `seconda se serve` di almeno 1 |
| **Nessuna delle due entra** | tutto il resto |

Se una delle due passa, si propone a Filfar di metterla nell'harness. Se no, il revisore resta com'è e la doppia lettura si chiude.

**Perché +1.** La prova precedente aveva dato +3 e +4 su 30 bozze, 20 delle quali sbagliate. Qui le sbagliate sono 9, quindi se l'effetto è vero ci si aspetta circa +1,5. Se la seconda rilettura non servisse a niente, un saldo di +1 uscirebbe per caso circa una volta su otto (stima, non misura). Con 18 bozze non si può pretendere di più.

**Limiti.** Le bozze sono nuove per questa domanda, ma i 12 compiti sono gli stessi. 12 bozze su 18 vengono dal modo `leggero_senza_invito`, che non è quello di oggi: la correzione gira comunque con l'harness di oggi, come nelle prove precedenti. Il modo `due sempre` ha una sola coppia di riletture, quindi è misurato meno bene.

**Giro a vuoto (01/01/2027).** Una bozza con un server finto, senza Glimmer: tre riletture, tre correzioni, la somma e il riepilogo.

## Comandi

```
python scripts/prova_doppia_conferma.py --image IMMAGINE --conferma CONFERMA --coppia COPPIA --out CARTELLA --prepara
python scripts/prova_doppia_conferma.py --api http://HOST:8090 --image IMMAGINE --conferma CONFERMA --coppia COPPIA --out CARTELLA
python scripts/prova_doppia_conferma.py --conferma CONFERMA --coppia COPPIA --out CARTELLA --riepilogo
```

Il primo comando ricostruisce le bozze e non usa nessun modello. Una corsa salvata non si rifà.

## Esiti

Prova del 1° gennaio 2027, dalle 19:07 alle 21:08: 54 riletture e 18 correzioni, nessun errore del server.

**Nessuno dei due modi entra. Il revisore resta com'è e la doppia lettura si chiude.**

| Su 18 bozze | `una` | `seconda se serve` | `due sempre` |
| --- | --- | --- | --- |
| Saldo contro `una` (serviva almeno +1) | | −0,67 | +1,00 |
| Lavori giusti (9 in partenza) | 8,3 | 7,7 | 8,0 |
| Bozze giuste rovinate, su 9 | 0,7 | 1,3 | 1,0 |
| Tempo medio di riletture e correzione | 120 s | 185 s | 216 s |

`due sempre` arriva al saldo richiesto ma finisce con meno lavori giusti di `una`, quindi non passa. Il guadagno visto sulle 30 bozze di prima qui non si ripete.

**Nemmeno una rilettura sola ha completato un lavoro.** Nessuna delle 9 bozze sbagliate è diventata giusta, in nessun modo. Nella prova precedente erano 3 su 20. Il campione è piccolo e non basta per dire che il revisore non serve.

**Le riletture.** 15 su 54 hanno segnalato qualcosa. 21 non si sono concluse: 18 hanno finito i 10 passi e 3 hanno lasciato prove rosse senza spiegarle. Un difetto vero è uscito in 9 riletture su 27 delle bozze sbagliate.

**I tre lavori peggiorati**, su 15 correzioni partite da una rilettura sola:

| Lavoro | Casi falliti | Che cosa è successo |
| --- | --- | --- |
| `cassa.leggero_senza_invito` (C) | da 0 a 5 | segnalazione falsa: uno sconto dello 0% per il riferimento impegna il pezzo, Glimmer ha tolto quella regola |
| `magazzino.leggero_senza_invito` (B) | da 0 a 4 | segnalazione di lentezza su un caso che nemmeno il riferimento regge: Glimmer ha riscritto la gestione delle attese |
| `reti.leggero_senza_invito` (A) | da 2 a 6 | segnalazione vera e corretta, ma Glimmer ha toccato anche `sottoreti` e `soprarete`, che andavano bene |

In `reti` è lo stesso errore della prova precedente (`sottoreti('10.0.0.1/32', 24)`).

**I rilievi.** 28 in tutto, provati uno per uno sulla bozza e sul riferimento: 19 veri e 9 falsi. Chi verificava conosceva già il riepilogo. In `regex` (C) i quattro rilievi erano tutti falsi, eppure i casi falliti sono scesi da 60 a 1: Glimmer ha trovato da solo il difetto vero mentre li controllava.

**Difetto dell'harness visto di passaggio.** In `reti` (B) il revisore ha chiuso con un resoconto («Fatto… Verifica… Poi…») e l'harness lo ha passato a Glimmer come se fosse una segnalazione. Nessun danno, 39 secondi in tutto.

## Un errore di misura trovato e corretto

Nelle prove sul revisore il punto di partenza dei quattro lavori `difetti` era sbagliato. Le bozze erano state giudicate sulle copie salvate dall'harness, che in tre casi non contengono i test scritti da Glimmer. Quei lavori partivano quindi con circa 20 casi falliti in più del vero, e qualunque correzione sembrava un miglioramento. L'ho visto perché in `difetti.leggero_senza_invito` i falliti scendevano da 21 a 2 senza che il codice fosse cambiato.

Ho rigiudicato le bozze sulla cartella intera. Le altre 17 di questa prova danno lo stesso numero di prima.

| Bozza | Prima | Corretto |
| --- | --- | --- |
| `difetti.oggi` | 26 | 25 |
| `difetti.oggi_senza_invito` | 22 | 4 |
| `difetti.leggero` | 39 | 19 |
| `difetti.leggero_senza_invito` | 21 | 2 |

Nessuna decisione cambia:

- **Questa prova:** le tabelle sopra usano i valori corretti. Con quelli sbagliati i saldi erano −0,33 e +1,50, e nessuno dei due modi passava lo stesso.
- **Due riletture:** tutti i conti restano uguali, saldo +4,0 compreso.
- **Mistral revisore:** il vantaggio su Glimmer scende da +3 a +1 (7 meglio e 6 peggio), e servivano +5. Contro la bozza passa da 10 meglio e 1 peggio a 9 e 3.
- **Revisore a 20 passi:** contava i rilievi veri, non i casi falliti. Non cambia.

Gli script ora usano i valori corretti (`INTERE` in `scripts/prova_coppia.py`).
