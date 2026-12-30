from scorte import leggi


def test_leggi():
    assert leggi("AB12;5\n\nCD30;-2\n") == [("AB12", 5), ("CD30", -2)]
