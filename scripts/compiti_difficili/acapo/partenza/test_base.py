import pytest

from acapo import accorcia, avvolgi, rientra, togli_margine


def test_avvolgi():
    assert avvolgi("uno due tre quattro", width=8) == ["uno due", "tre", "quattro"]
    with pytest.raises(ValueError):
        avvolgi("uno", width=0)


def test_accorcia():
    assert accorcia("uno due tre quattro", 14) == "uno due [...]"


def test_margini():
    assert togli_margine("  a\n    b\n") == "a\n  b\n"
    assert rientra("a\n\nb", "> ") == "> a\n\n> b"
