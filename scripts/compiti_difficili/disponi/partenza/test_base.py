import pytest

from disponi import disponi


def test_corto():
    assert disponi({"b": 1, "a": [1, 2]}) == "{'a': [1, 2], 'b': 1}"


def test_lungo():
    assert disponi(["uno", "due", "tre"], width=10) == "['uno',\n 'due',\n 'tre']"


def test_non_valido():
    with pytest.raises(ValueError):
        disponi([], width=0)
