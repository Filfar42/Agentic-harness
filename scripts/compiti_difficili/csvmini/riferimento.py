import csv
import io


def leggi(testo, **opzioni):
    csv.field_size_limit(10**8)
    try:
        return list(csv.reader(io.StringIO(testo, newline=""), **opzioni))
    except csv.Error as e:
        raise ValueError(str(e)) from None


def scrivi(righe, **opzioni):
    f = io.StringIO(newline="")
    try:
        csv.writer(f, **opzioni).writerows(righe)
    except csv.Error as e:
        raise ValueError(str(e)) from None
    return f.getvalue()
