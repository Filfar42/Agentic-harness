def esito(f, *a, **k):
    try: return ('v', f(*a, **k))
    except ValueError: return ('e',)
def norma(v):
    if isinstance(v, (list, tuple)): return [norma(x) for x in v]
    return f'{type(v).__name__}:{v!r}'
