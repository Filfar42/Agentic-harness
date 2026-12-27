import inspect
import sys
import threading
import time

sys.path.insert(0, "/giudice")
from comune import caso, fine

P = []


def prova(categoria, volte=1, secondi=10):
    def d(f):
        for i in range(volte):
            P.append((categoria, f.__name__ + (f" #{i + 1}" if volte > 1 else ""), f, secondi))
        return f
    return d


def E(n):
    from lavori import Esecutore
    return Esecutore(n)


def tipo(f):
    try:
        return f()
    except Exception as e:
        return type(e).__name__


@prova("base")
def risultati_e_dipendenze():
    with E(3) as e:
        e.aggiungi("a", lambda r: 1)
        e.aggiungi("b", lambda r: 2)
        e.aggiungi("c", lambda r: sorted(r.items()), dopo=("a", "b"))
        assert e.risultato("c", 5) == [("a", 1), ("b", 2)]
        assert e.risultato("c") == [("a", 1), ("b", 2)]


@prova("base")
def argomenti_sbagliati():
    assert tipo(lambda: E(0)) == "ValueError"
    with E(1) as e:
        e.aggiungi("a", lambda r: 1)
        assert tipo(lambda: e.aggiungi("a", lambda r: 2)) == "ValueError"
        assert tipo(lambda: e.aggiungi("b", lambda r: 2, dopo=["zz"])) == "ValueError"
        assert tipo(lambda: e.aggiungi("b", lambda r: 2, dopo=["b"])) == "ValueError"
        assert tipo(lambda: e.aggiungi("b", lambda r: 2, tentativi=0)) == "ValueError"
        for f in (e.stato, e.risultato, e.annulla):
            assert tipo(lambda f=f: f("b")) == "KeyError"
        e.aggiungi("b", lambda r: 3)
        assert e.risultato("b", 5) == 3


@prova("base")
def iterabile_dopo_e_doppioni():
    with E(1) as e:
        e.aggiungi("a", lambda r: 1)
        e.aggiungi("b", lambda r: r, dopo=(x for x in ["a", "a"]))
        assert e.risultato("b", 5) == {"a": 1}


@prova("priorita")
def ordine_dei_pronti():
    v, via = [], threading.Event()
    with E(1) as e:
        e.aggiungi("0", lambda r: via.wait(5))
        for n, p in (("a", 0), ("b", 5), ("c", 0), ("d", -1), ("f", 5)):
            e.aggiungi(n, lambda r, n=n: v.append(n), priorita=p)
        via.set()
    assert v == ["b", "f", "a", "c", "d"], v


@prova("priorita")
def nuovo_tentativo_torna_al_suo_posto():
    v, via = [], threading.Event()

    def mal(r):
        v.append("x")
        if v.count("x") < 3:
            raise ValueError
    with E(1) as e:
        e.aggiungi("0", lambda r: via.wait(5))
        e.aggiungi("x", mal, tentativi=3)
        e.aggiungi("y", lambda r: v.append("y"))
        e.aggiungi("z", lambda r: v.append("z"), priorita=1)
        via.set()
    assert v == ["z", "x", "x", "x", "y"], v


@prova("priorita")
def urgente_passa_fra_i_tentativi():
    v = []
    with E(1) as e:
        def mal(r):
            v.append("x")
            if len(v) == 1:
                e.aggiungi("u", lambda r: v.append("u"), priorita=9)
                raise ValueError
        e.aggiungi("x", mal, tentativi=2)
        e.risultato("x", 5)
    assert v == ["x", "u", "x"], v


@prova("fallimenti")
def tentativi_e_ultima_eccezione():
    n, ecc = [], [ValueError("1"), KeyError("2"), OSError("3")]

    def f(r):
        n.append(1)
        raise ecc[len(n) - 1]
    with E(2) as e:
        e.aggiungi("a", f, tentativi=3)
        try:
            e.risultato("a", 5)
        except OSError as x:
            assert x is ecc[2]
        assert e.stato("a") == "fallito" and len(n) == 3


