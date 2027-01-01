---
nome: regole-dei-calcoli
descrizione: valore tipico, confini della giornata e letture da scartare nei dati dei sensori
termini: sensori, giornate, letture
---
- Il valore tipico e' la mediana. La media e' gia' stata provata: basta un picco per rovinarla.
- La giornata va dalle 6 del mattino alle 6 del giorno dopo e porta la data di quando comincia.
- I valori che escono hanno un decimale.
- Una giornata con meno di 4 letture buone non e' affidabile e vale `None`.
- Il sensore `S3` e' guasto: non si conta da nessuna parte.
