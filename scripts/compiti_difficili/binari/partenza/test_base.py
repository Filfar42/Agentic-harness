import pytest

from binari import dimensione, impacchetta, spacchetta


def test_impacchetta():
    assert impacchetta("<hB", -2, 7) == b"\xfe\xff\x07"
    assert impacchetta(">f", 1.5) == b"\x3f\xc0\x00\x00"
    with pytest.raises(ValueError):
        impacchetta("B", 256)


def test_spacchetta():
    assert spacchetta("<I3s", b"\x01\x00\x00\x00abc") == (1, b"abc")


def test_dimensione():
    assert dimensione("bi") == 8
    assert dimensione("<bi") == 5
