import datetime
from decimal import ROUND_HALF_UP, Decimal


def iva(imponibile, aliquota):
    return (imponibile * aliquota / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)


def fattura(righe, progressivo, data):
    imponibile = sum((r[1] for r in righe), Decimal(0))
    imposta = sum((iva(r[1], r[2]) for r in righe), Decimal(0))
    return {"numero": f"{progressivo}/{data.year}", "imponibile": imponibile, "iva": imposta, "bollo": Decimal(0),
            "totale": imponibile + imposta, "scadenza": data + datetime.timedelta(30)}
