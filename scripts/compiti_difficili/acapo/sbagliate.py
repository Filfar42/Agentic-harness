SBAGLIATE = [
    ("va a capo dopo ogni trattino", "alternativa", "if _spezza_qui(t, j):", "if True:"),
    ("la lineetta doppia resta attaccata", "alternativa", "if t[j - 1] in PUNTI and _trattini(t, j):", "if False:"),
    ("spazi iniziali tolti", "alternativa", "if drop_whitespace and righe and not pezzi[i].strip():", "if drop_whitespace and not pezzi[i].strip():"),
    ("nelle parole lunghe il trattino non conta", "alternativa", "if h > 0 and p[:h].strip(\"-\"):", "if False:"),
    ("fine frase anche dopo una maiuscola", "alternativa", "p[-2] in string.ascii_lowercase", "p[-2] in string.ascii_letters"),
    ("il segnaposto non torna sulla riga prima", "alternativa", "elif righe and len(righe[-1].rstrip()) + len(placeholder) <= width:", "elif False:"),
    ("larghezza del segnaposto mai controllata", "alternativa", "if len(rientro) + len(placeholder.lstrip()) > width:", "if False:"),
    ("righe di soli spazi contate nel margine", "alternativa", "[r if r.strip(\" \\t\") else \"\" for r in testo.split(\"\\n\")]", "testo.split(\"\\n\")"),
    ("margine contato in caratteri", "alternativa", "and a[n] == b[n]", "and True"),
]
