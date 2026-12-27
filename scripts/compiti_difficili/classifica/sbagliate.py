SBAGLIATE = [
    ("il gruppo piccolo non ricomincia", "riferimento", "return [g for pezzo in pezzi for g in ordina(pezzo)]", "return [g for pezzo in pezzi for g in _a_gruppi(pezzo, lambda s: (tutto[s][5] - tutto[s][6], tutto[s][5], tutto[s][2], -tutto[s][7]))]"),
    ("avulsa anche con partite da giocare", "riferimento", "if dentro and not any(a in gruppo and b in gruppo for a, b in mancano):", "if dentro:"),
    ("si stacca prima chi ha piu' punti fra loro, un dato alla volta", "riferimento", "lambda s: (t[s][0], t[s][5] - t[s][6], t[s][5]))\n", "lambda s: t[s][0])\n"),
    ("tavolino sempre 0-3", "riferimento", "if scarto < 3:", "if True:"),
    ("scarto con il segno sbagliato", "riferimento", "(1 if perde == \"casa\" else -1)", "1"),
    ("meta' giusta annullata", "riferimento", "if 2 * sum(sue) < len(sue):", "if 2 * sum(sue) <= len(sue):"),
    ("due ritirate: una vince", "riferimento", "(b, 0 if b in ritirate else 3, 3 if b in ritirate else 0)", "(b, 0 if a not in ritirate else 3, 3 if a not in ritirate else 0)"),
    ("i pari punti senza penalita'", "riferimento", "in _a_gruppi(squadre, punti)", "in _a_gruppi(squadre, lambda s: tutto[s][0])"),
    ("posizioni di fila", "riferimento", "posto = len(righe) + 1", "posto = len({x[0] for x in righe}) + 1"),
    ("cartellini rossi come gialli", "riferimento", "+ 3 * (p.get(\"rossi\")", "+ (p.get(\"rossi\")"),
    ("partite vinte saltate", "riferimento", "tutto[s][5], tutto[s][2], -tutto[s][7]", "tutto[s][5], -tutto[s][7]"),
]
