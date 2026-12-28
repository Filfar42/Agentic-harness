# Regressioni e modi di fallire

## Provati

| Guasto | Cosa succede | Prova |
|---|---|---|
| Il decisore lancia un errore | astensione, decide Glimmer | `tests/test_decisioni.py` |
| Risposta malformata, vuota o con classe inventata | astensione | idem |
| Probabilita' NaN, fuori scala o che sommano a piu' di 1 | astensione | idem |
| Il decisore non risponde | si abbandona allo scadere del tempo | idem |
| Guasti ripetuti | spento dopo tre | idem |
| Verifica automatica rossa dopo una rilanciata verde | il turno non si dichiara verde | idem |
| Comando con shell, riparazioni automatiche o uscita dalla cartella | non viene rilanciato | idem, 16 casi |
| Modalita' ombra accesa | stesso numero di chiamate e di messaggi al modello | idem |

Passano anche i gruppi di test vicini: falsi successi, regole, revisore, verifiche, ciclo, impostazioni, server.
La suite completa e il red team in Docker **non** sono stati lanciati, per non disturbare E1 su questo PC.

## Osservati nei dati

- **Imitare non e' migliorare.** 31 verdi su 41 erano sbagliati: un modello addestrato a imitare Glimmer
  imparerebbe anche a chiudere troppo presto.
- **Regole larghe sugli errori.** La regola "timeout vuol dire riprova" sbaglia quasi sempre: il triage a regole
  fa il 28%, peggio che rispondere sempre "cambia approccio".
- **Il vantaggio del lineare sul contesto e' instabile.** Perde sullo sviluppo e vince sull'holdout. Cambia la
  proporzione delle classi: "serve" e' un terzo dei casi nel primo e l'82% nel secondo.
- **La verifica rilanciata raramente e' quella giusta.** Dopo una scrittura il modello verifica nel 54-67% dei
  casi, ma con lo stesso comando solo nel 9-14%.
- **Uno strumento nascosto non si recupera.** Se la richiesta non lo nomina, il modello non sa che esiste.

## Non provati

Lingue diverse dall'italiano e dall'inglese, contesti lunghi con distrattori per un encoder, richieste fuori
distribuzione, conflitto per la memoria della GPU. Hanno senso solo con un modello neurale in funzione.
