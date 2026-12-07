"""I pezzi di ``core/tools.py`` che stanno in piedi da soli.

``core/tools.py`` era arrivato a 4.810 righe: guard-rail dei comandi, schemi di
function calling, anteprima, ricerca online e tutti gli altri tool nello stesso
file. Una modifica agli schemi (testo per il modello) e una al guard-rail (la
sicurezza del disco) finivano nello stesso diff e nella stessa revisione.

Qui stanno i pezzi senza dipendenze circolari verso ``core/tools.py``. Il
modulo ``core/tools.py`` li ri-esporta con gli stessi nomi, perche' server,
test e script li importano da li': ``from core.tools import TOOLS_SCHEMA``
continua a funzionare.
"""
