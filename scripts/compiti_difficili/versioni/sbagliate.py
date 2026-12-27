SBAGLIATE = [
    ("pezzi di cifre confrontati come testo", "riferimento", "(0, int(p), \"\") if p.isdigit() else (1, 0, p)", "(1, 0, p)"),
    ("anteprime accettate ovunque", "riferimento", "if v[3] != INFINITO and v[:3] not in", "if False and v[:3] not in"),
    ("anteprima ammessa guardando tutte le alternative", "riferimento", "not in [c[3] for c in condizioni]:", "not in [c[3] for a in alternative for c in a]:"),
    ("^0.0 come ^0", "riferimento", "if p), len(parti) - 1)", "if p), 0)"),
    (">1.2 come >1.2.0", "riferimento", "((*base, 1) if intera else _dopo(parti))", "(*base, 1)"),
    ("<=1.2 come <=1.2.0", "riferimento", "(None, None, base, ammessa) if intera else (None, _dopo(parti), None, ammessa)", "(None, None, base, ammessa)"),
    ("~1 come ~1.0", "riferimento", "_dopo(parti[:2]), None", "_dopo((parti + [0])[:2]), None"),
    (">* accetta tutto", "riferimento", "if op in (\"<\", \">\") else", "if False else"),
    ("zeri iniziali nelle anteprime", "riferimento", "PEZZO = r\"(?:0|[1-9][0-9]*|", "PEZZO = r\"(?:[0-9]+|"),
    ("una dipendenza sconosciuta viene ignorata", "riferimento", " or any(d not in letti for d in x[2])", ""),
    ("versione alta preferita a non installare", "riferimento", "for x in ([] if vincoli else [None]) + letti[n]:", "for x in letti[n] + ([] if vincoli else [None]):"),
    ("vincolo su se stesso ignorato", "riferimento", "if n in x[2] and not _va_bene(x[0], x[2][n]):", "if False:"),
]
