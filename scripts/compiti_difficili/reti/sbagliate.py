SBAGLIATE = [
    ("zeri iniziali accettati", "alternativa", "or (len(p) > 1 and p[0] == \"0\")", ""),
    ("si comprime anche un solo gruppo di zeri", "alternativa", "lungo, dove = 1, None", "lungo, dove = 0, None"),
    ("a parita' vince l'ultimo gruppo di zeri", "alternativa", "if j - i > lungo:", "if j - i >= lungo and j - i > 1:"),
    ("doppi due punti che non sostituiscono niente", "alternativa", "mancano < 1 if doppio", "mancano < 0 if doppio"),
    ("maschera inversa rifiutata", "alternativa", "for prova in (m, m ^ 0xffffffff):", "for prova in (m,):"),
    ("maschera inversa provata per prima", "alternativa", "for prova in (m, m ^ 0xffffffff):", "for prova in (m ^ 0xffffffff, m):"),
    ("bit in piu' mai controllati", "alternativa", "if resto and stretta:", "if False:"),
    ("reti vicine non unite", "alternativa", "n <= tratti[-1][1] + 1:", "n <= tratti[-1][1]:"),
    ("sottoreti di un indirizzo solo", "alternativa", "    if p == BIT[v]:\n        return [_testo(v, n, p)]\n", ""),
    ("ordine di togli", "alternativa", "for k in range(p + 1, q + 1):", "for k in range(q, p, -1):"),
    ("IPv4 dentro IPv6 rifiutato", "alternativa", "if \".\" in coda:", "if False:"),
]
