import sqlite3


def esegui(tabelle, query):
    con = sqlite3.connect(":memory:")
    for nome, (colonne, righe) in tabelle.items():
        con.execute(f'CREATE TABLE "{nome}" (' + ", ".join(f'"{c}" {t}' for c, t in colonne) + ")")
        con.executemany(f'INSERT INTO "{nome}" VALUES ({",".join("?" * len(colonne))})', righe)
    try:
        return con.execute(query).fetchall()
    except sqlite3.Error as exc:
        raise ValueError(str(exc)) from None
