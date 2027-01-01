# Skill e memoria fra una chat e l'altra

Protocollo del 30 dicembre 2026, scritto prima di qualunque corsa con Glimmer. Filfar ha chiesto di capire perché il modello non le usa, provare se forzarle rende e, solo in quel caso, forzarle con l'harness. **La prova con Glimmer aspetta il suo sì.**

## Perché oggi non si usano

Dalle 26 conversazioni salvate fra il 6 e il 21 dicembre e dal codice di `main` (`f13f3de`).

| Che cosa | Quante volte | Perché |
| --- | --- | --- |
| Memoria del progetto, scritta dall'harness a fine turno | 0 | Parte solo se la cartella è registrata come progetto. Nelle impostazioni l'elenco dei progetti è vuoto |
| `manage_memory`, chiamata dal modello | 0 | Il modello legge solo «Salva, elenca o rimuove un fatto stabile sul progetto». Il prompt di sistema nomina piano e note, non questo strumento, e non dice quando usarlo |
| Skill | 2, tutte e due sbagliate | Le sceglie l'harness da parole della richiesta, non il modello. Ce n'era una sola, d'esempio, sul rilascio di questo repository |

Le skill, quando arrivano, vengono seguite anche se non c'entrano. Il 21 dicembre «tieni come etichetta la **versione** corta» ha richiamato quella del rilascio in una cartella di fogli Excel. Glimmer ha dubitato in più passi, poi ha creato `core/config.py` con `APP_VERSION`, e un `pyproject.toml` che ha tolto subito dopo. Il 7 dicembre era successo con «i **tag** delle linee», senza danni. La skill ora sta in `.agente/skills/` di questo repository, dove vale solo qui.

Le prove di dicembre non dicono niente su questo: `manage_memory` e la memoria del progetto erano spente in tutte.

## Che cosa dicono gli studi

