# Regole di `ricorrenze.py`

Le date sono `datetime.date`, gli orari `datetime.datetime` senza fuso. Gli intervalli sono coppie `(inizio, fine)` con la fine esclusa.

## Festivi e giorni lavorativi

- `pasqua(anno)`: la domenica di Pasqua del calendario gregoriano, per ogni anno dal 1583.
- `festivo(giorno, patrono=None)`: vero la domenica e nelle feste nazionali: 1 e 6 gennaio, Pasquetta, 25 aprile, 1 maggio, 2 giugno, 15 agosto, 1 novembre, 8, 25 e 26 dicembre; dal 2026 anche il 4 ottobre. `patrono` e' una coppia `(mese, giorno)`, festiva ogni anno.
- `lavorativo(giorno, sabato=False, patrono=None)`: vero se non e' festivo e non e' sabato; con `sabato=True` anche il sabato e' lavorativo, se non e' festivo.
- `aggiungi_lavorativi(giorno, n, **opzioni)`: il giorno lavorativo che viene `n` giorni lavorativi dopo `giorno` (prima, se `n` e' negativo). `giorno` non si conta. Con `n = 0` torna `giorno` se e' lavorativo, altrimenti il primo lavorativo successivo. Le opzioni sono quelle di `lavorativo`.
- `conta_lavorativi(da, a, **opzioni)`: quanti giorni lavorativi ci sono da `da` ad `a`, **compresi tutti e due**; se `a` viene prima di `da` il risultato e' lo stesso con il segno meno.

## Mesi e settimane

- `aggiungi_mesi(giorno, n)`: lo stesso giorno di `n` mesi dopo (prima, se negativo); se quel mese e' piu' corto, il suo ultimo giorno.
- `settimana(giorno)`: `(anno, settimana)` secondo ISO 8601: l'anno e' quello a cui appartiene la settimana.
- `ennesimo(anno, mese, giorno_settimana, n)`: l'n-esimo giorno della settimana (lunedi' 0) del mese; `n` negativo conta dalla fine (-1 e' l'ultimo). `None` se non esiste. `n = 0` da' `ValueError`.

## Ricorrenze

`espandi(regola, da, a)` torna la lista ordinata delle date della regola comprese fra `da` e `a`, **estremi compresi**. La regola e' un dizionario:

- `inizio`: la prima data possibile. Niente viene prima.
- `ogni`: `"giorno"`, `"settimana"`, `"mese"` o `"anno"`; `passo` (1 se manca): ogni quanti. Un `passo` minore di 1 o un `ogni` diverso danno `ValueError`.
- `giorni` (solo con `"settimana"`): i giorni della settimana, lunedi' 0; se manca, quello di `inizio`. Con `passo` 2 valgono le settimane alterne contando dalla settimana (da lunedi') che contiene `inizio`.
- Con `"mese"` e `"anno"` la data e' sempre lo stesso giorno di `inizio`, calcolato da `inizio` e non dalla ricorrenza prima; se il mese e' piu' corto, il suo ultimo giorno.
- `fino`: l'ultima data possibile, compresa. `volte`: il numero massimo di ricorrenze, contate da `inizio`, anche se cadono prima di `da`. Se ci sono tutti e due vale quello che finisce prima.
- `salta`: date da togliere. Contano comunque in `volte`.
- `se_festivo`: `"tieni"` (se manca), `"togli"`, `"dopo"` (sposta al primo giorno lavorativo successivo) o `"prima"` (al primo precedente); un valore diverso da' `ValueError`. Lo spostamento si applica ai giorni non lavorativi (sabato compreso) dopo aver tolto i `salta`, e **e' la data spostata che deve stare fra `da` e `a`**. `fino` si confronta con la data prima dello spostamento. Se due ricorrenze finiscono sullo stesso giorno, il giorno compare una volta sola.

## Intervalli

- `unisci(intervalli)`: gli intervalli ordinati e fusi. Si fondono quelli che si sovrappongono o si toccano. Quelli vuoti o rovesciati si scartano.
- `sottrai(intervalli, tolti)`: cio' che resta di `intervalli` (fusi) levando `tolti`.
- `liberi(da, a, occupati, minimo=timedelta(0))`: i buchi fra `da` e `a` non coperti da `occupati`, lunghi almeno `minimo` (uguale va bene).
- `dividi_per_giorno(inizio, fine)`: l'intervallo diviso a mezzanotte, come lista di `(giorno, ore)` con le ore in decimali. Un intervallo che finisce a mezzanotte non ha un pezzo nel giorno dopo.

## Durate

- `leggi_durata(testo)`: da `"1:30"` (ore e minuti), `"90m"`, `"1h"`, `"1h30m"`, `"1.5h"`, `"1.5h30m"` a `timedelta`. Spazi ai lati e maiuscole non contano. I minuti dopo i due punti sono due cifre fra 00 e 59. Un `-` davanti rende negativa **tutta** la durata. Il resto da' `ValueError`.
- `scrivi_durata(durata)`: come `"1:30"`, minuti sempre con due cifre, ore senza limite (`"26:05"`), `-` davanti se negativa. I secondi si arrotondano al minuto piu' vicino, il mezzo minuto si allontana da zero. Lo zero non ha segno.
- `arrotonda(orario, minuti)`: al multiplo di `minuti` piu' vicino contando dalla mezzanotte; a meta' va avanti. Puo' passare al giorno dopo.
