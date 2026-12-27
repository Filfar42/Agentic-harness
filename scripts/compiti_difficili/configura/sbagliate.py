SBAGLIATE = [
    ("chiavi con le maiuscole", "alternativa", "chiave = coppia[0].lower()", "chiave = coppia[0]"),
    ("il primo divisore e' sempre =", "alternativa", "i, _, d = min(posti)", "i, _, d = min(posti, key=lambda p: p[1])"),
    ("il commento interrompe il valore come una riga vuota", "alternativa", "elif not commento and qui", "elif qui"),
    ("commento in riga anche senza spazio prima", "alternativa", "(i == 0 or riga[i - 1].isspace())", "True"),
    ("sezione comune fra le altre", "alternativa", "elif nome == self.comune:", "elif False:"),
    ("doppioni accettati", "alternativa", "if self.severo and (sezione, chiave) in viste:", "if False:"),
    ("empty_lines_in_values ignorato", "alternativa", "if not self.vuote:", "if False:"),
    ("profondita' senza limite", "alternativa", "if livello > 10:", "if livello > 200:"),
    ("richiami di un'altra sezione risolti in questa", "alternativa", "self.risolvi(valore, dove, livello + 1)", "self.risolvi(valore, mappa, livello + 1)"),
    ("nome della sezione fino alla prima parentesi", "alternativa", "utile.rfind(\"]\")", "utile.find(\"]\")"),
    ("continuazione anche con lo stesso rientro", "alternativa", "spazi > rientro", "spazi >= rientro > 0"),
]
