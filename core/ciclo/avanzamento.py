"""L'arbitro del progresso: il turno misura se sta andando da qualche parte.

Perche' esiste
--------------
Fino al 07/12/2026 contro il giro a vuoto c'erano quattro reti, ognuna con il
suo contatore e la sua soglia: ``ripetizione`` (la stessa chiamata riuscita
tre volte), ``stallo`` (la stessa chiamata fallita tre volte), ``oscillazione``
(un file che torna a un contenuto gia' avuto) e questo monitor. Le prime tre
guardavano **la forma** delle chiamate e scattavano una volta per turno; il
monitor guardava **l'effetto**. Interagivano male:

* La ripetizione contava le chiamate identiche sull'intero turno, anche con
  del lavoro vero in mezzo. Nei log di Qwen4 del 07/12 e' scattata una volta
  sola, ed era un falso positivo: ``sculta`` rilanciato con gli stessi
  argomenti dopo un ``edit_file`` al file sorgente -- il gesto giusto -- si e'
  sentito dire "il risultato e' stato lo stesso", che era falso.
* Il piano azzerava ``senza_progresso``: ``add`` e ``skip`` contavano sempre,
  quindi un modello che "riorganizza" invece di lavorare non arrivava mai alle
  soglie (A7 della review del 07/12).
* Una rilettura dopo una scrittura non contava come progresso perche' la
  chiave della lettura intera (``a.py:-``) non veniva dimenticata (A6).

Adesso c'e' un arbitro solo. A ogni passo chiede: e' successa almeno una cosa
verificabile che prima non c'era? Se no, il passo e' "a vuoto". Le reti di
forma non contano piu' niente da sole: sono **diagnosi** che l'arbitro usa per
dire *perche'* i passi sono a vuoto, con i testi di sempre.

Le soglie, sui passi a vuoto di fila:

* Se il testo riletto e' gia' nel prompt si avvisa alla prima ripetizione.
  Se ne e' uscito, un solo recupero mirato per epoca non aumenta il
  contatore e non lo azzera. Le soglie successive restano invariate.
* ``AVVISA_DOPO`` (3): se la serie ha una forma riconoscibile -- un file
  tornato indietro, la stessa chiamata fallita, la stessa chiamata rifatta
  senza che niente cambiasse -- lo si dice con i fatti. E' la soglia che le
  tre reti di forma avevano gia' (terza ripetizione, terzo fallimento); se la
  serie non ha una forma riconoscibile si tace e si aspetta la soglia dopo.
* ``RIORIENTA_DOPO`` (6): i fatti e tre uscite, e da li' una chiusura onesta
  non viene piu' rimandata indietro (``uscita_concessa``).
* ``CHIUDI_DOPO`` (10): il turno si chiude con un riepilogo.

Le soglie sono costanti con il loro perche', non impostazioni: 6 e 10 stanno
sopra la mediana dei passi di un turno misurata sui log di agosto (3) e sotto
il p90 (29). Nei log di Qwen4 del 06-07/12 (22 turni, tetto a 12 passi) la
serie piu' lunga di passi a vuoto e' stata 3, e in quel punto il modello stava
davvero ripetendo un ``py_compile`` rosso identico.

Cosa e' progresso
-----------------
Un **effetto nuovo**, non una chiamata nuova:

* una scrittura che porta un file a un contenuto mai visto nel turno;
* una lettura che restituisce un contenuto mai visto per quel file e quella
  porzione (quindi rileggere dopo una modifica conta, rileggere uguale no);
* una stampa di file (``sed -n``, ``cat``) fatta soprattutto di righe mai
  viste nel turno, con qualunque strumento;
* una ricerca o un elenco con un risultato mai visto e non vuoto;
* un ``run_command`` riuscito, che non sia solo un elenco o una stampa, con
  un'identita' mai riuscita prima (``pytest -q`` e ``pytest -v -x`` sono la
  stessa, come in ``core/verifiche.py``);
* un tool esterno (``esplora``, ``web_search``, ``wiki_search``, ``preview``)
  con argomenti nuovi;
* un tool che l'arbitro non conosce per nome (per esempio ``sculta``) che
  riesce con argomenti nuovi **da quando il disco e' cambiato l'ultima
  volta**: rilanciarlo dopo aver modificato il suo input e' progresso,
  rilanciarlo e basta no;
* la contabilita' -- piano, note, memoria -- solo se dall'ultima volta che ha
  contato c'e' stato almeno un effetto vero. Il primo ``set`` del turno
  conta; un ciclo ``add``/``skip`` senza lavoro in mezzo no.

Riferimenti: lo StuckDetector di OpenHands (forme ripetute) e la regola di
Anthropic sui compiti lunghi ("progresso incrementale verificabile"). La
scelta di misurare l'effetto e non la forma e' di questo progetto.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from ..verifiche import identita_e_ambito
from .visibilita import Riletture, VistaLetture, impronte, percorso as chiave_percorso, stampa_semplice

# Passi a vuoto di fila dopo i quali, se la serie ha una forma riconoscibile,
# l'arbitro dice quale.
AVVISA_DOPO = 3
# ...dopo i quali lo dice con i fatti e offre le uscite.
RIORIENTA_DOPO = 6
# ...e dopo i quali chiude il turno con un riepilogo.
CHIUDI_DOPO = 10
# Sotto queste righe mai viste una stampa di file non e' una lettura nuova.
MIN_RIGHE_NUOVE = 10

# Comandi che non dicono niente di nuovo quando riescono: elencare, stampare un
# file, cercare con grep. Un loro successo non e' progresso. Vale per **ogni**
# pezzo di una riga composta: ``cd src && ls`` e' muto, ``cd src && pytest`` no.
_COMANDI_MUTI = frozenset({
    "ls", "dir", "cat", "head", "tail", "echo", "pwd", "which", "where", "type",
    "find", "grep", "rg", "wc", "tree", "stat", "file", "less", "more", "cd",
    "true", "printf", "get-childitem", "gci", "get-content", "gc", "select-string",
})
# ``sed`` guarda soltanto, a meno che non scriva sul posto o in un file.
_SED_SCRIVE = re.compile(r"(?:^|\s)(?:-[a-zA-Z]*i|--in-place)|>|\bw\s", re.IGNORECASE)
# Involucri che lanciano un altro comando: si guarda dentro.
_INVOLUCRI = re.compile(
    r"^\s*(?:cmd(?:\.exe)?\s+/[ck]|powershell(?:\.exe)?\s+(?:-\w+\s+)*-c(?:ommand)?|"
    r"pwsh(?:\.exe)?\s+(?:-\w+\s+)*-c(?:ommand)?|bash\s+-c|sh\s+-c)\s+",
    re.IGNORECASE,
)


def parti_comando(comando: str) -> Iterable[str]:
    """Ai fini del progresso, una pipe nel pattern di grep non lancia un comando."""
    apice = ""
    escape = False
    inizio = 0
    for i, c in enumerate(comando):
        if escape:
            escape = False
        elif c == "\\" and apice != "'":
            escape = True
        elif apice:
            if c == apice:
                apice = ""
        elif c in ("'", '"'):
            apice = c
        elif c in ";|\n" or (c == "&" and i >= inizio and comando[i-1:i] != ">"):
            yield comando[inizio:i].strip()
            inizio = i + (2 if comando.startswith("&&", i) else 1)
    yield comando[inizio:].strip()


# Opzioni che non cambiano *cosa* un comando fa, solo quando si ferma o quanto
# parla. Si aggiungono a quelle cosmetiche di ``core/verifiche.py``.
_OPZIONI_DI_FERMATA = frozenset({"-x", "--exitfirst"})

# Tool di contabilita': registrano lo stato del lavoro, non lo fanno avanzare.
CONTABILITA = frozenset({"manage_plan", "manage_notes", "manage_memory"})
_ESTERNI = frozenset({"esplora", "web_search", "web_fetch", "wiki_search", "preview", "processo"})
_CONOSCIUTI = frozenset({
    "write_file", "edit_file", "edit_files", "read_file", "read_files", "search_files",
    "list_files", "run_command", "script", "simboli", "lavoratore",
    "ask_user_question",
}) | CONTABILITA | _ESTERNI


@dataclass(frozen=True, slots=True)
class Chiamata:
    """Una chiamata eseguita nel passo, con il suo esito gia' letto."""

    nome: str
    args: dict[str, Any]
    ok: bool
    esito: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Diagnosi:
    """Perche' gli ultimi passi sono a vuoto, quando ha una forma riconoscibile.

    ``forma`` e' il nome storico della rete (``oscillazione``, ``stallo``,
    ``ripetizione``): resta quello perche' lo leggono la telemetria e gli
    script di analisi. ``oggetto`` e' il file o il tool, ``quante`` il conteggio
    da dire al modello.
    """

    forma: str
    oggetto: str
    quante: int