@prova("fallimenti")
def salto_a_catena_e_dopo():
    via = threading.Event()
    with E(2) as e:
        e.aggiungi("a", lambda r: via.wait(5) and 1 / 0)
        e.aggiungi("k", lambda r: 1)
        e.aggiungi("b", lambda r: 1, dopo=["a", "k"])
        e.aggiungi("c", lambda r: 1, dopo=["b"])
        via.set()
        assert tipo(lambda: e.risultato("c", 5)) == "LavoroNonEseguito"
        assert [e.stato(x) for x in "abc"] == ["fallito", "saltato", "saltato"]
        e.aggiungi("d", lambda r: 1, dopo=["c", "k"])
        assert e.stato("d") == "saltato"
        assert e.annulla("d") is False


@prova("fallimenti")
def baseexception_non_blocca():
    def f(r):
        raise SystemExit(3)
    with E(1) as e:
        e.aggiungi("a", f)
        e.aggiungi("b", lambda r: 7)
        assert e.risultato("b", 5) == 7


@prova("fallimenti")
def risultato_che_e_una_eccezione():
    with E(1) as e:
        x = ValueError("valore")
        e.aggiungi("a", lambda r: x)
        e.aggiungi("n", lambda r: None)
        assert e.risultato("a", 5) is x and e.risultato("n", 5) is None and e.stato("a") == "riuscito"


@prova("annullo")
def annulla_in_attesa_e_no():
    via, dentro = threading.Event(), threading.Event()
    with E(1) as e:
        e.aggiungi("a", lambda r: dentro.set() or via.wait(5))
        e.aggiungi("b", lambda r: 1)
        e.aggiungi("c", lambda r: 1, dopo=["b"])
        dentro.wait(5)
        assert e.stato("a") == "in corso" and e.annulla("a") is False
        assert e.annulla("b") is True and e.annulla("b") is False
        assert e.stato("b") == "annullato" and e.stato("c") == "saltato"
        assert tipo(lambda: e.risultato("b")) == "LavoroNonEseguito"
        via.set()
    assert e.stato("a") == "riuscito"


@prova("annullo")
def annulla_sveglia_chi_aspetta():
    via, esito = threading.Event(), []
    with E(1) as e:
        e.aggiungi("a", lambda r: via.wait(8))
        e.aggiungi("b", lambda r: 1)
        t = threading.Thread(target=lambda: esito.append(tipo(lambda: e.risultato("b"))))
        t.start()
        time.sleep(.1)
        e.annulla("b")
        t.join(2)
        via.set()
    assert esito == ["LavoroNonEseguito"], esito


@prova("attesa")
def tempo_scaduto():
    via = threading.Event()
    with E(1) as e:
        e.aggiungi("a", lambda r: via.wait(5) and 4)
        t = time.monotonic()
        assert tipo(lambda: e.risultato("a", .2)) == "TimeoutError"
        assert .15 < time.monotonic() - t < 1.5
        assert tipo(lambda: e.risultato("a", 0)) == "TimeoutError"
        via.set()
        assert e.risultato("a", 5) == 4


@prova("attesa")
def lavoro_che_solleva_timeouterror():
    def f(r):
        raise TimeoutError("mio")
    with E(1) as e:
        e.aggiungi("a", f)
        try:
            e.risultato("a", 5)
        except TimeoutError as x:
            assert str(x) == "mio"


@prova("annidati")
def attesa_da_dentro_con_un_operaio():
    with E(1) as e:
        def a(r):
            e.aggiungi("b", b)
            return e.risultato("b") + 1

        def b(r):
            e.aggiungi("c", lambda r: 10)
            return e.risultato("c") + 1
        e.aggiungi("a", a)
        assert e.risultato("a", 5) == 12


@prova("annidati")
def mai_piu_del_limite():
    lock, ora, massimo = threading.Lock(), [0], [0]

    def lavora(s=.01):
        with lock:
            ora[0] += 1
            massimo[0] = max(massimo[0], ora[0])
        time.sleep(s)
        with lock:
            ora[0] -= 1
    with E(3) as e:
        def padre(i):
            def f(r):
                lavora()
                for k in range(3):
                    e.aggiungi((i, k), lambda r: lavora())
                for k in range(3):
                    e.risultato((i, k))
                lavora()
            return f
        for i in range(12):
            e.aggiungi(i, padre(i))
        for i in range(12):
            e.risultato(i, 8)
    assert massimo[0] == 3, massimo


