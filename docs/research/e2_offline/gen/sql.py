import sqlite3
from comuni import *
def tabelle(r):
    T = {}
    for n, cols in (('t', [('a','INTEGER'),('b','INTEGER'),('s','TEXT')]), ('u', [('a','INTEGER'),('x','REAL'),('k','TEXT')])):
        gen = {'INTEGER': lambda: r.choice([None,0,1,2,3,-7,10]), 'REAL': lambda: r.choice([None,0.0,1.5,-2.25,3.0,7.5]), 'TEXT': lambda: r.choice([None,'','a','B','ab','10','9','x%'])}
        T[n] = (cols, [tuple(gen[t]() for _, t in cols) for _ in range(r.randrange(0,7))])
    return T
def espr(r, C, p=0):
    k = r.random()
    if p > 2 or k < .35: return r.choice(C)
    if k < .5: return r.choice(['0','1','2','1.5','NULL',"'a'","'10'","''",'-3'])
    if k < .7: return f"{espr(r,C,p+1)} {r.choice(['+','-','*','/','%','||'])} {espr(r,C,p+1)}"
    if k < .78: return f"({espr(r,C,p+1)})"
    if k < .9:
        f = r.choice(['ABS(#)','COALESCE(#,#)','IFNULL(#,#)','NULLIF(#,#)','LENGTH(#)','UPPER(#)','LOWER(#)','SUBSTR(#,2)','SUBSTR(#,-1,2)','TRIM(#)','ROUND(#)','ROUND(#,1)','TYPEOF(#)',"REPLACE(#,'a','b')","INSTR(#,'a')"])
        while '#' in f: f = f.replace('#', espr(r,C,p+2), 1)
        return f
    return f"CASE WHEN {cond(r,C,p+1)} THEN {espr(r,C,p+1)} ELSE {espr(r,C,p+1)} END"
def cond(r, C, p=0):
    k = r.random(); e = lambda: espr(r,C,p+1)
    if p < 3 and k < .3: return f"{cond(r,C,p+1)} {r.choice(['AND','OR'])} {cond(r,C,p+1)}"
    if p < 3 and k < .4: return f"({cond(r,C,p+1)})"
    if p < 3 and k < .47: return f"NOT {cond(r,C,p+1)}"
    if k < .75: return f"{e()} {r.choice(['=','==','!=','<>','<','<=','>','>='])} {e()}"
    if k < .82: return f"{e()} IS {r.choice(['','NOT '])}NULL"
    if k < .89: return f"{e()} {r.choice(['','NOT '])}IN ({e()}, {e()})"
    if k < .94: return f"{e()} {r.choice(['','NOT '])}BETWEEN {e()} AND {e()}"
    return f"{e()} {r.choice(['','NOT '])}LIKE {r.choice(chr(39)+x+chr(39) for x in ['a%','%b','_','%','']) if False else chr(39)+r.choice(['a%','%b','_','%',''])+chr(39)}"
def semplice(r, n=None):
    k = r.random()
    if k < .55: F, C = 't', ['a','b','s']
    elif k < .8: F, C = f"t {r.choice(['JOIN','INNER JOIN','LEFT JOIN','LEFT OUTER JOIN'])} u ON t.a = u.a", ['t.a','b','s','x','k','u.a']
    elif k < .9: F, C = 't, u', ['t.a','b','s','x','k']
    else: F, C = '(SELECT a AS a, b + 1 AS b, s FROM t) q', ['a','q.b','s']
    n = n or r.randrange(1,4); W = f" WHERE {cond(r,C)}" if r.random() < .6 else ''
    if r.random() < .25:
        g = r.choice(C); ag = r.choice(['COUNT(*)','COUNT(#)','SUM(#)','AVG(#)','MIN(#)','MAX(#)','TOTAL(#)','COUNT(DISTINCT #)']).replace('#', r.choice(C))
        L = [g] + [ag] * (n - 1); return f"SELECT {', '.join(L)} FROM {F}{W} GROUP BY {g}" + (f" HAVING {ag} > 1" if r.random() < .3 else ''), n
    L = [espr(r,C) + (r.choice([' AS ',' ']) + f'c{i}' if r.random() < .3 else '') for i in range(n)]
    return f"SELECT {'DISTINCT ' if r.random()<.15 else ''}{', '.join(L)} FROM {F}{W}", n
def query(m, r):
    T = tabelle(r); q, n = semplice(r); o = False
    if r.random() < .15: q += f" {r.choice(['UNION','UNION ALL','INTERSECT','EXCEPT'])} {semplice(r,n)[0]}"
    if r.random() < .3:
        o = True; q += ' ORDER BY ' + ', '.join(f"{i+1}{r.choice(['',' ASC',' DESC'])}" for i in range(n))
        if r.random() < .5: q += f" LIMIT {r.randrange(0,5)}" + (f" OFFSET {r.randrange(0,3)}" if r.random() < .4 else '')
    c = sqlite3.connect(':memory:')
    for t, (cols, righe) in T.items():
        c.execute(f"CREATE TABLE {t} ({', '.join(a+' '+b for a,b in cols)})"); c.executemany(f"INSERT INTO {t} VALUES ({','.join('?'*len(cols))})", righe)
    try: a = ('v', c.execute(q).fetchall())
    except sqlite3.Error: a = ('e',)
    b = esito(m.esegui, T, q)
    if a[0] == b[0] == 'v':
        x, y = norma(a[1]), norma([tuple(z) for z in b[1]])
        if not o: x, y = sorted(map(str,x)), sorted(map(str,y))
        if x == y: return
    elif a[0] == b[0]: return
    return f'{q} su {T} atteso {str(a)[:200]} avuto {str(b)[:200]}'
NOMI = {'query': (query, 5000, 5)}
