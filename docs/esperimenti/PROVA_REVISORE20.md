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

## Esiti

Prova del 31 dicembre 2026, dalle 21:45 alle 23:16: 90 riletture valide su 90, nessun errore del server.

**`venti` non raggiunge il criterio.** Trova un difetto vero in 13,5 bozze sbagliate su 20, contro 11,3 di `oggi`: 2,2 in più, ne servivano 3. Le segnalazioni false non crescono. Il revisore resta com'è.

| Giro | Bozze sbagliate con un difetto vero | Segnalazioni vere / false | Non concluse | Secondi, mediana |
| --- | --- | --- | --- | --- |
| `venti`, primo | 14 su 20 | 21 / 7 | 0 su 30 | 52 |
| `venti`, secondo | 13 su 20 | 24 / 6 | 1 su 30 | 54 |
| `oggi`, questa prova | 11 su 20 | 25 / 7 | 10 su 30 | 59 |
| `oggi`, prova della coppia | 10 su 20 | 19 / 12 | 11 su 30 | vedi [PROVA_COPPIA.md](PROVA_COPPIA.md) |
| `oggi`, conferma | 13 su 20 | 22 / 6 | 4 su 30 | 49 |

- **Il giro nuovo di `oggi` sta in mezzo agli altri due**, quindi quelli già noti non spostano il confronto.
- **Le riletture si concludono quasi sempre, ma questo non basta.** Nelle bozze sbagliate `oggi` ha lasciato 7 riletture non concluse e 2 «nessun rilievo» su 20. `venti` ne ha lasciate 0 e 12 su 40. Una parte di quello che prima restava aperto adesso si chiude con un via libera sbagliato, che è peggio di un «non concluso».
- **I passi in più si usano:** 25 riletture `venti` su 40 bozze sbagliate hanno superato i 10 passi, 14 delle quali con un difetto vero. Il tempo non cresce.
- **Il sollecito nuovo** è arrivato in 10 riletture su 60. In `oggi` quello da autore è arrivato in 9 su 30.

**Regola di giudizio.** Vale il confronto con il riferimento, come nella prova della coppia. Con una regola più stretta, che conta come false anche le segnalazioni su dati che la richiesta esclude (per esempio `memoryview` in `binari`), la differenza scende a circa 1. Il conto stretto non è stato rifatto sulla prova della coppia. L'esito è lo stesso.

**Osservazione fatta dopo, da non prendere per un risultato.** Due riletture della stessa bozza trovano difetti diversi. Sommando le segnalazioni di due giri di `oggi`, le bozze sbagliate con un difetto vero sono 15, 17 e 17 su 20 nelle tre coppie possibili; con i due giri di `venti` sono 16. Tutti e cinque i giri insieme arrivano a 19. Rileggere due volte sembra quindi aiutare più che cambiare passi e solleciti, ma raddoppia circa anche le segnalazioni false. Se questo migliori i lavori finiti non è stato misurato.

Voti e conti: `glimmer-campagna/analisi/revisore20/` (`rilievi.md`, `conta.py`, `extra.py`).
