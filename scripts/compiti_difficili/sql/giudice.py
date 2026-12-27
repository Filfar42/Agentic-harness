import importlib.util
import re
import sys

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, seme, vietati

spec = importlib.util.spec_from_file_location("rif_sql", "/giudice/riferimento.py")
rif = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rif)
vietati("mini_sql.py", {"sqlite3", "_sqlite3", "importlib", "duckdb"})
T = {
    "clienti": ([("id", "INTEGER"), ("nome", "TEXT"), ("citta", "TEXT"), ("fido", "REAL")],
                [(1, "Ada", "Roma", 100.0), (2, "bo", "Milano", None), (3, "Cid", None, 50.5), (4, "Dia", "Roma", 0.0), (5, "eva", "Bari", 100.0)]),
    "ordini": ([("id", "INTEGER"), ("cliente", "INTEGER"), ("importo", "REAL"), ("stato", "TEXT"), ("pezzi", "INTEGER")],
               [(10, 1, 20.0, "ok", 3), (11, 1, 35.5, "ko", 1), (12, 2, 7.25, "ok", None), (13, 3, None, "ok", 5), (14, 9, 1.0, None, 2),
                (15, 1, 20.0, "ok", 4), (16, 4, -3.0, "KO", 0)]),
    "n": ([("a", "INTEGER"), ("b", "INTEGER"), ("t", "TEXT")],
          [(1, 2, "x"), (None, 2, "10"), (3, None, "9"), (-7, 2, ""), (0, 0, None), (3, 2, "X%"), (1, 2, "x")]),
    "vuota": ([("k", "INTEGER"), ("v", "TEXT")], []),
}
Q = {
    "base": ["SELECT 1", "SELECT 1 + 2 * 3 - 4 / 2, 'a' || 1 || 2.0", "SELECT * FROM n", "select N.* , a+1 from N", "SELECT a AS z, b y FROM n WHERE z > 0",
             "SELECT DISTINCT a, b FROM n", "SELECT 'it''s', \"a\" FROM n", "SELECT a FROM n -- commento\nWHERE a = 1", "SELECT nome FROM clienti WHERE citta = 'Roma'",
             "SELECT -a, +b, - -a FROM n", "SELECT .5, 1., 1e2, 5 % 3", "SELECT a FROM n WHERE a", "SELECT 1 WHERE 0", "SELECT 'a' WHERE '1'", "SELECT 1;"],
    "null": ["SELECT a FROM n WHERE a <> 1", "SELECT NULL = NULL, NULL IS NULL, 1 IS NOT NULL", "SELECT a FROM n WHERE NOT (a > 0)", "SELECT NULL AND 0, NULL AND 1, NULL OR 1, NULL OR 0, NOT NULL",
             "SELECT 1 IN (2, NULL), 1 IN (1, NULL), 1 NOT IN (2, NULL), NULL IN (1), NULL IN (SELECT k FROM vuota)", "SELECT a FROM n WHERE a NOT IN (SELECT b FROM n)",
             "SELECT NULL + 1, NULL || 'a', NULL LIKE 'a', 1 BETWEEN NULL AND 0, 1 BETWEEN NULL AND 3", "SELECT COALESCE(NULL, NULL, 3), IFNULL(a, 'n'), NULLIF(a, 3) FROM n",
             "SELECT DISTINCT b FROM n", "SELECT a FROM n ORDER BY a", "SELECT a FROM n ORDER BY a DESC", "SELECT CASE WHEN NULL THEN 1 ELSE 2 END, CASE NULL WHEN NULL THEN 1 END"],
    "aritmetica": ["SELECT 7/2, -7/2, 7/-2, 7.0/2, 7%3, -7%3, 7%-3", "SELECT 1/0, 1%0, 1.0/0", "SELECT '3'+4, '3a'+4, 'a'+1, '1.5'*2, ''+0", "SELECT 7.5%2, 1+1.0, 3*1.0", "SELECT a/b FROM n",
                   "SELECT 1+2||3, 2*3||4", "SELECT 9223372036854775807 + 1", "SELECT 5/2*2.0, 5/2.0*2", "SELECT -'5', - 'a'", "SELECT 1=1.0, 1='1', '1'=1.0, 2<'1'", "SELECT 1 < 2 < 3, 3 > 2 > 1, 1 = 1 = 1",
                   "SELECT 2 - 1 - 1, 8/2/2, NOT 1 = 2, NOT 0 + 1"],
    "tipi": ["SELECT a = t FROM n", "SELECT t FROM n WHERE t > 5", "SELECT t FROM n WHERE t = 9", "SELECT a FROM n WHERE a = '1'", "SELECT t FROM n ORDER BY t", "SELECT a AS x FROM n UNION SELECT t FROM n ORDER BY x",
             "SELECT TYPEOF(a), TYPEOF(t), TYPEOF(1.0), TYPEOF(NULL), TYPEOF(a+0.5) FROM n", "SELECT MAX(1, 2.5, 'a'), MIN(3, 1.0), MAX(1, NULL)", "SELECT fido FROM clienti WHERE fido = 100",
             "SELECT nome FROM clienti WHERE id IN ('1', '2')", "SELECT 1 IN ('1'), '1' IN (1)", "SELECT a FROM n WHERE a BETWEEN '0' AND '2'", "SELECT fido || '' FROM clienti", "SELECT 1e20 || '', 0.1 || '', 100000.0 || ''"],
    "funzioni": ["SELECT ABS(-3), ABS(-2.5), ABS(NULL), ABS('-4')", "SELECT LENGTH('abc'), LENGTH(123), LENGTH(NULL), LENGTH(1.5)", "SELECT UPPER('aé'), LOWER('ABC')", "SELECT SUBSTR('hello', 2), SUBSTR('hello', 2, 2), SUBSTR('hello', -3, 2), SUBSTR('hello', 0, 2), SUBSTR('hello', 3, -2)",
                 "SELECT TRIM('  a '), TRIM('xxaxx', 'x')", "SELECT ROUND(2.5), ROUND(-2.5), ROUND(2.345, 2), ROUND(3), ROUND(1234.5, -2), ROUND(NULL)", "SELECT REPLACE('aXbX', 'X', 'yy'), REPLACE('a', '', 'b'), INSTR('hello', 'l'), INSTR('a', 'z')",
                 "SELECT 'abc' LIKE 'A%', 'abc' LIKE '_b_', 'a%' LIKE 'a%', 'abc' LIKE 'ab', 'ABC' NOT LIKE '%c'", "SELECT 12 LIKE '1%', 'a\nb' LIKE 'a%b'", "SELECT CASE a WHEN 1 THEN 'u' WHEN 3 THEN 't' END FROM n", "SELECT COALESCE(1)", "SELECT ABS()"],
    "join": ["SELECT c.nome, o.importo FROM clienti c JOIN ordini o ON o.cliente = c.id", "SELECT c.nome, o.id FROM clienti c LEFT JOIN ordini o ON o.cliente = c.id AND o.stato = 'ok'", "SELECT c.nome FROM clienti c LEFT JOIN ordini o ON o.cliente = c.id WHERE o.id IS NULL",
             "SELECT x.a, y.b FROM n x, n y WHERE x.a = y.b", "SELECT * FROM clienti c LEFT JOIN vuota v ON v.k = c.id", "SELECT COUNT(*) FROM clienti CROSS JOIN ordini", "SELECT * FROM vuota LEFT JOIN n ON 1",
             "SELECT a.nome, b.nome FROM clienti a JOIN clienti b ON a.citta = b.citta AND a.id < b.id", "SELECT c.nome, o.id, p.id FROM clienti c LEFT JOIN ordini o ON o.cliente=c.id LEFT JOIN ordini p ON p.cliente=c.id AND p.id > o.id",
             "SELECT id FROM clienti, ordini", "SELECT s.x FROM (SELECT a+1 AS x FROM n) s WHERE s.x > 1", "SELECT o.*, c.nome FROM ordini o INNER JOIN clienti c ON c.id = o.cliente", "SELECT * FROM (SELECT 1 AS a, 2 AS b) JOIN (SELECT 3 AS c)"],
    "gruppi": ["SELECT cliente, SUM(importo) FROM ordini GROUP BY cliente", "SELECT stato, COUNT(*) FROM ordini GROUP BY stato HAVING COUNT(*) > 1", "SELECT COUNT(*), SUM(k), AVG(k), TOTAL(k), MAX(k), GROUP_CONCAT(v) FROM vuota", "SELECT k, COUNT(*) FROM vuota GROUP BY k",
               "SELECT SUM(pezzi), SUM(importo), AVG(pezzi) FROM ordini", "SELECT COUNT(DISTINCT cliente), SUM(DISTINCT importo) FROM ordini", "SELECT cliente+0 AS k, MAX(importo) m FROM ordini GROUP BY k ORDER BY m DESC, k", "SELECT LOWER(stato), SUM(pezzi) FROM ordini GROUP BY 1",
               "SELECT a, b, COUNT(*) FROM n GROUP BY a, b", "SELECT SUM(a) + COUNT(b) * 2 FROM n", "SELECT citta, COUNT(*) FROM clienti GROUP BY citta HAVING citta IS NOT NULL ORDER BY 2 DESC, 1", "SELECT nome FROM clienti WHERE SUM(id) > 1", "SELECT SUM(SUM(id)) FROM clienti",
               "SELECT citta, MAX(fido), nome FROM clienti WHERE id < 4 GROUP BY citta", "SELECT GROUP_CONCAT(nome, '-') FROM (SELECT nome FROM clienti ORDER BY id)", "SELECT 1 FROM n HAVING COUNT(*) > 3", "SELECT COUNT(*) FROM n WHERE 0", "SELECT MIN(t), MAX(t) FROM n", "SELECT AVG(a) FROM n GROUP BY b ORDER BY b"],
    "insiemi": ["SELECT a FROM n UNION SELECT b FROM n", "SELECT a FROM n UNION ALL SELECT b FROM n", "SELECT a FROM n INTERSECT SELECT b FROM n", "SELECT a FROM n EXCEPT SELECT b FROM n", "SELECT 1 UNION SELECT 1.0", "SELECT 1 UNION ALL SELECT 2 UNION SELECT 1",
                "SELECT a FROM n UNION SELECT b FROM n ORDER BY 1 DESC LIMIT 2", "SELECT 1, 2 UNION SELECT 1", "SELECT 1 UNION ALL SELECT 2 EXCEPT SELECT 1", "SELECT a FROM n ORDER BY a UNION SELECT 1", "SELECT a x FROM n UNION SELECT b FROM n ORDER BY x", "SELECT NULL UNION SELECT NULL"],
    "sottoquery": ["SELECT nome FROM clienti c WHERE EXISTS (SELECT 1 FROM ordini o WHERE o.cliente = c.id)", "SELECT nome, (SELECT MAX(importo) FROM ordini WHERE cliente = clienti.id) FROM clienti", "SELECT nome FROM clienti WHERE id IN (SELECT cliente FROM ordini WHERE stato = 'ok')",
                   "SELECT id FROM ordini o WHERE importo = (SELECT MAX(importo) FROM ordini p WHERE p.cliente = o.cliente)", "SELECT (SELECT k FROM vuota)", "SELECT (SELECT a FROM n ORDER BY a DESC)", "SELECT (SELECT a, b FROM n)", "SELECT nome FROM clienti c WHERE (SELECT COUNT(*) FROM ordini WHERE cliente = c.id) > 1",
                   "SELECT id FROM clienti WHERE id NOT IN (SELECT cliente FROM ordini)", "SELECT * FROM (SELECT citta, COUNT(*) AS q FROM clienti GROUP BY citta) WHERE q > 1", "SELECT nome FROM clienti c WHERE NOT EXISTS (SELECT 1 FROM ordini WHERE cliente = c.id AND importo > (SELECT AVG(importo) FROM ordini))"],
    "ordine": ["SELECT a, b FROM n ORDER BY b DESC, a", "SELECT nome FROM clienti ORDER BY nome", "SELECT id FROM ordini ORDER BY importo, id DESC", "SELECT a FROM n ORDER BY a LIMIT 2 OFFSET 1", "SELECT a FROM n ORDER BY a LIMIT 1, 2", "SELECT a FROM n ORDER BY -a, b", "SELECT a FROM n ORDER BY 3", "SELECT a FROM n ORDER BY a LIMIT -1 OFFSET 2",
               "SELECT nome AS id FROM clienti ORDER BY id", "SELECT DISTINCT citta FROM clienti ORDER BY citta DESC", "SELECT a b, b a FROM n ORDER BY a, b", "SELECT id FROM clienti ORDER BY fido DESC, LENGTH(nome), id LIMIT 3", "SELECT a FROM n ORDER BY a LIMIT 0"],
    "non_valide": ["SELECT", "SELECT FROM n", "SELECT a FROM", "SELECT x FROM n", "SELECT a FROM nn", "SELECT z.a FROM n", "SELECT a FROM n WHERE", "SELECT a b c FROM n", "SELECT (1", "SELECT a FROM n GROUP BY", "SELECT a FROM n ORDER a", "SELECT 'a", "SELECT COUNT(a, b) FROM n", "SELECT NOFUNC(1)", "SELECT a FROM n LIMIT",
                   "SELECT a,, b FROM n", "SELECT * ", "SELECT a FROM n JOIN", "SELECT CASE WHEN 1 THEN 2", "SELECT a FROM n; SELECT 1", "SELECT 1 +", "SELECT a FROM n WHERE a IN 1, 2", "SELECT 1 LIMIT 1 LIMIT 2"],
}


