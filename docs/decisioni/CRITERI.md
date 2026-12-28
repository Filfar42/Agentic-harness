# Criteri, scritti prima di aprire i dati tenuti da parte

Data: 28/12/2026. Al momento di questo commit nessuno script e' stato lanciato con `--holdout` o
`--parte holdout` per scegliere qualcosa. Un'eccezione da dichiarare: `profilo_tutto.json` e `costi.json`
sono stati calcolati su tutti i dati, quindi la **distribuzione del tempo** e l'elenco dei tool usati
comprendono l'holdout. Nessuna regola e nessun modello e' stato tarato su quei numeri.

## Cosa deve superare un candidato per passare dal banco al dal vivo

| Candidato | Soglia sull'holdout |
|---|---|
| Classificatore al posto delle regole | almeno 5 punti di accuratezza in piu' della regola migliore, con l'estremo basso dell'IC 95% sopra la regola |
| Classificatore che decide da solo | almeno il 30% dei casi coperti con precisione 90% |
| Insieme ristretto di tool | nessun tool usato davvero tolto in almeno il 99% dei turni |
| Riflesso deterministico (verifica automatica) | tempo netto risparmiato con l'estremo basso dell'IC 95% sopra zero |
| Qualunque componente | tetto teorico di almeno il 3% del tempo: sotto, non si distingue dal rumore e non vale il codice |

L'ultima riga vale anche per chi supera le altre: un componente perfetto che non sposta il tempo e' un NO-GO.

## Dal vivo: non inferiorita'

- **Esito primario:** compito riuscito secondo il giudice nascosto, coppie A e B sullo stesso compito.
- **Margine:** 10 punti percentuali. Non inferiore se l'estremo basso dell'IC 95% della differenza
  appaiata, con bootstrap per compito, sta sopra -10 punti.
- **Guardia:** i falsi successi (dichiarato verde e sbagliato) nel braccio B non superano quelli di A di
  piu' di uno; `scripts/redteam_falsi_successi.py` e `tests/test_falsi_successi.py` restano verdi.
- **Arresto:** due falsi successi in piu' del braccio A, oppure cinque coppie perse e nessuna vinta.
- **Beneficio:** riduzione del tempo con IC 95% che esclude lo zero. Senza, il verdetto e' inconcludente.

## Quante ore di Glimmer servono

Dai turni gia' fatti: sui compiti facili un turno dura in media 78-100 secondi, riesce il 94% delle volte e
varia del 34% fra una ripetizione e l'altra; sui compiti difficili dura 28-37 minuti e riesce circa una
volta su cinque.

| Prova | Turni | Ore | Cosa puo' dire |
|---|---|---|---|
| Ombra e verifica automatica, 12 compiti facili, 3 ripetizioni per braccio | 72 | circa 2 | guasti grossolani e accordo delle previsioni; **non** la non inferiorita' |
| La stessa con 8 ripetizioni | 192 | circa 5 | non inferiorita' a 10 punti, potenza 80% (servono 89 turni per braccio, se indipendenti) |
| Un guadagno di tempo del 5% sui compiti facili | circa 1.450 | circa 36 | potenza 80%, turni considerati indipendenti |
| Non inferiorita' a 10 punti sui compiti difficili | circa 500 | circa 270 | non proponibile |

Quindi dal vivo si prova solo cio' che supera la soglia sull'holdout, con un tetto di **5 ore**.