@prova("annidati")
def chi_riprende_ha_la_precedenza():
    v = []
    with E(1) as e:
        def a(r):
            e.aggiungi("b", lambda r: v.append("b"), priorita=5)
            e.aggiungi("c", lambda r: v.append("c"), priorita=1)
            e.risultato("b")
            v.append("a")
        e.aggiungi("a", a)
        e.risultato("a", 5)
        e.risultato("c", 5)
    assert v == ["b", "a", "c"], v


@prova("annidati")
def tempo_scaduto_da_dentro():
    via, v = threading.Event(), []
    with E(1) as e:
        def a(r):
            e.aggiungi("b", lambda r: via.wait(5))
            try:
                e.risultato("b", .2)
            except TimeoutError:
                pass  # se nel frattempo b e' finito vale anche il suo risultato
            v.append(e.stato("b"))
        e.aggiungi("a", a)
        time.sleep(.5)
        assert v == [], v
        via.set()
        e.risultato("a", 5)
    assert v == ["riuscito"], v


@prova("chiusura")
def chiudi_aspetta_e_niente_thread():
    prima, v = set(threading.enumerate()), []
    e = E(4)
    for i in range(20):
        e.aggiungi(i, lambda r, i=i: time.sleep(.01) or v.append(i), dopo=[i - 1] if i % 5 else [])
    e.chiudi()
    assert len(v) == 20 and not set(threading.enumerate()) - prima
    e.chiudi()
    e.chiudi(attendi=False)
    assert tipo(lambda: e.aggiungi("z", lambda r: 1)) == "RuntimeError"
    assert e.risultato(3) is None and e.stato(3) == "riuscito"


@prova("chiusura")
def chiudi_subito():
    prima, dentro = set(threading.enumerate()), threading.Event()
    e = E(1)
    e.aggiungi("a", lambda r: dentro.set() or time.sleep(.2) or 5)
    e.aggiungi("b", lambda r: 1)
    e.aggiungi("c", lambda r: 1, dopo=["a"])
    dentro.wait(5)
    e.chiudi(attendi=False)
    assert e.stato("a") == "riuscito" and e.stato("b") == "annullato" and e.stato("c") in ("annullato", "saltato")
    assert not set(threading.enumerate()) - prima


@prova("chiusura")
def chiudi_subito_durante_i_tentativi():
    dentro, n = threading.Event(), []

    def f(r):
        n.append(1)
        dentro.set()
        time.sleep(.2)
        raise ValueError
    e = E(1)
    e.aggiungi("a", f, tentativi=50)
    dentro.wait(5)
    e.chiudi(attendi=False)
    assert len(n) == 1 and e.stato("a") in ("annullato", "fallito"), (n, e.stato("a"))


@prova("chiusura")
def con_eccezione_nel_with():
    dentro, v = threading.Event(), []
    try:
        with E(1) as e:
            e.aggiungi("a", lambda r: dentro.set() or time.sleep(.1))
            e.aggiungi("b", lambda r: v.append(1))
            dentro.wait(5)
            raise KeyError("x")
    except KeyError:
        pass
    assert not v and e.stato("b") == "annullato"


@prova("chiusura")
def chiudi_da_dentro():
    with E(1) as e:
        e.aggiungi("a", lambda r: tipo(e.chiudi))
        assert e.risultato("a", 5) == "RuntimeError"


@prova("chiusura")
def chiudi_con_attese_annidate():
    e = E(1)

    def a(r):
        e.aggiungi("b", lambda r: 1)
        time.sleep(.1)
        return e.risultato("b")
    e.aggiungi("a", a)
    e.risultato("a", 5)
    e.chiudi()


