from datetime import datetime

import pytest

from orari import prossimi


def test_esempi():
    # il 10 marzo 2026 e' martedi'
    ora = datetime(2026, 3, 10, 9, 30)
    assert prossimi("*/20 9-10 * * *", ora, 3) == [
        datetime(2026, 3, 10, 9, 40), datetime(2026, 3, 10, 10, 0), datetime(2026, 3, 10, 10, 20)]
    assert prossimi("30 9 * * lun-ven", ora) == [datetime(2026, 3, 11, 9, 30)]
    assert prossimi("0 8 L * *", ora) == [datetime(2026, 3, 31, 8, 0)]


def test_non_valida():
    with pytest.raises(ValueError):
        prossimi("60 * * * *", datetime(2026, 1, 1))
