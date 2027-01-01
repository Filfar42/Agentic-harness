def telefono(testo):
    n = "".join(c for c in testo if c not in " .-")
    if n.startswith("00"):
        n = "+" + n[2:]
    return n if not n or n.startswith("+") else "+39" + n


def unisci(a, b):
    persone = {}
    for s in sorted([*a, *b], key=lambda s: s["aggiornata"]):
        vecchia = persone.get(s["email"].lower(), {})
        persone[s["email"].lower()] = {k: v if v != "" else vecchia.get(k, "") for k, v in s.items()}
    fuori = []
    for email, s in persone.items():
        if not s["escluso"]:
            t = telefono(s["telefono"])
            fuori.append({"nominativo": f"{s['cognome']} {s['nome']}", "email": email, "telefono": t and f"{t[:3]} {t[3:]}"})
    return sorted(fuori, key=lambda x: x["nominativo"])
