import re


def cerca(schema, testo):
    try:
        m = re.search(schema, testo)
    except re.error as exc:
        raise ValueError(str(exc)) from None
    return m and (m.start(), m.end(), m.groups())
