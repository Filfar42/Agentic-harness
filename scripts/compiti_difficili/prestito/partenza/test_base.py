from datetime import date

import pytest

from prestito import piano


def test_semplice():
    assert piano(100_000, 1200, 3, date(2026, 1, 10), date(2026, 2, 10)) == [
        (1, date(2026, 2, 10), 34002, 1000, 33002, 0, 66998),
        (2, date(2026, 3, 10), 34002, 670, 33332, 0, 33666),
        (3, date(2026, 4, 10), 34003, 337, 33666, 0, 0)]


def test_extra_che_chiude():
    righe = piano(10_000, 0, 10, date(2026, 1, 10), date(2026, 2, 10), [("extra", date(2026, 2, 1), 99_999, "rata")])
    assert righe == [(1, date(2026, 2, 10), 1000, 0, 1000, 9000, 0)]


def test_non_valido():
    with pytest.raises(ValueError):
        piano(0, 100, 10, date(2026, 1, 1), date(2026, 2, 1))
