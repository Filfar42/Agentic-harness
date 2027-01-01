def totali(righe):
    somme = {}
    for r in righe:
        somme[r["categoria"]] = somme.get(r["categoria"], 0) + r["importo"]
    return somme


def esporta(righe):
    return "\n".join(["data,categoria,importo", *(f"{r['data']},{r['categoria']},{r['importo'] / 100:.2f}" for r in righe)])
