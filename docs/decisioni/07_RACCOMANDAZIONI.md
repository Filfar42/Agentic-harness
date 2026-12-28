# Raccomandazioni

## Verdetto per famiglia

"Convincente" = il risultato regge anche con il componente perfetto. "Inconcludente" = mancano dati.

| Famiglia | Verdetto | Perche' | Forza |
|---|---|---|---|
| Tool routing, mossa | **NO-GO** | tetto 2,4%, precisione insufficiente | convincente |
| Tool routing, insieme ristretto | **NO-GO** | tetto 0,9%, toglie strumenti usati in 5 turni su 27 | convincente sul tempo; effetto sulla qualita' ignoto |
| Argomenti | **NO-GO** | un solo rifiuto dello schema in 6.137 chiamate; il costo e' nelle scritture | convincente |
| Context routing | **NO-GO** | le regole trovano il file nei primi tre nel 76-85% dei casi, ma non c'e' un passo da togliere | media |
| Triage degli errori | **NO-GO** | "riprova" quasi non esiste | convincente su questi dati |
| Scelta del modello | **NO-GO** | tetto 2,4%, e cambiare modello perde la cache | convincente su una GPU sola |
| Workflow | **NO-GO per ora** | tre turni su 136 | inconcludente |
| Triage delle verifiche | **NO-GO** per la verifica automatica | in perdita sull'holdout; il codice di uscita basta gia' | convincente nella versione prudente |
| Gestione del contesto | **CONDITIONAL GO**, solo in ombra | miglior segnale appreso, tetto 2-4%, instabile fra i due insiemi | inconcludente |
| Terminazione | **NO-GO** | chi continua riesce di piu'; i verdi mentono | media: 29 coppie |
| Scheduling | **CONDITIONAL GO**, solo codice | letture accorpabili 4,9% [3,5-6,5]; manca la prova dal vivo | inconcludente |

Nessuna famiglia ottiene un GO pieno.

## Cosa resta a Glimmer

- **Scrivere e correggere codice:** 48,5% del tempo, ed e' il lavoro vero.
- **Il ragionamento fra un passo e l'altro:** 74% del testo generato. La scelta della mossa e' il suo residuo.
- **Scrivere il piano e decidere quando fermarsi:** un errore costa il compito intero.
- **Giudicare se la soluzione e' giusta:** nessun segnale leggero separa le corse riuscite dalle altre.

Restano invece al codice deterministico permessi, sandbox, guardie, esito delle verifiche e validazione.

## Roadmap

**7 giorni**
1. Quando Glimmer e' libero: 12 turni facili in ombra, circa 20 minuti, per controllare che l'accordo dal vivo
   somigli al 47% dell'holdout.
2. Misurare il riuso del prompt con richieste ripetute, coda riscritta contro coda aggiunta: circa 30 minuti.
3. Se Filfar autorizza i pesi: mmBERT-small e il reranker sullo stesso banco. Servono dati nuovi per la prova
   finale, perche' questo holdout e' gia' stato aperto.

**30 giorni**
1. Se il punto 2 conferma il tetto, progettare un prompt che cresce solo in coda con un limite alla lunghezza.
   Confronto A/B entro 5 ore di Glimmer.
2. Ombra accesa nell'uso normale, per arrivare ad almeno 300 turni nuovi.
3. Accorpare le letture con un sollecito deterministico, provato nello stesso A/B.

**90 giorni**
1. Rivalutare solo la gestione del contesto, con i dati nuovi. Fine-tuning soltanto se il lineare vince ancora
   e il tetto supera il 3%.
2. Se nulla supera i criteri, togliere `verifica_automatica` e `strumenti_essenziali` dal codice.
