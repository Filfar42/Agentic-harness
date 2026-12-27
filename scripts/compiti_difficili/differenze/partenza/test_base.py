import pytest

from differenze import passi, simili, somiglianza, unificato


def test_passi():
    assert passi("abc", "abd") == [("equal", 0, 2, 0, 2), ("replace", 2, 3, 2, 3)]
    assert somiglianza("abcd", "bcde") == 0.75


def test_unificato():
    assert unificato(["a\n", "b\n"], ["a\n", "c\n"], fromfile="x", tofile="y") == [
        "--- x\n", "+++ y\n", "@@ -1,2 +1,2 @@\n", " a\n", "-b\n", "+c\n"]


def test_simili():
    assert simili("pippo", ["pipo", "pluto", "pippa"]) == ["pipo", "pippa"]
    with pytest.raises(ValueError):
        simili("a", ["a"], n=0)
