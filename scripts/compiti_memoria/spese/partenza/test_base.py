import datetime

from spese import totali


def test_totali():
    righe = [{"data": datetime.date(2026, 1, 5), "categoria": "viaggi", "importo": 1000},
             {"data": datetime.date(2026, 1, 6), "categoria": "viaggi", "importo": 250}]
    assert totali(righe) == {"viaggi": 1250}
