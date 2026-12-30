def totali(righe):
    somme = {}
    for r in righe:
        c = r["categoria"] or "da classificare"
        somme[c] = somme.get(c, 0) + r["importo"]
    return somme


def esporta(righe):
    fuori = ["data;categoria;importo"]
    for r in righe:
        euro, cent = divmod(r["importo"], 100)
        fuori.append(f"{r['data']:%d/%m/%Y};{r['categoria'] or 'da classificare'};{f'{euro:,}'.replace(',', '.')},{cent:02}")
    return "".join(x + "\r\n" for x in fuori)
