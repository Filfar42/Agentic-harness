# Piccoli modelli decisionali nell'Agentic Harness

Stato al 28/12/2026. Banco offline chiuso, codice pronto e spento di serie. **Niente e' stato ancora
provato dal vivo con Glimmer** e nessun modello neurale piccolo e' stato eseguito.

## In breve

**L'ipotesi e' vera se si contano le decisioni e quasi sempre falsa se si conta il tempo.**

- **Quante sono semplici.** Il 51% dei passi di Glimmer genera meno di 200 token.
- **Quanto valgono.** Quei passi sono il 29% del tempo, ma 22 punti sono rilettura del prompt e 2,4 punti
  sono scrittura. Un modello piccolo che decide al posto di Glimmer recupera i 2,4 punti; il resto si
  recupera solo se il passo sparisce o se il prompt non viene riletto.
- **Quanto si prevedono.** Sui dati tenuti da parte la mossa successiva si indovina nel 49% dei casi con un
  classificatore lineare e nel 47% con regole scritte a mano. Nessun metodo decide da solo una quota utile
  di casi con precisione del 90%.
- **Che cosa ha passato i criteri.** Nessun candidato li ha superati tutti. Quello che ci va piu' vicino e'
  il classificatore che sceglie quali letture tenere nel contesto: 89% contro 76% delle regole. Il suo
  vantaggio pero' non si era visto sui dati di sviluppo, e il tetto e' il 2-4% del tempo.
- **Dove sta il tempo.** Il 53% del tempo di Glimmer e' lettura del prompt. Nel 66% dei passi in cache resta
  solo la testa (circa 7.900 token) e nel 20% niente. Rileggere solo i token nuovi farebbe risparmiare circa il
  39% del tempo del modello [33-45], in simulazione: piu' di tutte le decisioni messe insieme.

**Raccomandazione:** non introdurre oggi un modello decisionale. Lavorare prima sul riuso del prompt fra un
passo e l'altro, e tenere la modalita' ombra per raccogliere dati.

## I documenti

| Cosa | Dove |
|---|---|
| Stato dell'arte | [01_STATO_ARTE.md](01_STATO_ARTE.md) |
| Mappa delle decisioni, costi e benefici | [02_MAPPA_DECISIONI.md](02_MAPPA_DECISIONI.md) |
| Dataset e strumenti di estrazione | [03_DATASET.md](03_DATASET.md) |
| Architetture, interfacce, codice | [04_ARCHITETTURE.md](04_ARCHITETTURE.md) |
| Benchmark e come rifarlo | [05_BENCHMARK.md](05_BENCHMARK.md) |
| Regressioni e modi di fallire | [06_FALLIMENTI.md](06_FALLIMENTI.md) |
| GO/NO-GO, cosa resta al modello forte, roadmap | [07_RACCOMANDAZIONI.md](07_RACCOMANDAZIONI.md) |
| Leggere solo la parte nuova del prompt | [08_RIUSO_PROMPT.md](08_RIUSO_PROMPT.md) |
| Criteri scritti prima dell'holdout | [CRITERI.md](CRITERI.md) |
| Numeri grezzi aggregati | [risultati/](risultati/) |

## Limiti

- 136 turni di una persona sola, molti su compiti difficili inventati per i test.
- L'holdout ha 4 famiglie di compiti: gli intervalli sono per turno e non coprono la varieta' dei compiti.
- "Accordo" vuol dire fare la stessa mossa di Glimmer, non la mossa giusta.
- I tetti presuppongono un componente perfetto e gratuito. Sono limiti superiori, non previsioni.
- Encoder e piccoli LLM non sono stati eseguiti: Basalt non documenta modelli sotto i 12B, quindi serve un
  secondo runtime, che aspetta l'autorizzazione di Filfar.
