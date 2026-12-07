"""Il guard-rail dei comandi: cosa ``run_command`` rifiuta prima di eseguire.

E' il pezzo di sicurezza del disco, e sta da solo perche' si rilegge da solo:
cambiarlo non deve passare in mezzo a 4.000 righe di tool e schemi.
"""

from __future__ import annotations

import posixpath
import re
import shlex


# Comandi rifiutati a prescindere: un LLM locale che sbaglia un path puo'
# altrimenti cancellare il disco. Non e' una sandbox vera, e' un guard-rail.
#
# Fuori dalla sandbox (``sandbox = "host"``) questo elenco e' tutto quello che
# c'e' fra il modello e il disco dell'utente, e resta severo com'era: qualunque
# rimozione ricorsiva o forzata viene rifiutata, perche' li' un percorso
# relativo puo' puntare ovunque.
DANGEROUS_PATTERNS = (
    # Il ``-`` davanti al gruppo che contiene ``r``/``f`` e' obbligatorio: senza,
    # ``[a-zA-Z]*[rf]`` combaciava con il **nome del file**, e ``rm file.txt``
    # o ``rm requirements.txt`` chiedevano conferma come un ``rm -rf /``.
    # Verificato su tredici casi. Una guardia che scatta sulle cancellazioni
    # ordinarie insegna a premere "sì" senza leggere, che e' il modo in cui una
    # conferma smette di proteggere.
    re.compile(r"\brm\s+(?:-[a-zA-Z-]+\s+)*-(?:[a-zA-Z]*[rf]|-(?:recursive|force))", re.I),
    re.compile(r"\bdel\s+/[sqf]", re.I),
    re.compile(r"\bformat\s+[a-z]:", re.I),
    re.compile(r"\bmkfs\b", re.I),
    re.compile(r":\(\)\s*\{.*\};\s*:", re.S),  # fork bomb
    re.compile(r"\bshutdown\b|\breboot\b", re.I),
    re.compile(r"\bRemove-Item\b.*-Recurse", re.I),
    re.compile(r">\s*/dev/sd[a-z]", re.I),
    # Le forme di Windows e quelle che non passano da ``rm``. La postazione
    # dell'utente e' Windows, e la review del 07/12/2026 le ha trovate tutte
    # libere: ``rmdir /s /q ..``, ``rd /s /q C:\Users``, ``cmd /c "rd /s /q .."``,
    # ``powershell -c "ri .. -r -fo"``, ``find .. -delete``, ``git clean -fdx``,
    # ``shutil.rmtree('..')``. Come per ``rm``, si guarda la forma ricorsiva:
    # ``rd build`` o ``del file.txt`` cancellano una cosa sola e restano liberi.
    re.compile(r"\b(?:rmdir|rd)\s+(?:/[a-z]\s+)*/s\b", re.I),
    # PowerShell: ``rm``, ``ri``, ``del``... sono alias di Remove-Item, e
    # ``-r`` abbrevia ``-Recurse``.
    re.compile(r"\b(?:Remove-Item|ri|rm|del|erase|rmdir|rd)\b[^|;&\n]*\s-(?:r|recurse)\b", re.I),
    re.compile(r"\bfind\b[^|;&\n]*\s-delete\b", re.I),
    # Solo con -f/--force: senza, git clean non cancella niente (-n e' la prova).
    re.compile(r"\bgit\s+clean\b[^|;&\n]*\s(?:-[a-z]*f|--force)", re.I),
    re.compile(r"\brmtree\s*\(", re.I),
)
# Un'avvertenza che vale per tutta questa lista: in modalita' ``host`` e' una
# rete, non un confine. Qualunque interprete (``python -c``, ``node -e``) puo'
# cancellare senza assomigliare a nessuna di queste righe. Il confine vero e'
# la sandbox Docker, che resta il default.

# Quello che resta vietato **anche dentro la sandbox**, perche' non e' una
# cancellazione di file: e' un attacco alla macchina o al disco a blocchi. Il
# container condivide il kernel con l'host, quindi non sono innocui li' dentro.
IRREPARABILI = (
    re.compile(r"\bmkfs(\.\w+)?\b", re.I),
    re.compile(r"\bformat\s+[a-z]:", re.I),
    re.compile(r":\(\)\s*\{.*\};\s*:", re.S),          # fork bomb
    re.compile(r"\b(shutdown|reboot|halt|poweroff)\b", re.I),
    re.compile(r">\s*/dev/(sd[a-z]|nvme\d|hd[a-z])", re.I),
    re.compile(r"\bdd\b[^|;&]*\bof=/dev/", re.I),
)

# Verbi che cancellano. Servono solo a decidere **su quali argomenti** guardare:
# la decisione non la prende piu' il verbo, la prende il bersaglio.
VERBI_DISTRUTTIVI = frozenset(
    {"rm", "rmdir", "unlink", "shred", "del", "erase", "remove-item", "ri", "rd"}
)
# Separatori di comando dentro una stessa riga di shell.
_SEPARATORI = re.compile(r"\s*(?:&&|\|\||[;|&\n])\s*")