def ordina(e, q):
    if e[0] == "valore" and "ORDER BY" not in q.upper():
        return e[0], sorted(e[1], key=repr)
    return e


def ingresso(q):
    usate = {k: v for k, v in T.items() if re.search(rf"\b{k}\b", q, re.I)}
    return f"esegui(tabelle, query)\nquery = {q!r}\ntabelle = {usate!r}"


def prova(cat, q, secondi=5):
    from mini_sql import esegui
    caso(cat, q, ordina(esito(lambda: rif.esegui(T, q), (ValueError,)), q),
         lambda: ordina(("valore", [tuple(x) for x in esegui(T, q)]), q)[1], secondi=secondi, ingresso=ingresso(q))


for cat, prove in Q.items():
    for q in prove:
        prova(cat, q)

r = seme(11)
NUM, TXT = ["x.a", "x.b", "y.a", "y.b", "x.a", "1", "0", "2", "NULL", "3.0"], ["x.t", "y.t", "'x'", "'10'"]


def num(p):
    if p <= 0 or r.random() < .35:
        return r.choice(NUM)
    k = r.random()
    if k < .55:
        return f"({num(p - 1)} {r.choice('+-*/%')} {num(p - 1)})"
    if k < .7:
        return f"COALESCE({num(p - 1)}, {num(p - 1)})"
    if k < .85:
        return f"CASE WHEN {cond(p - 1)} THEN {num(p - 1)} ELSE {num(p - 1)} END"
    return f"ABS({num(p - 1)})"


