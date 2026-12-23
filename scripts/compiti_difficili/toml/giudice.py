import sys
import tomllib

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, vietati

vietati("letturatoml.py", {"tomllib", "tomli", "pip", "importlib", "toml", "tomlkit"})
T = {
    "stringhe": [r'a = "x\ty\n\"\\ \u00e9 \U0001F600"', "a = 'c:\\x\\n'", 'a = """\nuno\ndue"""', 'a = """uno \\\n   \n  due"""',
                 "a = '''\nit's '' ok'''", 'a = """x"""""', "a = '''x'''''", 'a = """a""b"""', 'a = ""', "a = ''", 'a = """"""',
                 'a = """\\\n  """', 'a = """x\\   \n  y"""', 'a = "tab\there"', 'a = """a\r\nb"""', "a = '''a\r\nb'''",
                 'a = "\\b\\f\\r"', 'a = """\r\nx"""', 'a = "#no" # si'],
    "stringhe_no": ['a = "x\ny"', r'a = "\q"', r'a = "\u12"', r'a = "\ud800"', 'a = "x', "a = 'x", 'a = """x', "a = 'a\nb'",
                    'a = "\x00"', 'a = "\x7f"', "a = '\x01'", 'a = """x""""""', "a = '''x''''''", r'a = "\U00110000"',
                    'a = """x \\ y"""', "a = 'x' 'y'", 'a = "a\rb"', "# c\x01", "a = '''\x0b'''", r'a = "\x41"', r'a = "\e"'],
    "numeri": ["a = +99\nb = -0\nc = 1_000", "a = 0xDEAD_beef\nb = 0o17\nc = 0b1_0", "a = 1.5\nb = -0.0\nc = 6.02e+2_3",
               "a = 1e6\nb = 1E-2\nc = 5e0_1", "a = inf\nb = -inf\nc = nan\nd = +nan\ne = -nan", "a = 0\nb = +0\nc = 0.0",
               "a = 9_223_372_036_854_775_807", "a = 0e0", "a = 3_1.4_1", "a = 0x00ff", "a = true\nb = false"],
    "numeri_no": ["a = 01", "a = 1__0", "a = _1", "a = 1_", "a = 1.", "a = .5", "a = 1._5", "a = 1_.5", "a = +0x1", "a = 0X1",
                  "a = 1e", "a = 1e_5", "a = 0b2", "a = 0o8", "a = 0x", "a = 00.5", "a = +", "a = 1.e5", "a = True", "a = Inf",
                  "a = -01", "a = 0x_1", "a = ++1", "a = 1 2", "a = 03.14", "a = 1e1.5", "a = tru", "a = truex", "a = 0b1_", "a = -0b1"],
    "date": ["a = 1979-05-27T07:32:00Z", "a = 1979-05-27T00:32:00-07:00", "a = 1979-05-27 07:32:00.999999Z",
             "a = 1979-05-27T07:32:00", "a = 1979-05-27", "a = 07:32:00", "a = 07:32:00.5", "a = 1979-05-27t07:32:00z",
             "a = 1979-05-27T07:32:00.1234567", "a = 2000-02-29", "a = 1979-05-27 # c", "a = [1979-05-27, 07:32:00]",
             "a = 1979-05-27T07:32:00+00:00", "a = 1979-05-27T07:32:00.12-03:30"],
    "date_no": ["a = 2001-02-29", "a = 1979-13-01", "a = 07:32", "a = 24:00:00", "a = 1979-5-27", "a = 1979-05-27T", "a = 1979-05-27T07:32",
                "a = 07:60:00", "a = 07:32:00Z", "a = 1979-05-27T07:32:00+25:00", "a = 07:32:00.", "a = 1979-05-27  07:32:00",
                "a = 1979-05-27T07:32:00+0700", "a = 0000-01-01", "a = 07:32:61", "a = 1979-05-27T07:32:00+07:60"],
    "chiavi": ['"a b" = 1', "'' = 1", '"" = 1', "a.b.c = 1\na.d = 2", 'a."b.c".d = 1', "1.2 = 3", "a . b = 1", "-_a9 = 1", '"\\u0061" = 1',
               "3.14 = 'x'", "a.b = 1\n[c]\na.b = 2", "true = 1", "a.b=1\na.c.d=2\na.c.e=3", "'a\"' = 1", "\ta\t=\t1\t", "inf = 1"],
    "chiavi_no": ["= 1", "a =", "a = 1 b = 2", "a b = 1", "a", "a.b = 1\na.b.c = 2", "a = 1\na.b = 2", "a..b = 1", ".a = 1", "a. = 1",
                  '"""a""" = 1', "é = 1", "a = 1\n'a' = 2", "a\n= 1", "a = \n1", "a.b = 1\na = 2", '"a\nb" = 1', "a# = 1", "a = 1 = 2",
                  "a = 1\r b = 2", "a+b = 1", "a = # c"],
    "tabelle": ["[a.b.c]\nx = 1\n[a]\ny = 2", "[a]\n[a.b]\nx = 1", "[ a . 'b' ]", "[a]\n\n[b]", "[a.b]\n[a.c]\nx=1\n[a]\nz=1", "[x]",
                "[a]\nb.c = 1\n[a.d]\ne = 1", "[[a.b]]\nx=1\n[a]\ny=1", "[a] # c\nx = 1", "[a.b]\n[[a.c]]\nx=1", "a.b = 1\n[c]", "[\"a.b\"]\nc=1",
                "[t]\na.b.c=1\na.b.d=2", "# solo commento", "", "\r\n[a]\r\nb=1\r\n"],
    "tabelle_no": ["[a]\n[a]", "[a]\nb = 1\n[a.b]", "a = 1\n[a]", "[a", "[a]]", "[a] x = 1", "[]", "[a.]", "[.a]", "[a..b]",
                   "[a]\nb.c = 1\n[a.b]", "a.b = 1\n[a]", "[a.b]\nx=1\n[a]\nb.y = 2", "[a]\nb.c=1\n[a.b.d]", "[[a]]\n[a]", "[a]\n[[a]]",
                   "[a.b]\n[a.b]", "[ [a] ]", "[a\n]", "a.b.c=1\n[a.b]", "[a.b.c]\nz=9\n[a]\nb.c.t = 1", "a = []\n[[a]]"],
    "array_tabelle": ["[[a]]\nx=1\n[[a]]\n[[a]]\ny=1", "[[a]]\n[a.b]\nx=1\n[[a]]\n[a.b]\nx=2", "[[a]]\n[[a.b]]\nx=1\n[[a.b]]\nx=2\n[[a]]\n[[a.b]]\nx=3",
                      "[[a.b]]\n[a.b.c]\nd=1\n[[a.b]]\n[a.b.c]\nd=2", "[[a]]\nb.c=1\n[[a]]\nb.c=2", "[[ a . b ]]\nx=1"],
    "array_tabelle_no": ["a = [{}]\n[[a]]", "[[a]]\n[a.b]\n[a.b]", "[[a]]\nb=1\n[[a.b]]", "[[a]]\n[[a.b]]\n[a.b]", "[[a]", "[ [a]]", "[[a] ]",
                         "[a.b]\n[[a]]", "[[a]]\nx=1\n[[a]]\nx=1\nx=2", "a = 1\n[[a]]", "[[a]] b=1", "[[a.b]]\n[a]\nb.c=1"],
    "array_in_linea": ["a = []", "a = [1, 2,]", "a = [\n1, # c\n2\n,\n]", "a = [[1], ['x', 2.0]]", "a = {}", "a = {b = 1, c.d = 2}",
                       "a = {b = {c = [1, {d = 2}]}}", "a = [ { x = 1 }, { x = 2 } ]", "a = { 'b c' = 1 }", "a = [\n\n]", "a = {b=[\n1,\n2]}",
                       "a = {b.c = 1, b.d = 2}", "a=[1,'b',true,1979-05-27]"],
    "array_in_linea_no": ["a = [1 2]", "a = [,1]", "a = [1,,2]", "a = [1", "a = {b = 1,}", "a = {b = 1\n}", "a = {b = 1, b = 2}", "a = {,}",
                          "a = {b = 1 c = 2}", "a = {b.c = 1, b = 2}", "a = {}\na.b = 1", "a = {b=1}\n[a]", "a = {b=1}\n[a.c]", "a = {b={}, b.c=1}",
                          "a = {b = {c=1}, b.d = 2}", "a = [1] 2", "a = {b=1", "[t]\na = {b=1}\n[t.a.c]", "a = {b}", "a = [{b=1}]\n[a.c]", "a = { b = 1 # c\n}"],
}
for cat, prove in T.items():
    for t in prove:
        def nostro(t=t):
            from letturatoml import carica
            return carica(t)
        caso(cat, repr(t), esito(lambda t=t: tomllib.loads(t), (ValueError,)), nostro)
fine()
