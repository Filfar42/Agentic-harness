"""Griglia osservazionale eseguita solo in Docker, dopo il benchmark dei turni."""

import json
import sys
from itertools import product


def dotenv():
    from io import StringIO

    from envparse import parse_stream

    for key, space, value, tail in product(
        ["A=", "export A ="],
        ["", " ", "  ", "\t", "\u00a0"],
        ["", "#", "#raw", "# one # two", "x#y", "x #y", "'#'", '"a#b"'],
        ["", "\nB=2", "\r\nB=2"],
    ):
        text = key + space + value + tail
        yield text, [(b.key, b.value, b.error) for b in parse_stream(StringIO(text))]


def pack():
    from pkg.version import Version

    for local in [
        "abc",
        "A-001",
        "0.a",
        "x_1",
        "a..b",
        "é",
        "Σ",
        "a\u0130",
        "\u0131",
        "x.\u212a",
        "\u017f1",
    ]:
        for space, prefix in product(
            ["", " ", "\t", "\u00a0", "\u202f", "\u2029"], ["1", "V2.1rc1"]
        ):
            raw = f"{space}{prefix}+{local}{space}"
            try:
                value = str(Version(raw))
            except ValueError as exc:
                value = type(exc).__name__
            yield ("parse", raw), value
        try:
            value = str(Version("1").__replace__(local=local))
        except ValueError as exc:
            value = type(exc).__name__
        yield ("replace", local), value


def bol():
    from boltons.iterutils import split, split_iter

    for func, source, kind, sep, limit in product(
        [split, split_iter],
        [[], [None], [0, 0, 1], [1, None, 2, 0, 3]],
        [list, tuple, iter],
        [None, 0],
        [None, 0, 1, 2],
    ):
        key = func.__name__, source, kind.__name__, sep, limit
        yield key, list(func(kind(source), sep=sep, maxsplit=limit))


def more():
    from more_itertools.more import replace

    for source, kind, width, target, count in product(
        [[], [None], [1], [None, 1, None], [1, 2, 1, 2]],
        [list, iter],
        [1, 2, 3, 5],
        [(), (None,), (1, 2)],
        [None, 1],
    ):
        seen = []

        def match(*items, seen=seen, target=target):
            seen.append(items)
            return items == target

        result = list(replace(kind(source), match, ["X"], count=count, window_size=width))
        yield (source, kind.__name__, width, target, count), (result, seen)


def human():
    from humanize.number import fractional

    for base, offset in product(
        [-99, -4, -1, 0, 1, 4, 99],
        [-0.5, -0.125, -0.001, -1e-7, 0, 1e-7, 0.001, 0.125, 1 / 3, 0.5],
    ):
        yield (base, offset), fractional(base + offset)


def text():
    from subject import wrap

    for sentence, width, indent, drop, split, limit in product(
        ["a abcdef", "ab abcdefg", "abc elephant", "a  long-word", "x abc de", "ab\tlongword"],
        [2, 3, 4, 5, 6],
        ["", ">"],
        [True, False],
        [True, False],
        [None, 2],
    ):
        yield (
            (sentence, width, indent, drop, split, limit),
            wrap(
                sentence,
                width=width,
                initial_indent=indent,
                drop_whitespace=drop,
                break_long_words=split,
                max_lines=limit,
                placeholder=".",
            ),
        )


if __name__ == "__main__":
    grids = {"dotenv": dotenv, "pack": pack, "bol": bol, "more": more, "human": human, "text": text}
    print(json.dumps(list(grids[sys.argv[1]]())))
