# Glimmer revisore con 20 passi e senza richieste da autore

Protocollo del 31 dicembre 2026, ore 13:15, scritto prima di qualunque rilettura di questa prova. Filfar ha approvato la prova il 31 dicembre alle 13:05. Gira dopo «prompt e piano» e «skill e memoria», quando PC91 è libero.

## La domanda

Nella [prova della coppia](PROVA_COPPIA.md) Glimmer revisore non ha concluso 11 riletture su 30, 8 delle quali su bozze sbagliate. In 9 casi ha finito i 10 passi, quasi sempre mentre sistemava le proprie prove. In 12 riletture l'harness gli ha chiesto di sistemare il codice, cosa che un revisore non può fare. **Con 20 passi, e con solleciti adatti a chi rivede, trova difetti veri in più bozze sbagliate?**

## Che cosa si prova

| Modo | Passi | Se una prova resta rossa |
| --- | --- | --- |
| `oggi` | 10 | l'harness chiede di sistemare il codice, fino a 2 volte, come adesso |
| `venti` | 20 | se la risposta contiene rilievi, si accetta. Altrimenti l'harness chiede, una volta sola, se sbaglia il codice o la prova |

In `venti` cambiano altri due testi scritti per l'autore: la richiesta di aprire la risposta con «cosa hai corretto» sparisce, e il sollecito di quando il lavoro è fermo non parla più del piano né dell'utente. La nota generica sulle riletture di righe già viste resta. La variante vive solo in `scripts/prova_revisore20.py`: né nel codice dell'harness né nelle impostazioni.

- **Bozze:** le stesse 30 della prova della coppia, 20 sbagliate e 10 giuste.
- **Riletture:** tre per bozza, a turno: `venti`, `oggi`, `venti`. In tutto 90.
- **Perché ripetere anche `oggi`:** lo stesso revisore sulla stessa bozza cambia molto da una volta all'altra. Fra la conferma e la prova della coppia, 13 lavori su 30 sono finiti in modo diverso, 4 meglio e 9 peggio. Un confronto con una sola rilettura misurerebbe soprattutto il caso.
- **Niente correzioni:** nella prova della coppia Glimmer ha corretto 45 difetti veri su 47 fra quelli segnalati. Il punto debole è trovarli, e il tempo delle correzioni serve per le ripetizioni.
- **Durata:** fra 2 ore e 2 ore e mezza.

## Misure

1. **Bozze sbagliate con un difetto vero segnalato**, su 20, per ogni giro. È la misura che decide.
2. **Segnalazioni false** per rilettura, e bozze giuste che ne ricevono una.
3. **Riletture non concluse.**
4. **Tempo** e passi per rilettura.

Ogni segnalazione si esegue sulla bozza e sul riferimento, mescolata alle altre e senza sapere da quale giro viene. È vera se la bozza sbaglia in quel punto e il riferimento no.

Il valore di `oggi` è la media di tre giri: quello di questa prova, quello della prova della coppia e quello della conferma, che ha riletto le stesse bozze con lo stesso revisore. Il valore di `venti` è la media dei suoi due giri.

## Criteri

| Esito | Quando |
| --- | --- |
| **Si propone a Filfar** | `venti` trova un difetto vero in almeno 3 bozze sbagliate in più su 20 rispetto a `oggi`, e le segnalazioni false per rilettura crescono al massimo di un quarto |
| **Non entra** | tutto il resto |

Con queste ripetizioni la differenza dovuta al caso è di circa 1,4 bozze (stima, non misura), quindi 3 bozze sono circa il doppio. Il tempo non decide da solo, ma si dice accanto all'esito. Decide Filfar.

**Limiti.** Due dei tre giri di `oggi` sono già noti e sono di giorni diversi: se il giro nuovo se ne discosta molto, lo si dice. Le 30 bozze vengono da 12 compiti. Passi e solleciti cambiano insieme, quindi la prova non dice quale dei due conta. I lavori finiti non si misurano: se il criterio passa, il guadagno sulla consegna resta una stima.

**Giro a vuoto (31/12/2026, ore 13:08).** Tre bozze con un server finto, senza Glimmer: 20 passi nel prompt e nel tetto, il sollecito nuovo arriva una volta, quello da autore mai, e `oggi` si comporta come prima.

## Comandi

```
python scripts/prova_revisore20.py --api http://HOST:8090 --image IMMAGINE --bozze CARTELLA_DELLA_COPPIA --out CARTELLA
python scripts/prova_revisore20.py --bozze CARTELLA_DELLA_COPPIA --out CARTELLA --riepilogo
```

Una corsa salvata non si rifà: rilanciare il comando riprende da dove era.
