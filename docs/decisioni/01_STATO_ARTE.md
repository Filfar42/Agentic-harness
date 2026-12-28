# Stato dell'arte

Letti sulla fonte primaria: pagina arXiv o testo del PDF per i lavori, model card e documentazione per i
modelli. **[D]** = dimostrato dagli autori con esperimenti; **[R]** = rivendicato o argomentato;
**[I]** = ipotesi nostra. "Solo abstract" e' indicato dove vale.

## I punti di partenza chiesti

| Lavoro | Cosa mostra | Cosa non mostra |
|---|---|---|
| NVIDIA, 2506.02153 | **[R]** I piccoli modelli bastano per molti compiti degli agenti | E' un position paper. Non abbiamo trovato una verifica empirica successiva degli stessi autori |
| FunctionGemma 270M | **[D]** BFCL semplice 61,6, multiplo 63,5, parallelo 39; Mobile Actions da 58 a 85% dopo il fine-tuning | Nasce per essere addestrato sul proprio dominio; 32K di contesto |
| AgentRouter, 2609.22951 | **[D]** Classificatore da 12M: -72% di costo al 97,3% della qualita' | Flussi di 4-12 passi, addestrato su 2.400 traiettorie; ignora la cache |
| RouteLLM, 2406.18665 (solo abstract) | **[D]** Costo piu' che dimezzato "in certi casi", con dati di preferenza | L'abstract non parla di agenti a piu' passi ne' di cache |

## Cosa cambia quando si conta la cache

- **TurnCost, 2610.15093 [D, replay di 600 traiettorie]:** ignorare la cache sovrastima i risparmi di circa
  7 volte. Il risparmio dello scambio di modello scende dal 14,7% allo 0,4%. Il numero di turni spiega l'84%
  della varianza del costo, la dimensione delle osservazioni il 4%.
- **Don't Break the Cache, 2601.06007:** stesso avvertimento sul prefisso stabile.
- Sul nostro sistema l'effetto e' lo stesso per un'altra via: Glimmer rilegge quasi tutto il prompt anche
  senza cambiare modello, quindi il costo dei passi leggeri e' lettura.

## Sostituire componenti

- **Component Replacement, 2609.39989 [D, rassegna]:** 348 studi vagliati, 33 confronti eseguiti
  sull'esito del compito, 14 con una misura di incertezza. L'accuratezza locale non prevede il beneficio.
- **Specialize by Subtraction, 2612.08852 [D]:** un sottoinsieme fisso di tool taglia il 24% del costo a
  pari completamento su 50 compiti; su SWE-bench Pro l'intervallo comprende un aumento.
- **Relay-Router, 2612.10269 [D]:** un router da 4B con un solo passaggio di mano: -42% di costo, -0,5% di
  successo in media, -2,1% nel caso peggiore.
- **Regex contro encoder, 2609.34326 [D]:** per l'instradamento le regex valgono circa quanto i piccoli encoder.

## Fermarsi e riprovare

- **Continue or Restart, 2610.35971 [D, 147.002 tracce]:** prevedere il fallimento dentro lo stesso compito ha
  AUC intorno a 0,50. Continuare batte ripartire in 216 configurazioni su 224.
- **Termination Lag, 2611.14960 [D]:** il 35-60% dei passi arriva dopo la soluzione, ma l'1-8% delle volte
  proseguire disfa una patch giusta.
- **Done But Still Working, 2611.22901 [D]:** fermarsi quando la stessa patch passa due volte risparmia il 23%;
  la non inferiorita' non e' stabilita.

## Speculazione

- **PASTE, 2603.18897 [D]:** indovina la chiamata seguente nel 27,8% dei casi.
- **Speculative Macro Commit, 2609.03236 [D]:** -18,6% di latenza con un modello di bozza da 4B.
- **ETA, 2611.23239 [D]:** gli strumenti erano il 4,1% del tempo. Da noi sono il 5,4%: c'e' poco da anticipare.

## Contesto

- **Complexity Trap, 2508.21433 [D]:** nascondere le osservazioni vecchie vale quanto riassumerle, a meta' costo.
- **SWE-Pruner, 2601.16746; Agentic-Grep, 2612.13150; Embeddings vs Grep, 2611.20455:** da rileggere se si
  riapre il recupero dei file. Qui i progetti sono piccoli e il tema pesa poco.

## Candidati e compatibilita'

| Modello | Licenza | Parametri | Contesto | Su Basalt | Addestrabile qui |
|---|---|---|---|---|---|
| Regole, lineare in Python | nostra | meno di 10.000 | - | non serve | si', in secondi |
| mmBERT-small | MIT | 140M | 8.192 | no | si' sulla CPU, lento **[I]** |
| ModernBERT-base | Apache 2.0 | 149M | 8.192 | no | come sopra; soprattutto inglese |
| Qwen3-Reranker-0.6B, Qwen3-Embedding-0.6B | Apache 2.0 | 0,6B | 32K | no | non sulla CPU **[I]** |
| FunctionGemma 270M | Gemma, accesso da accettare | 270M | 32K | no | serve una GPU **[I]** |
| Laya | Apache 2.0 | 421M | non verificato | no, ha un suo server | non verificato |
| Jev | servizio esterno | - | - | no | escluso: manderebbe fuori i dati |

Basalt documenta modelli da 12B in su e GPU NVIDIA Blackwell. Non abbiamo trovato inferenza su CPU ne'
endpoint per embedding o rerank. Gli adattatori LoRA sono supportati, ma sul modello gia' caricato.