def _bersagli_di(segmento: str) -> list[str]:
    """Gli argomenti non-opzione di un segmento, se il segmento cancella."""
    try:
        pezzi = shlex.split(segmento, posix=True)
    except ValueError:
        # Virgolette non chiuse: non si capisce cosa tocchi. Si tratta come un
        # comando che cancella tutto, cioe' lo si guarda col massimo sospetto.
        pezzi = segmento.split()
    # Assegnazioni d'ambiente in testa (FOO=bar rm ...): non sono il comando.
    while pezzi and re.match(r"^\w+=", pezzi[0]):
        pezzi.pop(0)
    if not pezzi:
        return []
    verbo = pezzi[0].rsplit("/", 1)[-1].lower()
    if verbo not in VERBI_DISTRUTTIVI:
        return []
    return [p for p in pezzi[1:] if not p.startswith("-")]


def _fuori_dal_recinto(bersaglio: str, workdir: str) -> bool:
    """Il bersaglio esce dalla cartella montata, o **e'** la cartella montata?

    Dentro la sandbox il kernel garantisce che l'unica cosa scrivibile sia
    ``workdir``: cancellare li' dentro e' lavoro normale, ed e' il motivo per
    cui il blocco per verbo era diventato una tassa (tre rifiuti di fila su un
    ``rm -r __pycache__`` nella sessione del 19/08/2026, che e' esattamente
    cio' che l'utente aveva chiesto di fare). Restano fuori due casi:

    * il bersaglio punta **sopra** il recinto -- percorso assoluto altrove,
      ``~``, una lettera di unita' Windows, una variabile che non sappiamo
      risolvere, o abbastanza ``..`` da uscire;
    * il bersaglio **e'** il recinto, o il suo contenuto in blocco: quella e'
      la cartella di lavoro dell'utente, non un file di scarto.
    """
    t = bersaglio.strip().strip("\"'")
    if not t:
        return False
    if t.startswith("~") or t.startswith("$") or "$(" in t or "`" in t:
        return True
    if re.match(r"^[A-Za-z]:[\\/]", t) or t.startswith("\\\\"):
        return True
    base = workdir if t.startswith("/") else workdir + "/"
    intero = t if t.startswith("/") else base + t
    norm = posixpath.normpath(intero)
    # ``normpath`` non tocca i glob: '/work/*' resta '/work/*'. Un bersaglio
    # che e' solo un glob sulla radice svuota il progetto tanto quanto la
    # radice stessa, e va trattato allo stesso modo.
    if norm in (workdir, workdir + "/*", workdir + "/.*"):
        return True
    return not norm.startswith(workdir + "/")


def motivo_del_blocco(command: str, *, sandbox: str, workdir: str) -> tuple[str, str] | None:
    """(motivo, suggerimento) se il comando va rifiutato, altrimenti None.

    Il cambio di v2.27: **si guarda il bersaglio, non il verbo**. Prima
    qualunque riga contenente ``rm -r`` veniva rifiutata, anche quando l'utente
    aveva chiesto a parole di ripulire la cartella e il comando girava dentro un
    container che vede solo quella cartella. Un guard-rail che vieta il lavoro
    richiesto non protegge nessuno: insegna ad aggirarlo.
    """
    for rx in IRREPARABILI:
        if rx.search(command):
            return (
                "Comando bloccato: non tocca dei file, tocca la macchina "
                "(filesystem a blocchi, spegnimento o fork bomb).",
                "Non esiste una variante autorizzata: questa non e' un'operazione "
                "sul progetto. Se serve davvero, la fa l'utente a mano.",
            )

    if sandbox != "docker":
        # Senza recinto un percorso relativo puo' puntare ovunque -- ``cd ..``
        # e sei nel disco dell'utente. Li' il verbo torna a essere l'unico
        # segnale affidabile, e la severita' di prima resta giustificata.
        for rx in DANGEROUS_PATTERNS:
            if rx.search(command):
                return (
                    "Comando bloccato dal guard-rail di sicurezza (distruttivo): "
                    "i comandi girano **sulla macchina dell'utente**, senza sandbox.",
                    "Accendi la sandbox Docker nelle impostazioni, oppure chiedi "
                    "conferma all'utente a parole invece di eseguire.",
                )
        return None

    for segmento in _SEPARATORI.split(command):
        for bersaglio in _bersagli_di(segmento):
            if _fuori_dal_recinto(bersaglio, workdir):
                return (
                    f"Comando bloccato: '{bersaglio}' e' fuori dalla cartella di "
                    f"lavoro (o e' la cartella stessa). Dentro {workdir} puoi "
                    "cancellare quello che serve; sopra, no.",
                    "Punta il comando a un percorso dentro la cartella di lavoro. "
                    "Se serve davvero agire fuori, chiedilo all'utente con "
                    "ask_user_question: e' una cosa che deve decidere lui.",
                )
    return None
