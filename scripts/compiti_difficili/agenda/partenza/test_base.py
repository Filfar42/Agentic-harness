from datetime import date, datetime, time

import pytest

from agenda import Agenda


def test_serie():
    a = Agenda()
    a.aggiungi("riunione", datetime(2026, 3, 2, 9, 0), 60, ogni="settimana")
    a.cancella("riunione", date(2026, 3, 9))
    assert a.eventi(datetime(2026, 3, 1), datetime(2026, 3, 17)) == [
        (datetime(2026, 3, 2, 9), datetime(2026, 3, 2, 10), "riunione"),
        (datetime(2026, 3, 16, 9), datetime(2026, 3, 16, 10), "riunione")]
    with pytest.raises(KeyError):
        a.sposta("riunione", date(2026, 3, 10), datetime(2026, 3, 11, 9))


def test_liberi():
    a = Agenda()
    a.aggiungi("visita", datetime(2026, 3, 2, 10, 0), 30)
    assert a.liberi(datetime(2026, 3, 2), datetime(2026, 3, 3), 60, time(9), time(12)) == [
        (datetime(2026, 3, 2, 9), datetime(2026, 3, 2, 10)), (datetime(2026, 3, 2, 10, 30), datetime(2026, 3, 2, 12))]
