# Mappa delle decisioni

Base: 136 turni, 5.855 passi, 6.137 chiamate a strumenti. Il modello lavora 118.098 s, gli strumenti 6.691 s.
Le quote sono del tempo del modello. I tetti suppongono un decisore perfetto e gratuito.

## Dove va il tempo

| Mossa | Quota del tempo | Mediana per passo |
|---|---|---|
| Scrivere | 48,5% | 20,9 s |
| Verificare | 14,8% | 9,1 s |
| Leggere | 12,3% | 5,3 s |
| Piano | 10,5% | 11,8 s |
| Nessuno strumento (risposte) | 5,6% | 14,7 s |
| Cercare | 3,7% | 11,7 s |
| Eseguire altro | 3,5% | 12,3 s |

Il 10% dei passi piu' lunghi prende il 47% del tempo. Il 74% del testo generato e' ragionamento.

## Le dieci famiglie

| Famiglia | Frequenza | Forma | Informazioni minime | Se sbaglia | Tetto |
|---|---|---|---|---|---|
| Tool routing: quale mossa | ogni passo | 8 classi | ultime 3 mosse e il loro esito | un passo perso | 2,4% (scrittura dei passi leggeri) |
| Tool routing: quali strumenti mostrare | una volta per turno | scelta multipla | richiesta e strumenti gia' usati | capacita' persa | 0,9% |
| Argomenti | 6.137 chiamate | generazione strutturata | stato e contenuto dei file | modifica sbagliata | 4% del testo, fuori dalle scritture |
| Context routing: quale file | circa 1 passo su 4 | ordinamento | file gia' toccati, ultimo esito | una lettura inutile | compreso nelle letture: 4,9% accorpabili |
| Triage degli errori | 413 comandi falliti | 3 classi | codice di uscita, coda dell'output | ripetere a vuoto | circa 0: un solo "riprova" nei dati |
| Scelta del modello | ogni passo | 2 classi | mosse precedenti | qualita' persa, cache persa | 2,4% |
| Workflow (delega, lavoratori) | 3 turni su 136 | 3 classi | richiesta, piano | perimetri che si pestano | non misurabile |
| Triage delle verifiche | 1.507 verifiche | regola | codice di uscita, runner | **falso successo** | 7,4% se la verifica parte da sola |
| Gestione del contesto | ogni passo | 2 classi per lettura | eta', riletture, scritture | rilettura | 1,8% sviluppo, 4,0% holdout |
| Terminazione | una per turno | 2 classi | stato delle verifiche | lavoro troncato | alto ma rischioso, vedi sotto |
| Scheduling | ogni passo | regola | dipendenze fra chiamate | effetti fuori ordine | 4,9% letture; strumenti 5,4% in tutto |

**Terminazione.** La mediana e' il 65% del tempo speso dopo la prima verifica verde. Sembra spreco, ma dentro lo
stesso compito le corse piu' lunghe riescono **di piu'** (AUC 0,83 sui passi, solo 29 coppie). E 31 verdi
dichiarati su 41 erano sbagliati secondo il giudice nascosto.

## Costi e benefici

| Costo di costruzione | Beneficio possibile basso | Beneficio possibile medio o alto |
|---|---|---|
| Basso | insieme ristretto di strumenti, spunta del piano | accorpare le letture, verifica automatica |
| Alto | mossa successiva, scelta del modello, triage degli errori | **riuso del prompt fra i passi (fino al 53%)** |

L'ultima voce non e' una decisione e non richiede un modello. E' comunque il risultato piu' utile del profilo.
