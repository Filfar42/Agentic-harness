"""Le dodici immagini: sorgenti HTML, domande e risposte giuste.

Le risposte e i disegni nascono dagli stessi dati. I PNG in ``immagini/`` sono
quelli della prova, uguali per tutti; si rifanno con

    python scripts/prova_visione/disegni.py CARTELLA

che scrive i sorgenti HTML da fotografare a ``MISURE``.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

MISURE = (900, 600)
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def _svg(dentro: str, sfondo: str = "#fff") -> str:
    return (f"<!doctype html><meta charset=\"utf-8\"><style>body{{margin:0;background:{sfondo}}}text{{font-family:Arial,sans-serif}}</style>"
            f"<svg width=\"900\" height=\"600\" viewBox=\"0 0 900 600\">{dentro}</svg>")


def _t(x: float, y: float, testo: Any, misura: int = 15, ancora: str = "start", altro: str = "") -> str:
    return f"<text x=\"{x}\" y=\"{y}\" font-size=\"{misura}\" text-anchor=\"{ancora}\" {altro}>{testo}</text>"


def confronto() -> str:
    serie = {"Nord": ([22, 26, 24, 30, 35, 38, 41, 52, 58, 61, 57, 60], "#1f4e79", ""),
             "Sud": ([48, 45, 49, 47, 44, 46, 45, 43, 40, 42, 39, 41], "#a32626", "8 5"),
             "Est": ([35, 40, 52, 60, 70, 63, 55, 49, 33, 28, 30, 26], "#1e6b45", "2 4")}
    def x(i: int) -> float:
        return 80 + i * 65
    def y(v: float) -> float:
        return 520 - v * 5.6
    s = _t(80, 40, "Consegne per zona, 2026", 20)
    for v in range(0, 81, 10):
        s += f"<path d=\"M70 {y(v)}H810\" stroke=\"#ddd\"/>" + _t(60, y(v) + 5, v, 13, "end")
    s += "".join(_t(x(i), 545, m, 13, "middle") for i, m in enumerate(MESI))
    for k, (nome, (valori, colore, tratto)) in enumerate(serie.items()):
        s += f"<polyline fill=\"none\" stroke=\"{colore}\" stroke-width=\"3\" stroke-dasharray=\"{tratto}\" points=\"{' '.join(f'{x(i)},{y(v)}' for i, v in enumerate(valori))}\"/>"
        s += f"<path d=\"M{300 + k * 150} 580h40\" stroke=\"{colore}\" stroke-width=\"3\" stroke-dasharray=\"{tratto}\"/>" + _t(348 + k * 150, 585, nome)
    return _svg(s)


POSTI = {"A": "1101110111", "B": "1111011111", "C": "1011111101", "D": "1101101101", "E": "1111111111", "F": "0000000000",
         "G": "1110111011", "H": "1111111011"}


def posti() -> str:
    s = _t(450, 45, "PALCO", 18, "middle") + "<rect x=\"200\" y=\"55\" width=\"500\" height=\"10\" fill=\"#444\"/>"
    for r, (fila, stato) in enumerate(POSTI.items()):
        s += _t(150, 118 + r * 52, fila, 18)
        for c, occupato in enumerate(stato):
            s += f"<rect x=\"{195 + c * 52}\" y=\"{95 + r * 52}\" width=\"36\" height=\"34\" rx=\"6\" fill=\"{'#37474f' if occupato == '1' else '#a5d6a7'}\" stroke=\"#333\"/>"
    return _svg(s + "<rect x=\"250\" y=\"545\" width=\"24\" height=\"22\" fill=\"#37474f\"/>" + _t(284, 562, "occupato")
                + "<rect x=\"450\" y=\"545\" width=\"24\" height=\"22\" fill=\"#a5d6a7\"/>" + _t(484, 562, "libero"))


def gantt() -> str:
    attivita = [("Scavi", 1, 3), ("Fondazioni", 2, 4), ("Struttura", 4, 8), ("Impianti", 6, 10), ("Serramenti", 7, 9), ("Finiture", 8, 12), ("Collaudo", 10, 11)]
    s = _t(40, 40, "Programma dei lavori", 20)
    for w in range(1, 13):
        s += f"<path d=\"M{180 + (w - 1) * 56} 70V520\" stroke=\"#ddd\"/>" + _t(208 + (w - 1) * 56, 88, f"S{w}", 13, "middle")
    for i, (nome, da, a) in enumerate(attivita):
        s += _t(40, 132 + i * 58, nome, 16) + (f"<rect x=\"{180 + (da - 1) * 56}\" y=\"{108 + i * 58}\" width=\"{(a - da + 1) * 56}\" height=\"36\" rx=\"5\" fill=\"#5b8db8\"/>")
    return _svg(s + "<path d=\"M852 70V520\" stroke=\"#ddd\"/>")


def manometri() -> str:
    s = _t(450, 40, "Pressione delle linee (bar)", 20, "middle")
    for i, (nome, v) in enumerate([("A", 3.5), ("B", 6), ("C", 9), ("D", 1.5)]):
        cx, cy = 240 + (i % 2) * 420, 190 + (i // 2) * 260
        def p(valore: float, raggio: float, cx: int = cx, cy: int = cy) -> tuple[float, float]:
            a = math.radians(225 - valore * 27)
            return cx + raggio * math.cos(a), cy - raggio * math.sin(a)
        (x1, y1), (x2, y2) = p(8, 92), p(10, 92)
        s += f"<circle cx=\"{cx}\" cy=\"{cy}\" r=\"105\" fill=\"#fafafa\" stroke=\"#333\" stroke-width=\"3\"/><path d=\"M{x1} {y1}A92 92 0 0 1 {x2} {y2}\" stroke=\"#d32f2f\" stroke-width=\"10\" fill=\"none\"/>"
        for k in range(11):
            (a, b), (c, d), (e, f) = p(k, 95), p(k, 82), p(k, 66)
            s += f"<path d=\"M{a} {b}L{c} {d}\" stroke=\"#333\" stroke-width=\"2\"/>" + _t(round(e, 1), round(f + 5, 1), k, 14, "middle")
        nx, ny = p(v, 76)
        s += f"<path d=\"M{cx} {cy}L{nx} {ny}\" stroke=\"#111\" stroke-width=\"4\"/><circle cx=\"{cx}\" cy=\"{cy}\" r=\"7\"/>" + _t(cx, cy + 75, nome, 24, "middle", "font-weight=\"bold\"")
    return _svg(s)


def etichetta() -> str:
    return ("<!doctype html><meta charset=\"utf-8\"><style>body{margin:0;background:linear-gradient(120deg,#8a7a66,#c9b99f);height:600px}div{position:absolute;left:170px;top:120px;width:520px;"
            "padding:24px 30px;background:#f7f4ea;transform:rotate(-11deg) skewX(3deg);filter:blur(.7px);font:19px monospace;box-shadow:4px 8px 18px #0006}b{font-size:25px}td{padding:4px 22px 4px 0}</style>"
            "<div><b>SIGILLANTE NEUTRO MS-40</b><br>Colore: grigio antracite<hr><table><tr><td>LOTTO<td>L7A-2286<tr><td>PRODOTTO<td>09/2026<tr><td>SCADENZA<td>03/2028<tr><td>PESO NETTO<td>290 ml / 435 g"
            "<tr><td>CONSERVARE<td>fra +5 e +25 gradi</table><hr>COD. 8 004211 730592</div>")


def pianta() -> str:
    stanze = [("Ingresso", 60, 60, 160, 180), ("Cucina", 220, 60, 220, 180), ("Bagno", 440, 60, 150, 180), ("Camera", 590, 60, 250, 180),
              ("Soggiorno", 60, 320, 360, 220), ("Ripostiglio", 420, 320, 130, 220), ("Studio", 550, 320, 290, 220)]
    s = "<rect x=\"60\" y=\"60\" width=\"780\" height=\"480\" fill=\"#fdfdfb\" stroke=\"#222\" stroke-width=\"8\"/>" + _t(450, 287, "Corridoio", 16, "middle")
    for nome, x, y, w, h in stanze:
        s += f"<rect x=\"{x}\" y=\"{y}\" width=\"{w}\" height=\"{h}\" fill=\"none\" stroke=\"#222\" stroke-width=\"5\"/>" + _t(x + w / 2, y + h / 2, nome, 16, "middle")
    # Le porte: un vuoto nel muro e l'arco dell'anta. Il ripostiglio si apre sullo studio.
    for x, y in [(110, 240), (300, 240), (490, 240), (690, 240), (200, 320), (660, 320)]:
        giu = 1 if y == 320 else -1
        s += f"<path d=\"M{x} {y}h46\" stroke=\"#fdfdfb\" stroke-width=\"8\"/><path d=\"M{x} {y}v{46 * giu}A46 46 0 0 {0 if giu == 1 else 1} {x + 46} {y}\" stroke=\"#777\" stroke-width=\"1.5\" fill=\"none\"/>"
    return _svg(s + "<path d=\"M550 440v46\" stroke=\"#fdfdfb\" stroke-width=\"8\"/><path d=\"M550 440h46A46 46 0 0 1 550 486\" stroke=\"#777\" stroke-width=\"1.5\" fill=\"none\"/>")


ARTICOLI = [("Casco da cantiere", 24, "11,90"), ("Guanti antitaglio", 60, "4,35"), ("Imbracatura", 8, "74,50"), ("Cordino 2 m", 8, "31,20"),
            ("Scarpe S3", 15, "58,00"), ("Gilet alta visibilita", 40, "6,15"), ("Occhiali", 35, "3,80")]


def fattura() -> str:
    righe = "".join(f"<tr><td>{i + 1}<td>{a}<td class=n>{q}<td class=n>{p}<td class=n>{q * float(p.replace(',', '.')):.2f}" for i, (a, q, p) in enumerate(ARTICOLI))
    return ("<!doctype html><meta charset=\"utf-8\"><style>body{margin:0;padding:34px 50px;font:16px Georgia,serif;width:800px;height:532px;background:#fffdf7}table{width:100%;border-collapse:collapse;margin-top:22px}"
            "td,th{padding:9px;border-bottom:1px solid #bbb;text-align:left}.n{text-align:right}</style><b style=\"font-size:24px\">Sicurlavoro Srl</b><span style=\"float:right\">Fattura 1187/2026<br>21 novembre 2026</span>"
            f"<p>Cliente: Cantieri Lario, Lecco</p><table><tr><th>N.<th>Articolo<th class=n>Quantita'<th class=n>Prezzo<th class=n>Totale{righe}</table>")


CAPI = {"Ferri": "Monti", "Gatti": "Monti", "Longo": "Monti", "Villa": "Ferri", "Marini": "Ferri", "Costa": "Gatti", "Rizzi": "Longo", "Testa": "Longo", "Fontana": "Longo"}


def organigramma() -> str:
    dove = {"Monti": (450, 70), "Ferri": (170, 240), "Gatti": (430, 240), "Longo": (700, 240), "Villa": (90, 420), "Marini": (250, 420), "Costa": (430, 420),
            "Rizzi": (580, 420), "Testa": (700, 420), "Fontana": (820, 420)}
    s = ""
    for chi, capo in CAPI.items():
        (x, y), (cx, cy) = dove[chi], dove[capo]
        s += f"<path d=\"M{cx} {cy + 30}V{(cy + y) / 2}H{x}V{y - 30}\" fill=\"none\" stroke=\"#555\" stroke-width=\"2\"/>"
    for nome, (x, y) in dove.items():
        s += f"<rect x=\"{x - 55}\" y=\"{y - 30}\" width=\"110\" height=\"60\" rx=\"8\" fill=\"#e7eef6\" stroke=\"#1f4e79\"/>" + _t(x, y + 6, nome, 17, "middle")
    return _svg(s)


BARRE = {"Officina": 184, "Magazzino": 127, "Ufficio tecnico": 96, "Trasporti": 211, "Cantiere nord": 342, "Cantiere sud": 298, "Amministrazione": 73}


def barre() -> str:
    s = _t(40, 42, "Ore di formazione per reparto", 20)
    for i, (nome, v) in enumerate(BARRE.items()):
        y = 80 + i * 70
        s += _t(190, y + 26, nome, 16, "end") + f"<rect x=\"205\" y=\"{y}\" width=\"{v * 1.7}\" height=\"40\" fill=\"#6a9a78\"/>" + _t(215 + v * 1.7, y + 26, v, 16)
    return _svg(s)


ORARIO = {"lunedi": ["Saldatura", "Disegno", "Sicurezza", "Pausa", "Officina"], "martedi": ["Inglese", "Officina", "Officina", "Pausa", "Disegno"],
          "mercoledi": ["Sicurezza", "Impianti", "Saldatura", "Pausa", "Inglese"], "giovedi": ["Disegno", "Impianti", "Officina", "Pausa", "Saldatura"],
          "venerdi": ["Officina", "Sicurezza", "Inglese", "Pausa", "Impianti"]}


def orario() -> str:
    colori = {"Saldatura": "#f8d3c5", "Disegno": "#cfe0f3", "Sicurezza": "#fbe9c6", "Pausa": "#eeeeee", "Officina": "#d3ecd9", "Inglese": "#e4d9f2", "Impianti": "#f6d4e4"}
    s = ""
    for c, (giorno, materie) in enumerate(ORARIO.items()):
        s += _t(190 + c * 145, 50, giorno.capitalize(), 17, "middle")
        for r, m in enumerate(materie):
            s += f"<rect x=\"{122 + c * 145}\" y=\"{70 + r * 100}\" width=\"137\" height=\"92\" rx=\"6\" fill=\"{colori[m]}\"/>" + _t(190 + c * 145, 122 + r * 100, m, 16, "middle")
    return _svg(s + "".join(_t(100, 122 + r * 100, f"{8 + r}:00", 15, "end") for r in range(5)))


def modulo() -> str:
    campi = [("Ragione sociale", True), ("Partita IVA", True), ("Codice SDI", False), ("Telefono", False), ("PEC", True), ("Referente", False)]
    scelte = [("Preventivo", True), ("Sopralluogo", False), ("Noleggio", True), ("Assistenza", False)]
    s = _t(60, 50, "Richiesta di contatto", 24)
    for i, (nome, serve) in enumerate(campi):
        x, y = 60 + (i % 2) * 400, 95 + (i // 2) * 95
        s += _t(x, y, nome + (" <tspan fill=\"#d32f2f\">*</tspan>" if serve else ""), 16) + f"<rect x=\"{x}\" y=\"{y + 10}\" width=\"360\" height=\"40\" rx=\"5\" fill=\"#fff\" stroke=\"#999\"/>"
    s += _t(60, 400, "Mi interessa", 16)
    for i, (nome, si) in enumerate(scelte):
        x = 60 + i * 200
        s += f"<rect x=\"{x}\" y=\"420\" width=\"24\" height=\"24\" rx=\"4\" fill=\"{'#1f4e79' if si else '#fff'}\" stroke=\"#1f4e79\" stroke-width=\"2\"/>"
        s += (f"<path d=\"M{x + 5} 432l5 6l9 -12\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\"/>" if si else "") + _t(x + 34, 438, nome, 16)
    return _svg(s + "<rect x=\"60\" y=\"490\" width=\"160\" height=\"46\" rx=\"6\" fill=\"#1f4e79\"/>" + _t(140, 519, "Invia", 17, "middle", "fill=\"#fff\"") + _t(700, 560, "* obbligatorio", 13), "#f5f6f8")


PIEDINI = {"1": "GND", "2": "TX", "3": "RX", "4": "RTS", "5": "CTS", "6": "RESET", "7": "VCC", "8": "SCL", "9": "SDA", "10": "INT", "11": "BOOT", "12": "AIN"}


def connettore() -> str:
    s = "<rect x=\"300\" y=\"60\" width=\"300\" height=\"480\" rx=\"14\" fill=\"#26323a\"/><circle cx=\"330\" cy=\"90\" r=\"8\" fill=\"#fff\"/>" + _t(450, 305, "CN-12", 26, "middle", "fill=\"#fff\"")
    for n, nome in PIEDINI.items():
        k = int(n)
        sinistra, riga = k <= 6, k - 1 if k <= 6 else 12 - k
        y = 130 + riga * 68
        s += f"<rect x=\"{260 if sinistra else 600}\" y=\"{y - 12}\" width=\"40\" height=\"24\" fill=\"#c9a24a\"/>"
        s += _t(325 if sinistra else 575, y + 6, n, 16, "start" if sinistra else "end", "fill=\"#fff\"") + _t(240 if sinistra else 660, y + 6, nome, 18, "end" if sinistra else "start")
    return _svg(s)


# La domanda, e cosa deve esserci nella risposta.
DOMANDE: dict[str, tuple[str, list[str]]] = {
    "confronto": ("In quale mese la zona Nord supera per la prima volta la zona Sud, e qual e' il valore massimo raggiunto dalla zona Est?", [r"\bago(sto)?\b", r"\b70\b"]),
    "posti": ("Quale fila e' tutta libera, e quanti posti liberi ci sono nella fila D?", [r"(?-i:\bF\b)", r"\b(3|tre)\b"]),
    "gantt": ("Quale attivita' finisce per ultima, e quante settimane dura Impianti?", [r"\bfiniture\b", r"\b(5|cinque)\b"]),
    "manometri": ("Quale linea e' nella zona rossa, e quanti bar segna la linea B?", [r"(?-i:\bC\b(?!'))", r"\b(6|sei)([.,]0)?\b"]),
    "etichetta": ("Qual e' il numero di lotto, e quando scade il prodotto?", [r"L7A-2286", r"(03/2028|marzo 2028)"]),
    "pianta": ("Quale stanza non ha una porta sul corridoio, e in quale stanza si apre la sua porta?", [r"\bripostiglio\b", r"\bstudio\b"]),
}
# Cosa scrivere in un file JSON, e il contenuto giusto.
TRASCRIZIONI: dict[str, tuple[str, Any]] = {
    "fattura": ("un elenco di oggetti con articolo, quantita (numero) e prezzo (numero), uno per riga della fattura",
                [{"articolo": a, "quantita": q, "prezzo": float(p.replace(",", "."))} for a, q, p in ARTICOLI]),
    "organigramma": ("un oggetto che a ogni persona associa il suo capo diretto; chi non ha un capo non va messo", CAPI),
    "barre": ("un oggetto che a ogni reparto associa il suo numero di ore", BARRE),
    "orario": ("un oggetto che a ogni giorno, in minuscolo e senza accento, associa l'elenco delle cinque voci in ordine di ora, pausa compresa", ORARIO),
    "modulo": ("un oggetto con \"obbligatori\", l'elenco dei nomi dei campi obbligatori senza asterisco, e \"spuntati\", l'elenco delle caselle spuntate",
               {"obbligatori": ["Ragione sociale", "Partita IVA", "PEC"], "spuntati": ["Preventivo", "Noleggio"]}),
    "connettore": ("un oggetto che a ogni numero di piedino, come testo, associa il nome del segnale", PIEDINI),
}
DISEGNI = {f.__name__: f for f in (confronto, posti, gantt, manometri, etichetta, pianta, fattura, organigramma, barre, orario, modulo, connettore)}


if __name__ == "__main__":
    for nome, disegna in DISEGNI.items():
        (Path(sys.argv[1]) / f"{nome}.html").write_text(disegna(), encoding="utf-8")
