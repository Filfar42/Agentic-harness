from datetime import datetime, time

import pytest

from parcheggio import sosta


def test_feriale():
    # martedi' 10 marzo 2026
    assert sosta(datetime(2026, 3, 10, 10, 0), datetime(2026, 3, 10, 10, 15)) == (0, [])
    assert sosta(datetime(2026, 3, 10, 10, 0), datetime(2026, 3, 10, 11, 1)) == (360, [360])


def test_abbonamento():
    fascia = ({1}, time(9), time(11))
    assert sosta(datetime(2026, 3, 10, 10, 0), datetime(2026, 3, 10, 11, 30), [fascia]) == (120, [120])


def test_non_valida():
    with pytest.raises(ValueError):
        sosta(datetime(2026, 3, 10, 10, 0), datetime(2026, 3, 10, 9, 0))
