from csvmini import leggi, scrivi


def test_leggi():
    assert leggi('a,"b,c"\r\n1,2\r\n') == [["a", "b,c"], ["1", "2"]]
    assert leggi("a;b", delimiter=";") == [["a", "b"]]


def test_scrivi():
    assert scrivi([["a", 'b"c', None, 1.5]]) == 'a,"b""c",,1.5\r\n'