def leggi_esito(risultato: str) -> dict[str, Any]:
    try:
        dati = json.loads(risultato)
    except (TypeError, ValueError):
        return {}
    return dati if isinstance(dati, dict) else {}


def _prima_riga(esito: dict[str, Any], args: dict[str, Any]) -> int:
    """Il numero della prima riga mostrata da read_file ("143-245", "intero file")."""
    intervallo = str(esito.get("range") or "")
    testa = intervallo.split("-", 1)[0].strip()
    try:
        if testa.isdigit():
            return int(testa)
        return max(1, int(args.get("start_line") or 1))
    except (TypeError, ValueError):
        return 1


def _firma(nome: str, args: dict[str, Any] | None) -> str:
    """Identita' di una chiamata: gli argomenti ordinati, cosi' l'ordine delle
    chiavi che il modello rigenera non fa due chiamate diverse."""
    try:
        return nome + json.dumps(args or {}, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return nome + repr(args)


def _impronta(valore: Any) -> str:
    try:
        testo = json.dumps(valore, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        testo = repr(valore)
    return hashlib.sha256(testo.encode("utf-8", "replace")).hexdigest()[:16]


def comando_muto(comando: str) -> bool:
    """Il comando si limita a guardare? Ogni pezzo di una riga composta deve esserlo."""
    comando = (comando or "").strip()
    if not comando:
        return True
    while True:
        dentro = _INVOLUCRI.sub("", comando, count=1)
        if dentro == comando:
            break
        comando = dentro.strip().strip("\"'")
    for grezzo in parti_comando(comando):
        pezzo = grezzo.strip("\"'()").strip()
        if not pezzo:
            continue
        primo = pezzo.split(maxsplit=1)[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        if primo.endswith(".exe"):
            primo = primo[:-4]
        if primo == "sed" and not _SED_SCRIVE.search(pezzo):
            # ``sed -n '128,260p' file`` stampa un file: e' un read_file.
            continue
        if primo not in _COMANDI_MUTI:
            return False
    return True


def identita_comando(comando: str) -> str:
    """L'identita' di ``core/verifiche.py``, senza le opzioni di fermata."""
    identita = identita_e_ambito(comando)[0]
    pezzi = identita.split(" ")
    return " ".join(p for p in pezzi
                    if p not in _OPZIONI_DI_FERMATA and not p.startswith("--maxfail"))


@dataclass
class Avanzamento:
    """Passi a vuoto, e memoria di cio' che e' gia' successo nel turno."""

    senza_progresso: int = 0
    passi: int = 0
    ultimo_progresso: int = 0
    riorientato: bool = False
    avvisato: bool = False
    # Effetti gia' visti.
    # Righe gia' viste per file: (numero, hash del testo).
    righe_lette: dict[str, set[tuple[int, int]]] = field(default_factory=dict)
    riletture: dict[str, int] = field(default_factory=dict)
    impronte: dict[str, set[str]] = field(default_factory=dict)
    ultima_impronta: dict[str, str] = field(default_factory=dict)
    ritorni: dict[str, int] = field(default_factory=dict)
    ricerche: set[str] = field(default_factory=set)
    comandi_riusciti: set[str] = field(default_factory=set)
    stampe_shell: set[str] = field(default_factory=set)
    # Righe di file gia' mostrate da una lettura o da una stampa, per testo.
    righe_viste: set[int] = field(default_factory=set)
    esterni: set[str] = field(default_factory=set)
    piani: set[str] = field(default_factory=set)
    # Il disco e' cambiato quante volte? Le firme si contano per epoca: rifare
    # una chiamata dopo una modifica non e' ripeterla.
    epoca: int = 0
    firme: dict[str, int] = field(default_factory=dict)
    fallite: dict[str, int] = field(default_factory=dict)
    # Tutti i fallimenti del turno, anche di epoche passate: servono al
    # passaggio di consegne (quali strade sono gia' state provate senza esito).
    storico_fallite: dict[str, tuple[str, dict[str, Any], int]] = field(default_factory=dict)
    # La contabilita' ha gia' contato dall'ultimo effetto vero?
    contabilita_spesa: bool = False
    # Le forme viste nella serie di passi a vuoto in corso.
    forme: list[Diagnosi] = field(default_factory=list)
    # Le ultime chiamate, per il testo del sollecito: dire *cosa* non ha
    # prodotto niente vale piu' di dire che non ha prodotto niente.
    ultime: list[str] = field(default_factory=list)
    sole_letture: int = 0
    recupero_speso: bool = False
    recupero_in_corso: bool = False
    riletture_passo: Riletture = field(default_factory=Riletture)
    recuperi: int = 0
    # File gia' recuperati una volta da quando sono usciti dal prompt: un
    # secondo recupero dello stesso file, senza che il disco o la cronologia
    # siano cambiati, e' di nuovo un passo a vuoto.
    recuperati: set[str] = field(default_factory=set)
    passi_visibili: int = 0
    passi_fuori_vista: int = 0

    def _valuta_riletture(self, chiamate: list[Chiamata], vista: VistaLetture) -> None:
        """Un solo recupero piccolo fra effetti sul disco, mai un reset dello stallo."""
        r = self.riletture_passo
        for c in chiamate:
            if c.ok and c.nome == "run_command":
                stampa = stampa_semplice(c.esito)
                if stampa:
                    prima = _prima_riga(stampa, {})
                    nome = chiave_percorso(stampa["filepath"])
                    viste = self.righe_lette.setdefault(nome, set())
                    righe = impronte(stampa["content"], prima)
                    if righe <= viste:
                        r.osserva(vista, stampa, prima)
                        continue
                    viste.update(righe)
            if not c.ok or c.nome not in ("read_file", "read_files"):
                r.incompleto = True
                continue
            coppie = [(c.args, c.esito)]
            if c.nome == "read_files":
                richieste, esiti = c.args.get("files"), c.esito.get("files")
                if (not isinstance(richieste, list) or not isinstance(esiti, list)
                        or len(richieste) != len(esiti)):
                    r.incompleto = True
                    continue
                coppie = zip(richieste, esiti, strict=True)
            for args, esito in coppie:
                if (not isinstance(args, dict) or not isinstance(esito, dict)
                        or not esito.get("filepath") or esito.get("error")):
                    r.incompleto = True
                    continue
                r.osserva(vista, esito, _prima_riga(esito, args))
        if r.presenti:
            self.passi_visibili += 1
        if r.assenti:
            self.passi_fuori_vista += 1
        if r.mirata and not self.recupero_speso:
            self.recupero_speso = self.recupero_in_corso = True
            self.recuperi += 1
            self.recuperati |= r.file_assenti
        elif (r.assenti and not r.presenti and not r.incompleto
              and r.file_assenti and not (r.file_assenti & self.recuperati)):
            # Rileggere per intero un file uscito dal prompt (riassunto della
            # cronologia, zona integrale scorsa) non e' girare a vuoto: e'
            # l'unico modo di riaverlo davanti. Nella sessione glimmer del
            # 19/12/2026 il 91% delle righe rilette non era piu' visibile e
            # il tetto di 80 righe del recupero mirato chiudeva il turno.
            self.recuperati |= r.file_assenti
            self.recupero_in_corso = True
            self.recuperi += 1

    # --- registrazione ------------------------------------------------------
    def registra_passo(self, passo: int, chiamate: Iterable[Chiamata], *,
                       vista: VistaLetture | None = None) -> bool:
        """Registra il passo e dice se ha fatto progredire il lavoro."""
        self.passi += 1
        gruppo = list(chiamate)
        if vista is not None:
            for nome, righe in vista.righe.items():
                self.righe_lette.setdefault(nome, set()).update(righe)
        self.riletture_passo = Riletture()
        self.recupero_in_corso = False
        reale = contabile = False
        letture = True
        forme: list[Diagnosi] = []
        for c in gruppo:
            if self._e_progresso(c, forme):
                if c.nome in CONTABILITA:
                    contabile = True
                else:
                    reale = True
            letture = letture and c.ok and (
                c.nome in ("read_file", "read_files") or
                (c.nome == "run_command" and comando_muto(str(
                    (c.esito or {}).get("command") or (c.args or {}).get("command") or ""
                )))
            )
            self.ultime.append(_descrivi(c))
        self.ultime = self.ultime[-5:]
        progresso = reale or (contabile and not self.contabilita_spesa)
        if reale:
            self.contabilita_spesa = False
        elif contabile:
            self.contabilita_spesa = True
        if progresso:
            self.sole_letture = 0
            self.senza_progresso = 0
            self.ultimo_progresso = passo
            self.riorientato = False
            self.avvisato = False
            self.forme = []
        else:
            if vista is not None:
                self._valuta_riletture(gruppo, vista)
            if self.recupero_in_corso:
                # Non attribuire progresso fittizio né cancellare le diagnosi.
                return False
            if self.riletture_passo.presenti and not forme:
                # Ad esempio, cat dopo read_files o un «invariato» con firma diversa.
                forme.append(Diagnosi("rilettura", self.riletture_passo.file_presente, 1))
            self.sole_letture = self.sole_letture + 1 if gruppo and letture else 0
            self.senza_progresso += 1
            self.forme.extend(forme)
        return progresso

    def passo_a_vuoto(self, descrizione: str = "") -> None:
        """Un passo senza chiamate eseguite (sollecitato, interrotto, troncato)."""
        self.passi += 1
        self.riletture_passo = Riletture()
        self.recupero_in_corso = False
        self.senza_progresso += 1
        self.sole_letture = 0
        if descrizione:
            self.ultime = [*self.ultime, descrizione][-5:]

    def cronologia_compattata(self) -> None:
        """Dopo un riassunto ogni file letto prima e' di nuovo fuori vista."""
        self.recuperati.clear()

    def _cambia_disco(self) -> None:
        self.recuperati.clear()
        self.recupero_speso = False
        self.epoca += 1
        self.firme.clear()
        self.fallite.clear()
        self.stampe_shell.clear()

    def _e_progresso(self, c: Chiamata, forme: list[Diagnosi]) -> bool:
        nome, args, esito = c.nome, c.args or {}, c.esito or {}
        firma = _firma(nome, args)
        # ``sculta`` riporta un eval rosso con ``ok: false`` e senza ``error``:
        # per la busta e' riuscito, per il lavoro no. Si conta come fallita
        # (la correzione e' un edit_file, e quella si' e' progresso); uno
        # verde passa dalla regola dei tool sconosciuti, che lo riconta dopo
        # che il file e' cambiato -- il falso positivo dei log di Qwen4 del 07/12.
        eval_rosso = nome == "sculta" and (esito.get("ok") is False or bool(esito.get("error")))
        if not c.ok or eval_rosso:
            volte = self.fallite.get(firma, 0) + 1
            self.fallite[firma] = volte
            precedente = self.storico_fallite.get(firma)
            self.storico_fallite[firma] = (nome, dict(args), (precedente[2] if precedente else 0) + 1)
            if volte >= 2:
                forme.append(Diagnosi("stallo", nome, volte))
            return False
        vista = self.firme.get(firma, 0) + 1
        self.firme[firma] = vista

        if nome in ("write_file", "edit_file"):
            percorso = str(esito.get("filepath") or args.get("filepath") or "")
            return self._scrittura(percorso, str(esito.get("sha256") or ""), forme)
        if nome == "edit_files":
            # Una scrittura per file: basta un file portato a un contenuto nuovo.
            nuovi = [self._scrittura(str(f.get("filepath") or ""), str(f.get("sha256") or ""), forme)
                     for f in esito.get("files") or [] if isinstance(f, dict)]
            return any(nuovi)

        progresso = self._effetto_nuovo(nome, args, esito, forme)
        if not progresso and vista >= 2 and nome not in CONTABILITA:
            forme.append(Diagnosi("ripetizione", nome, vista))
        return progresso

    def _scrittura(self, percorso: str, impronta: str, forme: list[Diagnosi]) -> bool:
        """Un file scritto: progresso se il contenuto e' nuovo nel turno."""
        if not percorso or not impronta:
            return False
        visti = self.impronte.setdefault(percorso, set())
        nuovo = impronta not in visti
        if not nuovo and impronta != self.ultima_impronta.get(percorso):
            self.ritorni[percorso] = self.ritorni.get(percorso, 0) + 1
            forme.append(Diagnosi("oscillazione", percorso, self.ritorni[percorso]))
        visti.add(impronta)
        if impronta != self.ultima_impronta.get(percorso):
            self.ultima_impronta[percorso] = impronta
            self._cambia_disco()
        return nuovo

    def _righe_nuove(self, testo: str) -> bool:
        """La stampa di un file mostra soprattutto righe mai viste nel turno?

        Leggere con ``sed`` un sorgente fuori dalla cartella di lavoro, dove
        ``read_file`` non arriva, e' studio come con ``read_file``: il
        29/12/2026 un turno di E1 (``reti``) e' stato chiuso al decimo passo
        mentre leggeva parti sempre nuove di ``ipaddress.py``. Il numero di riga
        qui non si conosce, quindi conta il testo: le stesse righe a fette
        diverse restano viste, anche se le aveva mostrate ``read_file``.
        """
        righe = {hash(r) for r in testo.splitlines() if len(r.strip()) > 3}
        nuove = righe - self.righe_viste
        self.righe_viste |= righe
        return len(nuove) >= MIN_RIGHE_NUOVE and 2 * len(nuove) >= len(righe)

    def _effetto_nuovo(self, nome: str, args: dict[str, Any], esito: dict[str, Any],
                       forme: list[Diagnosi]) -> bool:
        if nome == "read_files":
            richieste = args.get("files") if isinstance(args.get("files"), list) else []
            letti = [
                self._effetto_nuovo("read_file", r if isinstance(r, dict) else {}, e, forme)
                for r, e in zip(richieste, esito.get("files") or [], strict=False)
                if isinstance(e, dict) and "error" not in e
            ]
            return any(letti)
        if nome == "read_file":
            percorso = str(esito.get("filepath") or args.get("filepath") or "")
            # "invariato" e' la cache delle riletture: lo stesso contenuto di
            # prima, cioe' niente di nuovo per definizione.
            if not percorso or esito.get("status") == "invariato":
                return False
            # Conta cio' che la lettura *mostra*, riga per riga: rileggere le
            # stesse righe con un intervallo diverso (1-130, poi 100-387, poi
            # 150-387) non e' leggere niente di nuovo. Nel benchmark del
            # 16/12/2026 Qwen4, dopo ogni compattazione, rileggeva a fette
            # diverse gli stessi moduli per 300 passi senza scrivere: per la
            # chiave "intervallo + contenuto" ogni fetta era nuova. Un file
            # cambiato ha righe diverse, quindi rileggerlo resta progresso.
            viste = self.righe_lette.setdefault(chiave_percorso(percorso), set())
            chiavi = impronte(str(esito.get("content") or ""), _prima_riga(esito, args))
            nuove = not chiavi.issubset(viste)
            viste.update(chiavi)
            self._righe_nuove(str(esito.get("content") or ""))
            if not nuove:
                self.riletture[percorso] = self.riletture.get(percorso, 0) + 1
                forme.append(Diagnosi("rilettura", percorso, self.riletture[percorso]))
            return nuove
        if nome == "search_files":
            trovati = esito.get("match_count")
            elenco = esito.get("files") or esito.get("matches") or []
            if isinstance(trovati, int):
                pieno = trovati > 0
            else:
                pieno = any(str(voce) != "(nessuna corrispondenza)" for voce in elenco)
            chiave = _firma(nome, args) + _impronta(elenco)
            nuovo = chiave not in self.ricerche
            self.ricerche.add(chiave)
            return nuovo and pieno
        if nome in ("list_files", "simboli"):
            chiave = _firma(nome, args) + _impronta(
                esito.get("tree") or esito.get("entries") or esito.get("definizioni")
                or esito.get("usi") or esito.get("simboli"))
            nuovo = chiave not in self.ricerche
            self.ricerche.add(chiave)
            return nuovo
        if nome == "run_command":
            if esito.get("esito") not in (None, "ok"):
                return False
            comando = str(esito.get("command") or args.get("command") or "")
            if comando_muto(comando):
                # La stessa stampa in due sequenze diverse sfugge alla firma
                # dell'intero comando. Segnala solo sottocomandi gia' osservati.
                legge = False
                for parte in parti_comando(comando):
                    match = re.fullmatch(r"(?:cat|sed -n ['\"]?\d+(?:,\d+)?p['\"]?)\s+([\w./-]+)", parte)
                    if not match:
                        continue
                    legge = True
                    if parte in self.stampe_shell:
                        file = match[1]
                        self.riletture[file] = self.riletture.get(file, 0) + 1
                        forme.append(Diagnosi("rilettura", file, self.riletture[file]))
                    self.stampe_shell.add(parte)
                return legge and self._righe_nuove(str(esito.get("stdout") or ""))
            identita = identita_comando(comando)
            if identita in self.comandi_riusciti:
                return False
            self.comandi_riusciti.add(identita)
            # Un comando che fa qualcosa puo' aver cambiato il disco (un
            # formatter, un generatore): da qui rifare una chiamata non e'
            # piu' ripeterla.
            self._cambia_disco()
            return True
        if nome == "script":
            # Un programma che ha scritto file ha cambiato il disco: progresso,
            # e da qui rifare una chiamata non e' ripeterla. Uno che ha solo
            # letto e stampato conta come un tool esterno: se gli argomenti
            # sono nuovi.
            if esito.get("esito") not in (None, "ok"):
                return False
            if esito.get("file_scritti"):
                self._cambia_disco()
                return True
            chiave = _firma(nome, args)
            nuovo = chiave not in self.esterni
            self.esterni.add(chiave)
            return nuovo
        if nome == "lavoratore":
            if esito.get("file_cambiati"):
                self._cambia_disco()
                return True
            return False
        if nome == "manage_plan":
            azione = str(args.get("action") or "").strip().lower()
            if azione in ("complete", "skip"):
                return True
            if azione in ("set", "add"):
                chiave = _impronta(args.get("steps") or args)
                nuovo = chiave not in self.piani
                self.piani.add(chiave)
                return nuovo
            return False
        if nome in CONTABILITA:
            chiave = _firma(nome, args)
            nuovo = chiave not in self.piani
            self.piani.add(chiave)
            return nuovo
        if nome in _ESTERNI:
            chiave = _firma(nome, args)
            nuovo = chiave not in self.esterni
            self.esterni.add(chiave)
            return nuovo
        if nome not in _CONOSCIUTI:
            # Un tool che l'arbitro non conosce: conta se con questi argomenti
            # non e' gia' riuscito da quando il disco e' cambiato.
            return self.firme.get(_firma(nome, args), 0) <= 1
        return False

    # --- lettura ------------------------------------------------------------
    @property
    def diagnosi(self) -> Diagnosi | None:
        """La forma della serie a vuoto in corso, la piu' specifica e piu' recente.

        L'ordine e' quello in cui un modello si riconosce piu' facilmente:
        un file che torna indietro, poi un errore che si ripete, poi una
        chiamata rifatta. Una serie senza forma riconoscibile non ha diagnosi.
        """
        for forma in ("oscillazione", "stallo", "ripetizione", "rilettura"):
            candidati = [d for d in self.forme if d.forma == forma]
            if candidati:
                return max(candidati, key=lambda d: d.quante)
        return None

    @property
    def da_avvisare(self) -> bool:
        return (
            self.senza_progresso >= (1 if self.riletture_passo.presenti else AVVISA_DOPO)
            and not self.recupero_in_corso
            and self.senza_progresso < RIORIENTA_DOPO
            and not self.avvisato
            and self.diagnosi is not None
        )

    @property
    def da_riorientare(self) -> bool:
        return self.senza_progresso >= RIORIENTA_DOPO and not self.riorientato

    @property
    def da_chiudere(self) -> bool:
        return self.senza_progresso >= CHIUDI_DOPO

    def falliti_ripetuti(self, minimo: int = 2) -> list[tuple[str, dict[str, Any], int]]:
        """Le chiamate fallite almeno ``minimo`` volte nel turno, le piu' insistenti prima."""
        return sorted(
            (voce for voce in self.storico_fallite.values() if voce[2] >= minimo),
            key=lambda voce: -voce[2],
        )

    def file_scritti(self) -> list[str]:
        """I file che il turno ha scritto con successo."""
        return list(self.impronte)


def _descrivi(c: Chiamata) -> str:
    args = c.args or {}
    dettaglio = (
        args.get("filepath") or args.get("command") or args.get("pattern")
        or args.get("action") or args.get("query") or ""
    )
    dettaglio = " ".join(str(dettaglio).split())
    if len(dettaglio) > 60:
        dettaglio = dettaglio[:57] + "..."
    esito = "ok" if c.ok else "fallita"
    return f"{c.nome}({dettaglio}) {esito}" if dettaglio else f"{c.nome} {esito}"
