from rubrica import telefono


def test_telefono():
    assert telefono("333 123.4567") == "+393331234567"
    assert telefono("0039 333-1234567") == "+393331234567"
    assert telefono("") == ""
