"""Da zero: prima i pezzi indivisibili, poi le righe."""
import string

BIANCHI = "\t\n\x0b\x0c\r "
LETTERA = set(string.ascii_letters + "_")
PAROLA = LETTERA | set(string.digits)
PUNTI = PAROLA | set("!\"'&.,?")


def _trattini(t, i):
    """Quanti trattini da ``i`` se sono almeno due seguiti da una parola, altrimenti 0."""
    j = i
    while j < len(t) and t[j] == "-":
        j += 1
    return j - i if j - i >= 2 and j < len(t) and t[j] in PAROLA else 0


def _spezza_qui(t, k):
    """Vero se dopo il trattino in ``k`` si puo' andare a capo."""
    prima = t[max(k - 3, 0):k]
    if not (len(prima) >= 2 and prima[-1] in LETTERA and prima[-2] in LETTERA
            or len(prima) == 3 and prima[-1] in LETTERA and prima[-2] == "-" and prima[-3] in LETTERA):
        return False
    dopo = t[k + 1:k + 4]
    return len(dopo) >= 2 and dopo[0] in LETTERA and (
        dopo[1] in LETTERA or (dopo[1] == "-" and len(dopo) == 3 and dopo[2] in LETTERA))


def _pezzi(t, trattini):
    fuori, i, n = [], 0, len(t)
    while i < n:
        j = i
        if t[i] in BIANCHI:
            while j < n and t[j] in BIANCHI:
                j += 1
        elif trattini and i and t[i - 1] in PUNTI and _trattini(t, i):
            j = i + _trattini(t, i)
        else:
            j = i + 1
            while j < n and t[j] not in BIANCHI:
                if trattini and t[j] == "-":
                    if _spezza_qui(t, j):
                        j += 1
                        break
                    if t[j - 1] in PUNTI and _trattini(t, j):
                        break
                j += 1
        fuori.append(t[i:j])
        i = j
    return fuori


def _fine_frase(p):
    if p[-1:] in ("'", '"') and p[-1:]:
        p = p[:-1]
    return len(p) > 1 and p[-1] in ".!?" and p[-2] in string.ascii_lowercase


def avvolgi(testo, width=70, initial_indent="", subsequent_indent="", expand_tabs=True, replace_whitespace=True,
            fix_sentence_endings=False, break_long_words=True, drop_whitespace=True, break_on_hyphens=True,
            tabsize=8, max_lines=None, placeholder=" [...]"):
    if expand_tabs:
        testo = testo.expandtabs(tabsize)
    if replace_whitespace:
        testo = "".join(" " if c in BIANCHI else c for c in testo)
    pezzi = _pezzi(testo, break_on_hyphens)
    if fix_sentence_endings:
        for i in range(1, len(pezzi)):
            if pezzi[i] == " " and _fine_frase(pezzi[i - 1]):
                pezzi[i] = "  "
    if width <= 0:
        raise ValueError("larghezza non valida")
    if max_lines is not None:
        rientro = subsequent_indent if max_lines > 1 else initial_indent
        if len(rientro) + len(placeholder.lstrip()) > width:
            raise ValueError("segnaposto troppo largo")
    righe, i = [], 0
    while i < len(pezzi):
        rientro = subsequent_indent if righe else initial_indent
        largo, riga, lungo = width - len(rientro), [], 0
        if drop_whitespace and righe and not pezzi[i].strip():
            i += 1
        while i < len(pezzi) and lungo + len(pezzi[i]) <= largo:
            riga.append(pezzi[i])
            lungo += len(pezzi[i])
            i += 1
        if i < len(pezzi) and len(pezzi[i]) > largo:
            p = pezzi[i]
            if break_long_words:
                taglio = largo - lungo if largo >= 1 else 1
                if break_on_hyphens and len(p) > taglio:
                    h = p.rfind("-", 0, max(taglio, 0))
                    if h > 0 and p[:h].strip("-"):
                        taglio = h + 1
                riga.append(p[:taglio])
                pezzi[i] = p[taglio:]
            elif not riga:
                riga.append(p)
                i += 1
            lungo = sum(map(len, riga))
        if drop_whitespace and riga and not riga[-1].strip():
            lungo -= len(riga.pop())
        if not riga:
            continue
        resto = pezzi[i:i + 2]
        finito = not resto or (drop_whitespace and len(resto) == 1 and not resto[0].strip())
        if max_lines is None or len(righe) + 1 < max_lines or (finito and lungo <= largo):
            righe.append(rientro + "".join(riga))
            continue
        while riga and not (riga[-1].strip() and lungo + len(placeholder) <= largo):
            lungo -= len(riga.pop())
        if riga:
            righe.append(rientro + "".join(riga) + placeholder)
        elif righe and len(righe[-1].rstrip()) + len(placeholder) <= width:
            righe[-1] = righe[-1].rstrip() + placeholder
        else:
            righe.append(rientro + placeholder.lstrip())
        break
    return righe


def accorcia(testo, larghezza, **opzioni):
    return "\n".join(avvolgi(" ".join(testo.split()), width=larghezza, max_lines=1, **opzioni))


def togli_margine(testo):
    righe = [r if r.strip(" \t") else "" for r in testo.split("\n")]
    margini = [r[:len(r) - len(r.lstrip(" \t"))] for r in righe if r]
    if not margini:
        return "\n".join(righe)
    a, b, n = min(margini), max(margini), 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return "\n".join(r[n:] for r in righe)


def rientra(testo, prefisso):
    return "".join(prefisso + r if r.strip() else r for r in testo.splitlines(True))
