import pytest

from motore import cerca


def test_esempi():
    assert cerca("b+", "aabbb") == (2, 5, ())
    assert cerca(r"(\w+)@(\w+)", "io: ada@casa") == (4, 12, ("ada", "casa"))
    assert cerca("x", "abc") is None
    assert cerca("(a)|(b)", "b") == (0, 1, (None, "b"))


def test_schema_non_valido():
    with pytest.raises(ValueError):
        cerca("(a", "a")
