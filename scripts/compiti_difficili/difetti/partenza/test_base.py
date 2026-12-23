from datetime import date, datetime, timedelta

from ricorrenze import aggiungi_lavorativi, arrotonda, espandi, leggi_durata, pasqua, scrivi_durata, sottrai, unisci


def test_festivi():
    assert pasqua(2026) == date(2026, 4, 5)
    assert aggiungi_lavorativi(date(2026, 4, 3), 1) == date(2026, 4, 7)


def test_ricorrenze():
    regola = {"inizio": date(2026, 5, 4), "ogni": "settimana", "giorni": [0, 3], "volte": 3}
    assert espandi(regola, date(2026, 5, 1), date(2026, 6, 1)) == [date(2026, 5, 4), date(2026, 5, 7), date(2026, 5, 11)]


def test_intervalli_e_durate():
    assert unisci([(3, 5), (1, 4)]) == [(1, 5)]
    assert sottrai([(1, 5)], [(4, 9)]) == [(1, 4)]
    assert leggi_durata("1h30m") == timedelta(minutes=90)
    assert scrivi_durata(timedelta(minutes=65)) == "1:05"
    assert arrotonda(datetime(2026, 5, 4, 8, 7), 15) == datetime(2026, 5, 4, 8, 0)
