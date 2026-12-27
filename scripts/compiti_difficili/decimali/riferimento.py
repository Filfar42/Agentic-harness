import decimal

METODI = {"somma": "add", "sottrai": "subtract", "moltiplica": "multiply", "dividi": "divide", "quoziente": "divide_int", "resto": "remainder",
          "quantizza": "quantize", "confronta": "compare", "radice": "sqrt", "normalizza": "normalize", "arrotonda": "plus"}


def calcola(operazione, *operandi, precisione=28, arrotondamento="ROUND_HALF_EVEN"):
    contesto = decimal.Context(prec=precisione, rounding=arrotondamento)
    try:
        return str(getattr(contesto, METODI[operazione])(*map(decimal.Decimal, operandi)))
    except decimal.DecimalException as e:
        raise ValueError(type(e).__name__) from None
