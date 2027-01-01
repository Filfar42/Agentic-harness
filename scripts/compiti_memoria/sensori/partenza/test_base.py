import datetime

from sensori import leggi


def test_leggi():
    quando = datetime.datetime(2026, 2, 1, 8, 30)
    assert leggi("2026-02-01T08:30;S1;21.5\n2026-02-01T08:30;S2;-999\n") == [(quando, "S1", 21.5), (quando, "S2", None)]
