"""Le descrizioni corte degli strumenti (docs/esperimenti/PROMPT_E_PIANO.md).

Come ``testi_corti``, vale solo negli script di prova. Cambia quello che il modello
**legge**: nomi, parametri, tipi, valori ammessi e obbligatori restano tutti. I
limiti numerici e di lunghezza spariscono dal testo ma non dal controllo, perche'
``core.tools.dispatch`` valida contro gli schemi interi e l'errore dice che cosa
correggere.
"""

from __future__ import annotations

import copy
from typing import Any

# Che cosa si toglie dalla struttura: lo controlla comunque l'harness.
LIMITI = {"maxLength", "minLength", "minimum", "maximum", "maxItems", "minItems", "additionalProperties"}

_SOSTITUZIONE = "old_string e' esatto e compare una volta sola nel file, salvo replace_all."
# nome -> (descrizione, {parametro: descrizione}). Un parametro senza voce si spiega da solo.
TESTI: dict[str, tuple[str, dict[str, str]]] = {
    "list_files": ("Elenca file e cartelle.", {
        "depth": "1-4", "pattern": "es. 'test_*.py': solo i percorsi trovati, a ogni profondita'"}),
    "read_files": ("Legge fino a 8 file, interi o da start_line a end_line. I numeri di riga non fanno parte del file.", {}),
    "read_file": ("Legge un file, intero o da start_line a end_line.", {}),
    "write_file": ("Crea un file o lo riscrive: contenuto completo. Se esiste, prima leggilo.", {}),
    "edit_files": (f"Sostituzioni anche su piu' file, tutte o nessuna. {_SOSTITUZIONE} Prima leggi il file.", {}),
    "edit_file": (f"Una sostituzione. {_SOSTITUZIONE} Prima leggi il file.", {}),
    "search_files": ("Cerca una regex nei file.", {
        "glob": "es. '*.py' o 'pkg/*.py'", "output_mode": "'files' se basta sapere dove", "context_lines": "0-4"}),
    "run_command": ("Esegue un comando di shell nel workspace (/work). Per i server usa preview o processo.", {}),
    "preview": (
        "Mostra all'utente: file (path; una pagina HTML si apre col suo backend), serve (command e port: server legato "
        "a 0.0.0.0, porta fra quelle in <environment>), gui (command con una finestra), terminal (shell per l'utente), "
        "logs, stop.", {"wait_s": "1-60"}),
    "manage_plan": (
        "Piano visibile all'utente, per richieste con piu' obiettivi. set: 3-8 punti verificabili, con obiettivo e "
        "fatto_quando. Ogni punto comincia con 'esegui: ', 'indaga: ', 'diagnosi: ' o 'progetta: '. Il primo si apre da "
        "solo; complete e skip aprono il successivo. Chiudi un punto quando e' finito e verificato.", {
            "steps": "solo quelli da fare", "step_id": "vuoto: quello in corso",
            "note": "che cosa ricordare; per ipotesi: 'ipotesi -> prova -> esito'",
            "ignore_red": "il rosso non riguarda il codice: spiega in note"}),
    "manage_notes": (
        "Appunti che restano quando la conversazione si riassume: cause trovate, strade scartate, vincoli.", {
            "text": "per remove, il numero", "ambito": "'progetto': vale in tutte le sue chat"}),
    "ask_user_question": (
        "Ferma il turno e chiede all'utente una scelta che richiesta e workspace non danno, o prima di cancellare. "
        "2-4 opzioni, per prima la consigliata.", {}),
    "script": (
        "Programma Python nella sandbox, per lavorare su molti file. Funzioni pronte: read(path, start, end); "
        "write(path, content); edit(path, old, new, count=1); search(regex, glob, path) -> [(file, riga, testo)]; "
        "ls(path, pattern); run(cmd, timeout) -> Esito(rc, out, err). Torna solo cio' che stampi.", {}),
    "processo": ("Processi in background con un nome, al massimo 4. Per server e worker.", {"command": "solo per start"}),
    "manage_memory": ("Fatti stabili sul progetto, che restano fra le sessioni.", {"content": "una frase; per remove, testo o id"}),
    "web_search": ("Cerca sul web: titolo, URL e frammento.", {"max_results": "1-10"}),
    "web_fetch": ("Legge il testo di una pagina web pubblica.", {}),
    "esplora": ("Un aiutante che risponde a una domanda sul workspace. Non vede la conversazione.", {}),
    "lavoratore": ("Un aiutante che scrive codice nei soli file indicati. Non vede la conversazione.", {
        "file": "percorsi o glob che puo' scrivere"}),
    "simboli": ("Dove un simbolo e' definito, chi lo usa, che cosa definisce un file. Python, JS, TS.", {}),
    "sculta": (
        "Modellazione 3D: valuta uno script Sculta-Pipe ed esporta. Prima di scriverne uno, action='spec'.", {
            "file": "script .sculta", "script": "codice, al posto di file",
            "out": "una mesh (.glb .stl .step .3mf .obj), un .png, un .svg",
            "scene": "false: solo l'ultima parte", "unit": "di serie m", "topic": "per spec"}),
}

# La prova sulle scelte del 31/12/2026 li ha visti sbagliare con i testi corti e non con quelli di
# oggi: come dice il protocollo riprendono lo schema intero.
LUNGHI = {"read_files", "run_command"}


def _alleggerisci(spec: dict[str, Any]) -> None:
    for chiave in LIMITI | {"description"}:
        spec.pop(chiave, None)
    if not spec.get("required", True):
        del spec["required"]
    for figlio in (spec.get("properties") or {}).values():
        _alleggerisci(figlio)
    if isinstance(spec.get("items"), dict):
        _alleggerisci(spec["items"])


def corti(tool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gli stessi strumenti con i testi corti. Uno che qui non c'e' passa com'e'."""
    nomi = {t["function"]["name"] for t in tool}
    fatti = []
    for t in copy.deepcopy(tool):
        f = t["function"]
        if f["name"] in TESTI and f["name"] not in LUNGHI:
            f["description"], spiegati = TESTI[f["name"]]
            if f["name"] == "read_files" and "read_file" in nomi:  # la versione senza numeri di riga
                f["description"] = f["description"].split(" I numeri")[0]
            _alleggerisci(f["parameters"])
            for nome, testo in spiegati.items():
                if nome not in f["parameters"]["properties"]:
                    raise SystemExit(f"{f['name']} non ha piu' il parametro {nome}: il testo corto va riscritto.")
                f["parameters"]["properties"][nome]["description"] = testo
        fatti.append(t)
    return fatti
