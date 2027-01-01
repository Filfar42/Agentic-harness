def telefono(testo):
    n = "".join(c for c in testo if c not in " .-")
    if n.startswith("00"):
        n = "+" + n[2:]
    return n if not n or n.startswith("+") else "+39" + n


def unisci(a, b):
    persone = {s["email"]: s for s in [*a, *b]}
    return sorted(({"nominativo": f"{s['nome']} {s['cognome']}", "email": s["email"],
                    "telefono": telefono(s["telefono"]).replace("+39", "+39 ")} for s in persone.values()),
                  key=lambda x: x["nominativo"])