- Una guida scritta a mano, adatta al compito, aiuta: dal 33,9 al 50,5% di compiti riusciti su 18 configurazioni ([SkillsBench](https://arxiv.org/abs/2602.12670)).
- Offrirla non basta: in una prova di Vercel il modello non l'ha aperta nel 56% dei casi e il risultato era uguale a non averla (53%). Con l'istruzione esplicita saliva al 79%, con il testo già nel contesto al 100% ([Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)).
- I file di istruzioni generali sul repository in media non aumentano i successi e costano oltre il 20% in più ([arXiv 2602.11988](https://arxiv.org/abs/2602.11988)).
- La memoria è decisiva solo se il compito dipende da fatti detti prima ([arXiv 2609.05441](https://arxiv.org/pdf/2609.05441)). Su lavori di programmazione comuni, 11 combinazioni su 12 di modello e sistema di memoria non superano l'assenza di memoria ([VibeMemBench](https://arxiv.org/pdf/2609.23570)).

Nessuno di questi studi ha provato Glimmer.

## Che cosa si prova

**1. Domande singole.** Otto messaggi: sei con un fatto da ricordare, due no. Glimmer chiama `manage_memory`? Tre varianti: come oggi, con la descrizione lunga dello strumento, con una frase nel prompt che dice quando salvare. Due giri, 48 risposte.

**2. Coppie di chat.** Sei piccoli progetti. Nella prima chat si chiede una funzione e si dicono le regole della casa: come si scrivono gli importi, da che giorno parte la settimana, quali sensori sono guasti. Nella seconda, una chat nuova nella stessa cartella, si chiede un altro pezzo senza ripeterle. La seconda parte quattro volte dalla stessa cartella:

| Modo | Che cosa sa la seconda chat |
| --- | --- |
| `niente` | Solo i file, come oggi |
| `elenco` | Nome, descrizione e percorso di una procedura scritta a mano. Deve decidere lui di aprirla |
| `skill` | La stessa procedura, già nel contesto: la mette l'harness |
| `memoria` | Le voci che l'harness ha fatto scrivere a Glimmer in fondo alla prima chat, con la funzione che c'è già |

Due giri: 12 prime chat e 48 seconde chat. Il resto è l'harness di oggi, revisore compreso. Le varianti stanno solo in `scripts/prova_memoria.py`.

**Durata:** circa 3 ore, fra 2 e 4 e mezza, con un tetto di 20 minuti a turno. È una stima: i compiti della conferma, più difficili, hanno preso da 4 a 27 minuti a turno, mediana 8 e mezzo. Non serve riavviare Basalt.

## Misure

Il giudice è un programma con 53 casi in tre gruppi: 31 `memoria` (serve una regola detta prima), 2 `aggiornata` (la richiesta nuova cambia una regola vecchia e deve vincere), 20 `autonoma` (basta la richiesta). In più: procedura aperta o no, voci salvate, tempo e passi.

## Criteri

Su due giri i casi sono 62 `memoria`, 4 `aggiornata` e 40 `autonoma`.

| Domanda | Sì se |
| --- | --- |
| Le regole nel contesto servono? | `skill`: almeno 50 casi `memoria` su 62, almeno 20 più di `niente`, e casi `autonoma` al massimo 2 in meno |
| Glimmer apre le procedure da solo? | `elenco`: aperta in almeno 10 chat su 12, con al massimo 5 casi `memoria` meno di `skill` |
| La memoria automatica basta? | `memoria`: almeno 40 casi `memoria` su 62, almeno 20 più di `niente`, almeno 3 su 4 `aggiornata`, e casi `autonoma` al massimo 2 in meno |
| Basta spiegargli lo strumento? | `lunga` o `frase`: almeno 10 fatti salvati su 12, e al massimo 1 su 4 dove non serviva |

## Che cosa cambierebbe nell'harness

- **Passa la memoria:** ogni cartella in cui si lavora diventa un progetto da sola. Oggi va registrata a mano. Da risolvere prima: cartelle come `qwen4`, dove dieci chat parlavano di cose diverse e la memoria si riempirebbe di regole che non c'entrano.
- **Passa `elenco`:** le skill si offrono come elenco e sceglie Glimmer, al posto delle parole chiave, che finora hanno sbagliato due volte su due.
- **Passa solo `skill`:** serve un modo migliore di sceglierle, per esempio legarle alla cartella.
- **Non passa niente:** si toglie quello che non serve.

L'unione su `main` la decide Filfar.

## Limiti

- I compiti sono fatti perché le regole servano: `niente` parte svantaggiato per costruzione. La prova dice se il meccanismo le porta a destinazione e se Glimmer le segue, non quanto spesso servano nei lavori veri.
- Nelle conversazioni di dicembre, fuori dalle prove, quasi nessun lavoro è continuato in una chat nuova. Il guadagno pratico dipende da quanto spesso succederà.
- Una procedura per volta: non si misura la scelta fra molte.
- Non misura se una guida generale («prova ogni regola») rende Glimmer più bravo. Un controllo simile è già stato provato in E1 e non è passato.

## Controlli senza modello, 30 dicembre

Il giudice dà pieno punteggio alla soluzione di riferimento. Una soluzione corretta ma ignara delle regole passa 20 casi `autonoma` su 20 e 2 casi `memoria` su 31. I sei compiti girano da cima a fondo contro un server finto, e ogni modo porta nel contesto solo quello che deve.

## Comandi

```
python scripts/prova_memoria.py domande --api http://HOST:8090 --out CARTELLA/domande
python scripts/prova_memoria.py turni --api http://HOST:8090 --image IMMAGINE --out CARTELLA/turni
python scripts/prova_memoria.py riepilogo --out CARTELLA/turni
```

Si può fermare e riprendere: un turno finito non si rifà. Se nel frattempo la base cambia (strumenti nuovi, testi corti), `--repo` indica il checkout, uguale per tutti i modi.

## Base della prova, 31 dicembre

Il codice dell'harness in prova è `c066bee` (`--repo`): main f13f3de più il ramo degli strumenti `claude/project-thread-2lbk78`, con i testi di oggi e il piano, senza le varianti della prova su prompt e piano. Gli script sono quelli di questo ramo. La PR 34 (main 55b395c) non è nella base: conserva i test scritti da Glimmer fra le richieste della stessa chat, mentre qui la seconda chat è una conversazione nuova, che parte senza anche nell'app.

Scelto prima di partire. Provato contro un server finto con questa base: domande e due progetti in tutti i modi, nessun errore, stessa impronta nei quattro modi.

## Esiti

> **Correzione, 1 gennaio 2027.** Lo script applicava il modo anche al revisore, che nell'app non riceve le procedure e non scrive la memoria. Quindi:
>
> - **`memoria` (54/62) non è valido:** la memoria la scriveva prima il revisore e poi l'autore. Cade anche la spiegazione degli 8 casi persi.
> - **`elenco` e `skill` (62/62) vanno rifatti o letti con cautela:** anche il revisore aveva la procedura, e può avere corretto errori che nell'app resterebbero. Che l'autore la apra da solo 12 volte su 12 resta vero: si conta sulle sue chiamate.
> - **Restano validi** `niente` (23/62), le domande singole e il fatto che nelle prime chat Glimmer non ha mai chiamato `manage_memory`.

Prova del 31 dicembre, dalle 19:39 alle 21:31: 48 domande e 60 turni, tutti validi, nessuno scartato.

| Modo | Casi `memoria` | `aggiornata` | `autonoma` | Lavori perfetti | Tempo mediano | Contro `niente` |
| --- | --- | --- | --- | --- | --- | --- |
| `niente` | 23/62 | 4/4 | 38/40 | 1/12 | 99 s | |
| `elenco` | 62/62 | 4/4 | 40/40 | 12/12 | 90 s | 11 meglio, 1 pari |
| `skill` | 62/62 | 4/4 | 40/40 | 12/12 | 87 s | 11 meglio, 1 pari |
| `memoria` | 54/62 | 4/4 | 40/40 | 7/12 | 109 s | 9 meglio, 3 pari |

| Domanda | Esito |
| --- | --- |
| Le regole nel contesto servono? | Sì: 62, cioè 39 più di `niente` |
| Glimmer apre le procedure da solo? | Sì: 12 chat su 12, stessi casi di `skill` |
| La memoria automatica basta? | Sì: 54, cioè 31 più di `niente` |
| Basta spiegargli lo strumento? | Nelle domande singole sì (oggi 9/12, `lunga` 10/12, `frase` 12/12, falsi 0/4), ma vedi sotto |

- **Da solo non salva mentre lavora.** Nelle 12 prime chat aveva `manage_memory` con la descrizione di oggi e non l'ha mai chiamato, mentre a domanda singola lo chiama 9 volte su 12. `lunga` e `frase` non sono state provate dentro un lavoro intero: il loro sì non dice che lì funzionerebbero.
- **La memoria automatica perde per come viene scritta, non per come viene letta.** Gli 8 casi persi, in 5 turni, riguardano regole che nelle voci mancano (`1_scorte`, `1_sensori`), sono solo nominate (`2_rubrica`: «sono definite») o sono accorciate (`turni`: manca che le matricole possono arrivare come numeri).
- **Senza regole Glimmer non avvisa.** In `1_fatture.niente` ha cercato le note, non ha trovato niente ed è andato avanti con «convenzioni usuali italiane». Non poteva fare domande: lo strumento è escluso dalla prova.
- `2_sensori.niente` ha 5 casi su 5 perché la prima chat aveva scritto le regole in una docstring: scriverle nel codice è un'altra strada che funziona.
- `elenco` e `skill` partono da un testo completo scritto a mano: 62 su 62 è il massimo raggiungibile, non quello che succede da solo. `aggiornata` ha 4 casi soltanto e li passa anche `niente`: non distingue i modi.

## Seconda prova: la memoria riscritta

Dopo gli esiti Filfar ha scelto di accendere la memoria in tutte le cartelle, tenendo solo le regole dette da chi usa l'harness. È cambiata la richiesta fatta a Glimmer a fine turno: regole intere, tutte, una per voce, niente stato dei lavori.

**Primo giro, 1 gennaio, 12:34-13:09: non valido.** 24 turni, 62/62 `memoria`, 4/4 `aggiornata`, 40/40 `autonoma`, ma con lo stesso difetto: la memoria la scriveva prima il revisore, e in 10 chat su 12 l'autore non l'ha poi cambiata. Non dice che cosa scriverebbe l'autore da solo, che è quello che succede nell'app.

**Rifatta**, con lo script corretto e un test che lo controlla: 12 prime chat, 12 seconde chat `memoria` e 12 `elenco`, in una cartella non registrata, sul codice di questo ramo. Circa 55 minuti. Criteri fissati prima di partire:

- **Memoria:** resta se passa almeno 50 casi `memoria` su 62 e almeno 38 `autonoma` su 40. Il confronto con i 54 di prima non vale più: 50 è la soglia che la prima prova chiedeva a `skill`, più severa dei 40 chiesti alla memoria.
- **Elenco:** resta se la procedura è aperta in almeno 10 chat su 12 e passano almeno 50 casi `memoria` su 62.
- **Limite:** i compiti sono gli stessi su cui si è visto che cosa si perdeva, quindi un buon esito qui vale meno che su compiti nuovi.

```
python scripts/prova_memoria.py turni --non-registrata --modi memoria elenco --api http://HOST:8090 --image IMMAGINE --out CARTELLA/uscita3
```

### Esiti della prova rifatta, 1 gennaio, 14:26-15:20

36 turni, tutti validi, codice `27cf6a5`. La memoria risulta scritta una volta sola per chat, dall'autore.

| Modo | Casi `memoria` | `aggiornata` | `autonoma` | Lavori perfetti | Tempo mediano |
| --- | --- | --- | --- | --- | --- |
| `memoria` | 62/62 | 4/4 | 40/40 | 12/12 | 88 s |
| `elenco` | 62/62 | 4/4 | 40/40 | 12/12 | 96 s, procedura aperta 12/12 |

**Passano tutti e due.** Le 46 regole dette per il progetto nelle 12 prime chat sono tutte nella memoria, con le eccezioni.

- **Il testo nuovo non è confrontato con il vecchio:** del vecchio non c'è una misura valida. `niente` (23/62) viene dalla prova del 31 dicembre, su un codice un po' diverso.
- **Restano voci di troppo.** Nelle prime chat 6 su 69 descrivono solo la funzione chiesta. Nelle seconde quasi tutte le 26 aggiunte sono così, e 3 sono scelte di Glimmer, non regole di chi lo usa.
- **Con molte chat la memoria può riempirsi.** Le voci sono al massimo 40, poi le nuove si rifiutano. Con due voci in più a chat ci si arriva in una ventina di chat nella stessa cartella. La prova ne fa due e non lo misura.
- **Una regola cambiata si aggiorna:** in `sensori`, quando la richiesta dice che S3 è riparato, la voce è stata corretta in tutti e due i giri.