@prova("chiusura")
def due_chiudi_insieme():
    e = E(2)
    for i in range(10):
        e.aggiungi(i, lambda r: time.sleep(.02))
    t = [threading.Thread(target=e.chiudi) for _ in range(4)]
    [x.start() for x in t]
    [x.join(5) for x in t]
    assert not any(x.is_alive() for x in t)


@prova("carico", volte=5, secondi=30)
def grafo_a_caso():
    import random
    r = random.Random()
    n, conta, lock = 600, {}, threading.Lock()
    with E(8) as e:
        dip = {}

        def f(i):
            def g(ris):
                with lock:
                    conta[i] = conta.get(i, 0) + 1
                assert set(ris) == set(dip[i])
                if i % 7 == 0 and conta[i] < 2:
                    raise ValueError
                return sum(ris.values()) + 1
            return g

        def metti(da, a):
            for i in range(da, a):
                dip[i] = r.sample(range(da, i), min(i - da, 3))
                e.aggiungi(i, f(i), dopo=dip[i], tentativi=2, priorita=r.randint(0, 3))
        t = [threading.Thread(target=metti, args=(k * 150, k * 150 + 150)) for k in range(4)]
        [x.start() for x in t]
        [x.join() for x in t]
    val = {}
    for i in range(n):
        val[i] = sum(val[d] for d in dip[i]) + 1
        assert e.risultato(i) == val[i]
        assert conta[i] == (2 if i % 7 == 0 else 1)


@prova("carico", volte=3, secondi=30)
def annulli_in_corsa():
    fatti, lock = [], threading.Lock()

    def f(i):
        def g(r):
            with lock:
                fatti.append(i)
        return g
    si = []
    with E(4) as e:
        for i in range(400):
            e.aggiungi(i, f(i))
            if i % 2:
                si += [i] if e.annulla(i) else []
    assert sorted(fatti + si) == list(range(400))
    assert all(e.stato(i) == "annullato" for i in si)


@prova("carico", secondi=20)
def fermo_non_consuma():
    with E(4) as e:
        e.aggiungi("a", lambda r: time.sleep(1.2))
        t = threading.Thread(target=lambda: e.risultato("a"))
        t.start()
        c = time.process_time()
        time.sleep(1)
        c = time.process_time() - c
        t.join()
    assert c < .15, c


@prova("carico", secondi=20)
def catena_lunga():
    with E(2) as e:
        e.aggiungi(0, lambda r: 0)
        for i in range(1, 5000):
            e.aggiungi(i, lambda r, i=i: r[i - 1] + 1, dopo=[i - 1])
        assert e.risultato(4999, 15) == 4999


@prova("carico", secondi=20)
def salto_lungo():
    via = threading.Event()
    with E(1) as e:
        e.aggiungi(0, lambda r: via.wait(5) and 1 / 0)
        for i in range(1, 5000):
            e.aggiungi(i, lambda r: 1, dopo=[i - 1])
        via.set()
        assert tipo(lambda: e.risultato(4999, 10)) == "LavoroNonEseguito"


def scenario(f):
    """Il codice della prova, senza il nome che direbbe la regola."""
    corpo = inspect.getsource(f).split("\n", 1)[1].replace(f"def {f.__name__}(", "def scenario(", 1)
    return f"import threading\nimport time\n\nfrom lavori import Esecutore as E\n\n{inspect.getsource(tipo)}\n{corpo}"


for cat, nome, f, s in P:
    # I thread bloccati di un caso non devono fermare gli altri.
    esito = []

    def corri(f=f, esito=esito):
        try:
            f()
            esito.append("ok")
        except BaseException as x:  # noqa: BLE001
            esito.append(f"{type(x).__name__}: {x}")
    t = threading.Thread(target=corri, daemon=True)
    t.start()
    t.join(s)
    caso(cat, nome, ("valore", "ok"), lambda e=esito: e[0] if e else "bloccato",
         ingresso=scenario(f), racconta=lambda a, b, s=s, f=f: (scenario(f), "finisce senza errori", b if b != "bloccato" else f"non finisce entro {s} s"))
fine()
import os

os._exit(0)
