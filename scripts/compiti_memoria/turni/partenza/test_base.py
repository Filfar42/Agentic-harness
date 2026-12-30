import datetime as dt

import pytest
from turni import ErroreTurno, durata


def test_durata():
    assert durata(dt.datetime(2026, 5, 4, 8), dt.datetime(2026, 5, 4, 12, 30)) == 270


def test_rovesciato():
    with pytest.raises(ErroreTurno):
        durata(dt.datetime(2026, 5, 4, 12), dt.datetime(2026, 5, 4, 8))
