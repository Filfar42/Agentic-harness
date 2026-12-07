# Archivio

Analisi, audit e script di misura di agosto e settembre 2026, scritti durante
lo sviluppo. Stavano in `claude output/` nella radice del repository; sono qui
dal 07/12/2026, quando la radice e' stata ripulita.

Non sono codice dell'harness e non girano nei test: sono la memoria delle
decisioni che i commenti del codice citano. Gli script (`analisi_think.py`,
`misura_contesto.py`, `verifica_pensiero.py`) leggono le sessioni nel formato
di allora: vedi la nota nel README principale sul `.jsonl`.

Cosa e' stato tolto nello stesso giorno, e dove ritrovarlo nella storia git
(commit precedente alla pulizia, `b3867c3`):

- `MANIFEST-SHA256.json`: 174 sha su 177 non corrispondevano piu' ai file, e
  3 file non esistevano. Git fa gia' lo stesso lavoro.
- `artifacts/`: la patch e i log dei test del 14/09, le immagini della
  mascotte e lo script di bundle del 15/09.
- `blocchi-di-lavoro.patch`: gia' applicata (`9b11752`). L'unico file che non
  torna e' `web_mobile/index.html`, cambiato dopo dal commit del QR (`b3867c3`).
