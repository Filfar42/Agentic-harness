import builtins
import io


def esegui(sorgente):
    uscita = io.StringIO()

    def stampa(*a, **k):
        k.setdefault("file", uscita)
        print(*a, **k)

    codice = compile(sorgente, "<programma>", "exec")
    try:
        exec(codice, {"__name__": "__main__", "__builtins__": {**vars(builtins), "print": stampa}})
    except BaseException as exc:
        exc.stampato = uscita.getvalue()
        raise
    return uscita.getvalue()
