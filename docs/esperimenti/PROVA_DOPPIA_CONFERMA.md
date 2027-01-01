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
