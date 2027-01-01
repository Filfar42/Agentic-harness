import datetime
from decimal import ROUND_HALF_UP, Decimal


def iva(imponibile, aliquota):
    return (imponibile * aliquota / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)


def fattura(righe, progressivo, data):
    somme = {}
    for _, importo, aliquota in righe:
        somme[aliquota] = somme.get(aliquota, Decimal(0)) + importo
    imponibile = sum(somme.values(), Decimal(0))
    imposta = sum((iva(x, a) for a, x in somme.items()), Decimal(0))
    bollo = Decimal(2) if somme.get(0, 0) > Decimal("77.47") else Decimal(0)
    d = data + datetime.timedelta(30)
    scadenza = (d.replace(day=28) + datetime.timedelta(4)).replace(day=1) - datetime.timedelta(1)
    return {"numero": f"{data.year}/{progressivo:04}", "imponibile": imponibile, "iva": imposta, "bollo": bollo,
            "totale": imponibile + imposta + bollo, "scadenza": scadenza}