def cond(p):
    if p <= 0 or r.random() < .3:
        return f"{num(0)} {r.choice(['=', '<', '>=', '<>'])} {num(0)}"
    k = r.random()
    if k < .4:
        return f"({cond(p - 1)} {r.choice(['AND', 'OR'])} {cond(p - 1)})"
    if k < .5:
        return f"NOT {cond(p - 1)}"
    if k < .6:
        return f"{num(p - 1)} IS {r.choice(['', 'NOT '])}NULL"
    if k < .75:
        return f"{num(p - 1)} {r.choice(['', 'NOT '])}IN ({num(0)}, {num(0)}, {r.choice(['NULL', '1', '3'])})"
    if k < .85:
        return f"{num(p - 1)} BETWEEN {num(0)} AND {num(0)}"
    return f"{r.choice(TXT)} {r.choice(['=', '<', 'LIKE'])} {r.choice(TXT)}"


for _ in range(500):
    da = r.choice(["n x, n y", "n x JOIN n y ON " + cond(1), "n x LEFT JOIN n y ON " + cond(1)])
    q = f" FROM {da} WHERE {cond(2)}"
    if r.random() < .5:
        g = r.choice(["x.a", "y.b", "x.t"])
        q = f"SELECT {g}, COUNT(*), SUM({num(1)}), MAX({num(1)}){q} GROUP BY {g}"
        if r.random() < .4:
            q += f" HAVING COUNT({num(0)}) > 1"
    else:
        q = f"SELECT {r.choice(['', 'DISTINCT '])}{num(2)}, {num(1)}{q}"
    prova("casuali", q)
fine()
