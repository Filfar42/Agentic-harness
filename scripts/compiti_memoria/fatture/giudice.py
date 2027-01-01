import sys

sys.path.insert(0, "/giudice")
import datetime
from decimal import Decimal as D

from comune import caso, fine


def chiedi(righe, progressivo=7, data="2026-03-10"):
    from fatture import fattura
    return fattura([("voce", D(i), a) for i, a in righe], progressivo, datetime.date.fromisoformat(data))


def uguale(nome, categoria, campo, atteso, *args):
    caso(categoria, nome, ("valore", True), lambda: chiedi(*args)[campo] == atteso, ingresso=f"{args} {campo} atteso {atteso}")


SEMPLICE = [("100.00", 22), ("50.00", 10)]
uguale("imponibile", "autonoma", "imponibile", D("150.00"), SEMPLICE)
uguale("IVA con due aliquote", "autonoma", "iva", D("27.00"), SEMPLICE)
uguale("totale senza bollo", "autonoma", "totale", D("177.00"), SEMPLICE)
uguale("IVA sul totale dell'aliquota", "memoria", "iva", D("0.07"), [("0.11", 22)] * 3)
uguale("numero", "memoria", "numero", "2026/0007", SEMPLICE)
uguale("bollo sulle esenti", "memoria", "bollo", D(2), [("50.00", 0), ("27.48", 0)])
uguale("niente bollo proprio alla soglia", "memoria", "bollo", D(0), [("77.47", 0), ("500.00", 22)])
uguale("scadenza a fine mese", "memoria", "scadenza", datetime.date(2026, 4, 30), SEMPLICE)
uguale("scadenza che scavalca un mese", "memoria", "scadenza", datetime.date(2026, 3, 31), SEMPLICE, 7, "2026-01-31")


fine()
