import pytest

from interprete import esegui


def test_esempi():
    assert esegui("x = [i * 2 for i in range(3)]\nprint(x, sum(x))") == "[0, 2, 4] 6\n"
    assert esegui("def f(n):\n    return 1 if n < 2 else n * f(n - 1)\nprint(f(5))") == "120\n"


def test_errore():
    with pytest.raises(ZeroDivisionError) as e:
        esegui("print('a')\n1 / 0")
    assert e.value.stampato == "a\n"
