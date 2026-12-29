# E2, prova offline (29/12/2026)

Script e dati grezzi del verdetto su E2. Nessun turno di Glimmer, nessuna modifica all'harness.

- `copie.py`: rigiudica il lavoro prima della revisione, subito dopo e alla consegna (`copie_*.jsonl`).
- `scoperta.py` e `gen/`: generatori e proprieta' su lavori giusti, sbagliati e difetti iniettati (`scoperta_*.json`).
- `incrocio.py`, `incrocio_dentro.py`, `an.py`: test di Glimmer (autore e revisore) su soluzioni giuste e difetti iniettati (`incrocio_e1.jsonl`).

Risultati: programma vero 7 lavori sbagliati su 9 e 19 difetti iniettati su 21; proprieta' 17 su 19 (gonfiato, alcuni difetti erano gia' noti) e 7 su 24.

Da sapere:
- `scoperta_sql.json` contiene solo i tre lavori `dif`: il processo si e' interrotto. I tre `mod` sono stati girati a parte, tutti e tre trovati (16, 20 e 20 differenze).
- In `scoperta_binari.json` i 7 scarti al giro 16 sono `pack('3f', 3.5e38)` nativo: `struct` da' infinito, la soluzione alternativa da' errore. Non contano come difetto iniettato trovato.
- `gen/permessi.py`, proprieta' `ordine`: la prima versione era sbagliata e accusava i lavori giusti; qui c'e' quella corretta.
- I percorsi in `elenco.py` puntano a `e1-esiti`, `e1-prova` e a una cartella temporanea di questo PC.
