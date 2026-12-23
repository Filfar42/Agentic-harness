import heapq
import threading
import time

FINALI = {"riuscito", "fallito", "annullato", "saltato"}


class LavoroNonEseguito(Exception):
    pass


class _Lavoro:
    def __init__(self, nome, funzione, dopo, priorita, tentativi, ordine):
        self.nome, self.funzione, self.dopo = nome, funzione, dopo
        self.chiave, self.tentativi = (-priorita, ordine), tentativi
        self.stato, self.valore, self.errore = "in attesa", None, None
        self.mancano, self.poi, self.da_dentro = 0, [], 0


class Esecutore:
    def __init__(self, operai):
        if isinstance(operai, bool) or not isinstance(operai, int) or operai < 1:
            raise ValueError("operai")
        self._c = threading.Condition()
        self._liberi, self._riprendono = operai, 0
        self._lavori, self._pronti, self._thread = {}, [], set()
        self._chiuso, self._ordine = False, 0
        self._io = threading.local()

    def _avvia(self):
        """Un thread per ogni lavoro che puo' partire (chi riprende viene prima)."""
        while self._liberi > self._riprendono and self._pronti:
            lav = heapq.heappop(self._pronti)[1]
            if lav.stato != "in attesa":
                continue
            lav.stato = "in corso"
            self._liberi -= 1
            t = threading.Thread(target=self._esegui, args=(lav,), daemon=True)
            self._thread.add(t)
            t.start()

    def _esegui(self, lav):
        self._io.dentro = True
        try:
            with self._c:
                dati = {n: self._lavori[n].valore for n in lav.dopo}
            errore = valore = None
            try:
                valore = lav.funzione(dati)
            except BaseException as exc:
                errore = exc
            with self._c:
                self._liberi += 1
                if errore is None:
                    lav.valore = valore
                    self._finisci(lav, "riuscito")
                else:
                    lav.tentativi -= 1
                    if lav.tentativi and isinstance(errore, Exception):
                        lav.stato = "in attesa"
                        if self._chiuso == "subito":
                            self._finisci(lav, "annullato")
                        else:
                            heapq.heappush(self._pronti, (lav.chiave, lav))
                    else:
                        lav.errore = errore
                        self._finisci(lav, "fallito")
                self._avvia()
        finally:
            with self._c:
                self._thread.discard(threading.current_thread())
                self._c.notify_all()

    def _finisci(self, lav, stato):
        lav.stato = stato
        self._sveglia(lav)
        coda = list(lav.poi)
        if stato == "riuscito":
            for x in coda:
                x.mancano -= 1
                if not x.mancano and x.stato == "in attesa":
                    heapq.heappush(self._pronti, (x.chiave, x))
        else:
            while coda:
                x = coda.pop()
                if x.stato == "in attesa":
                    x.stato = "saltato"
                    self._sveglia(x)
                    coda += x.poi
        self._c.notify_all()

    def _sveglia(self, lav):
        """Chi aspettava da dentro un lavoro prenota subito il primo posto libero."""
        self._riprendono += lav.da_dentro
        lav.da_dentro = 0

    def aggiungi(self, nome, funzione, dopo=(), priorita=0, tentativi=1):
        dopo = list(dict.fromkeys(dopo))
        with self._c:
            if self._chiuso:
                raise RuntimeError("chiuso")
            if nome in self._lavori or any(d not in self._lavori for d in dopo) or tentativi < 1:
                raise ValueError(nome)
            self._ordine += 1
            lav = self._lavori[nome] = _Lavoro(nome, funzione, dopo, priorita, tentativi, self._ordine)
            prima = [self._lavori[d] for d in dopo]
            if any(p.stato in FINALI - {"riuscito"} for p in prima):
                lav.stato = "saltato"
                return
            for p in prima:
                if p.stato != "riuscito":
                    lav.mancano += 1
                    p.poi.append(lav)
            if not lav.mancano:
                heapq.heappush(self._pronti, (lav.chiave, lav))
                self._avvia()

    def stato(self, nome):
        with self._c:
            return self._lavori[nome].stato

    def risultato(self, nome, attesa=None):
        fine = None if attesa is None else time.monotonic() + attesa
        with self._c:
            lav = self._lavori[nome]
            if lav.stato not in FINALI:
                dentro = getattr(self._io, "dentro", False)
                if dentro:
                    lav.da_dentro += 1
                    self._liberi += 1
                    self._avvia()
                try:
                    self._c.wait_for(lambda: lav.stato in FINALI, None if fine is None else max(0, fine - time.monotonic()))
                finally:
                    if dentro:
                        if lav.stato not in FINALI:
                            lav.da_dentro -= 1
                            self._riprendono += 1
                        self._c.wait_for(lambda: self._liberi > 0)
                        self._riprendono -= 1
                        self._liberi -= 1
                        self._avvia()
                if lav.stato not in FINALI:
                    raise TimeoutError(nome)
            if lav.stato == "riuscito":
                return lav.valore
            if lav.stato == "fallito":
                raise lav.errore
            raise LavoroNonEseguito(nome)

    def annulla(self, nome):
        with self._c:
            lav = self._lavori[nome]
            if lav.stato != "in attesa":
                return False
            self._finisci(lav, "annullato")
            return True

    def chiudi(self, attendi=True):
        if getattr(self._io, "dentro", False):
            raise RuntimeError("chiudi da dentro un lavoro")
        with self._c:
            self._chiuso = "subito" if not attendi or self._chiuso == "subito" else "dopo"
            if not attendi:
                for lav in list(self._lavori.values()):
                    if lav.stato == "in attesa":
                        self._finisci(lav, "annullato")
            self._c.wait_for(lambda: all(x.stato in FINALI for x in self._lavori.values()))
            vivi = list(self._thread)
        for t in vivi:
            t.join()

    def __enter__(self):
        return self

    def __exit__(self, tipo, *_):
        self.chiudi(attendi=tipo is None)
