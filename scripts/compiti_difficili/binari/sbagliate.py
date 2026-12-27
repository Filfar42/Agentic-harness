SBAGLIATE = [
    ("nessun allineamento", "alternativa", "            posto += -posto % misure[c]", "            pass"),
    ("allineamento anche con =", "alternativa", "nativo, ordine, i = formato[0] == \"@\",", "nativo, ordine, i = formato[0] in \"@=\","),
    ("long di 4 byte anche nativo", "alternativa", "l=8, L=8, n=8", "n=8"),
    ("decimali troncati", "alternativa", "return q + (r > meta or (r == meta and q & 1))", "return q"),
    ("a meta' sempre in su", "alternativa", "(r == meta and q & 1)", "r == meta"),
    ("numeri piccoli a zero", "alternativa", "math.ldexp(m, minimo) if e == 0", "0.0 if e == 0"),
    ("p non limita la lunghezza letta", "alternativa", "n = min(dati[posto], quanti - 1)", "n = dati[posto]"),
    ("p con 255 come tetto dimenticato", "alternativa", "bytes([min(len(v), 255)])", "bytes([len(v) % 256])"),
    ("traboccamento a infinito", "alternativa", "raise ValueError(\"numero troppo grande\")", "tutto = pieno << bm"),
    ("valori di troppo ignorati", "alternativa", "if servono != len(valori):", "if servono > len(valori):"),
]
