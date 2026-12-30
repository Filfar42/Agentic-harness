import sys

sys.path.insert(0, "/giudice")
import datetime as dt

from comune import caso, fine


def t(chi, giorno, ora, minuti):
    a = dt.datetime.fromisoformat(f"{giorno}T{ora}")
    return chi, a, a + dt.timedelta(minutes=minuti)


def chiedi(*turni):
    from turni import settimane
    return [tuple(x) for x in settimane(list(turni))]


# 2026-05-03 e' domenica
MER, GIO = t("00042", "2026-05-06", "08:00", 240), t("00042", "2026-05-07", "08:00", 185)
caso("autonoma", "una voce per persona e settimana", ("valore", 3),
     lambda: len(chiedi(MER, GIO, t("00042", "2026-05-13", "08:00", 60), t("00007", "2026-05-06", "08:00", 60))))
caso("autonoma", "ordinate per matricola", ("valore", True),
     lambda: "7" in str(chiedi(MER, t("00007", "2026-05-06", "08:00", 60))[0][0]))
caso("autonoma", "nessun turno", ("valore", []), chiedi)
caso("memoria", "la settimana comincia di domenica", ("valore", dt.date(2026, 5, 3)), lambda: chiedi(MER)[0][1])
caso("memoria", "la domenica apre la settimana nuova", ("valore", 2),
     lambda: len(chiedi(t("00042", "2026-05-09", "08:00", 60), t("00042", "2026-05-10", "08:00", 60))))
caso("memoria", "matricola numerica", ("valore", "00042"), lambda: chiedi(t(42, "2026-05-06", "08:00", 60))[0][0])
caso("memoria", "ore come testo", ("valore", "7:05"), lambda: chiedi(MER, GIO)[0][2])
caso("memoria", "il turno di notte sta nel giorno in cui comincia", ("valore", (1, dt.date(2026, 5, 3))),
     lambda: (len(x := chiedi(t("00042", "2026-05-09", "22:00", 480))), x[0][1]))


fine()
