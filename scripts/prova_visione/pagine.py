"""Dodici pagine di un gestionale, lunghe, ognuna con un difetto che si vede.

Ogni pagina nasce giusta; ``DIFETTI`` cambia una riga dello stile, dello script o
del corpo. Il difetto non e' mai "scritto" li' dove si vede: viene da come due
regole lontane si combinano. ``giusta(nome)`` e' la pagina prima del difetto, e da
li' si ricavano i testi che si devono poter leggere.
"""

from __future__ import annotations

import random

LARGA, ALTA = 1280, 800

BASE = """
:root { --carta: #ffffff; --fondo: #eef1f4; --testo: #22303c; --tenue: #5b6b79; --linea: #d5dce2; --blu: #1f4e79;
  --blu-chiaro: #dbe8f4; --verde: #1e6b45; --verde-chiaro: #d9efe2; --ambra: #8a5300; --ambra-chiaro: #fbe9c6;
  --rosso: #a32626; --rosso-chiaro: #f8dcdc; --barra: 220px; --testata: 64px; --passo: 8px; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font: 14px/1.45 Arial, Helvetica, sans-serif; color: var(--testo); background: var(--fondo); }
h1, h2, h3, p { margin: 0; }
a { color: inherit; text-decoration: none; }
button { font: inherit; cursor: pointer; }
.testata { position: fixed; top: 0; left: 0; right: 0; height: var(--testata); background: var(--blu); color: var(--carta);
  display: flex; align-items: center; gap: 24px; padding: 0 24px; z-index: 20; }
.testata .marchio { font-size: 18px; font-weight: bold; }
.testata .cerca { margin-left: auto; width: 260px; height: 34px; border: 0; border-radius: 17px; padding: 0 14px; }
.testata .utente { font-size: 13px; }
.laterale { position: fixed; top: var(--testata); bottom: 0; left: 0; width: var(--barra); background: #16324c; color: #e8eef4;
  padding: 16px 0; overflow: hidden; z-index: 10; }
.laterale a { display: block; padding: 9px 24px; }
.laterale a.attivo { background: #24527a; font-weight: bold; }
.laterale .gruppo { padding: 16px 24px 4px; font-size: 11px; text-transform: uppercase; color: #a9c0d5; }
.corpo { margin-left: var(--barra); padding: calc(var(--testata) + 24px) 32px 48px; min-height: 100vh; position: relative; }
.titolo { display: flex; align-items: center; gap: 16px; margin-bottom: 20px; }
.titolo h1 { font-size: 24px; }
.titolo .sotto { color: var(--tenue); }
.azioni { margin-left: auto; display: flex; gap: 8px; }
.pulsante { padding: 8px 16px; border-radius: 6px; border: 1px solid var(--blu); background: var(--carta); color: var(--blu); }
.pulsante.primo { background: var(--blu); color: var(--carta); }
.scheda { background: var(--carta); border: 1px solid var(--linea); border-radius: 8px; padding: 20px; margin-bottom: 20px; }
.scheda > h2 { font-size: 16px; margin-bottom: 12px; }
.griglia { display: grid; gap: 16px; }
.griglia.tre { grid-template-columns: repeat(3, 1fr); }
.griglia.cinque { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.kpi { background: var(--carta); border: 1px solid var(--linea); border-radius: 8px; padding: 16px; overflow: hidden; }
.kpi .nome { color: var(--tenue); font-size: 12px; }
.kpi .valore { font-size: 20px; font-weight: bold; white-space: nowrap; }
.kpi .nota { font-size: 12px; color: var(--verde); }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 8px 10px; text-align: left; border-bottom: 1px solid var(--linea); }
thead th { font-size: 12px; color: var(--tenue); background: #f6f8fa; }
tbody tr:nth-child(even) { background: #fafbfc; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.stato { display: inline-block; padding: 2px 10px; border-radius: 10px; font-size: 12px; }
.stato.fatto { background: var(--verde-chiaro); color: var(--verde); }
.stato.attesa { background: var(--ambra-chiaro); color: var(--ambra); }
.stato.fermo { background: var(--rosso-chiaro); color: var(--rosso); }
.avviso { border-left: 4px solid var(--ambra); background: var(--ambra-chiaro); padding: 12px 16px; margin-bottom: 20px; }
.piede { color: var(--tenue); font-size: 12px; }
.elenco { list-style: none; margin: 0; padding: 0; }
.elenco li { padding: 8px 0; border-bottom: 1px solid var(--linea); display: flex; gap: 12px; }
.elenco li span:last-child { margin-left: auto; }
.filtri { display: flex; gap: 8px; margin-bottom: 12px; }
.filtri span { border: 1px solid var(--linea); border-radius: 14px; padding: 4px 12px; background: var(--carta); }
.scheda .piede { margin-top: 12px; }
@media (max-width: 900px) { .laterale { display: none; } .corpo { margin-left: 0; } .griglia.tre { grid-template-columns: 1fr; } }
@media print { .testata, .laterale { display: none; } .corpo { margin: 0; padding: 0; } }
"""

CLIENTI = ["Edilnova Srl", "Officine Riva", "Bianchi Impianti", "Cantieri Lario", "Serramenti Galli", "Tecnoscavi",
           "Fratelli Conti", "Ponteggi Sala", "Asfalti Brianza", "Carpenteria Greco", "Nuova Domus", "Gru e Servizi",
           "Impresa Molteni", "Valsecchi Scavi", "Idraulica Redaelli", "Coperture Brambilla"]
MENU = [("", ["Cruscotto", "Ordini", "Clienti", "Magazzino"]), ("Cantiere", ["Attivita'", "Squadre", "Mezzi", "Turni"]),
        ("Ufficio", ["Fatture", "Scadenze", "Documenti", "Rapporti"])]


def _euro(n: float) -> str:
    return f"{n:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def _righe(seme: int, quante: int) -> str:
    caso = random.Random(seme)
    stati = [("fatto", "Consegnato"), ("attesa", "In attesa"), ("fermo", "Sospeso")]
    righe = []
    for i in range(quante):
        classe, nome = stati[caso.choice([0, 0, 1, 1, 2])]
        righe.append(f"<tr><td>{2026000 + seme * 100 + i}</td><td>{caso.choice(CLIENTI)}</td>"
                     f"<td>{caso.randint(1, 28):02}/{caso.randint(1, 12):02}/2026</td>"
                     f"<td><span class=\"stato {classe}\">{nome}</span></td>"
                     f"<td class=\"num\">{_euro(caso.randint(20000, 900000) / 100)}</td></tr>")
    return "\n".join(righe)


def _tabella(seme: int, quante: int = 12, coda: str = "") -> str:
    return ("<table class=\"dati\"><thead><tr><th>Numero</th><th>Cliente</th><th>Data</th><th>Stato</th>"
            f"<th class=\"num\">Importo</th></tr></thead><tbody>\n{_righe(seme, quante)}\n{coda}</tbody></table>")


def _pagina(titolo: str, attivo: str, stile: str, corpo: str, script: str = "") -> str:
    menu = "".join((f"<div class=\"gruppo\">{g}</div>" if g else "") + "".join(
        f"<a href=\"#\"{' class=\"attivo\"' if v == attivo else ''}>{v}</a>" for v in voci) for g, voci in MENU)
    return (f"<!doctype html>\n<html lang=\"it\"><head><meta charset=\"utf-8\"><title>{titolo}</title>\n<style>{BASE}\n"
            f"/* {titolo} */\n{stile.strip()}\n</style></head>\n<body>\n<header class=\"testata\"><span class=\"marchio\">"
            f"Gestione cantieri</span><input class=\"cerca\" placeholder=\"Cerca\"><span class=\"utente\">R. Monti</span></header>\n"
            f"<nav class=\"laterale\">{menu}</nav>\n<main class=\"corpo\">\n{corpo.strip()}\n</main>\n"
            + (f"<script>\n{script.strip()}\n</script>\n" if script else "") + "</body></html>\n")


def _testa(titolo: str, sotto: str, azioni: str = "") -> str:
    return (f"<div class=\"titolo\"><h1 id=\"t1\">{titolo}</h1><span class=\"sotto\" id=\"t2\">{sotto}</span>"
            f"<div class=\"azioni\">{azioni}</div></div>\n")


PAGINE: dict[str, str] = {
    "ordini": _pagina("Ordini", "Ordini", """
.tema-chiaro { --ombra: 0 1px 3px #0002; }
.tema-chiaro .scheda { box-shadow: var(--ombra); }
.filtri .scelto { background: var(--blu-chiaro); color: var(--blu); border-color: var(--blu); }
.legenda { display: flex; gap: 20px; margin-top: 14px; }
""", "<div class=\"tema-chiaro\">" + _testa("Ordini", "12 aperti", "<button class=\"pulsante\">Esporta</button><button class=\"pulsante primo\">Nuovo ordine</button>")
        + "<div class=\"filtri\"><span class=\"scelto\" id=\"f1\">Tutti</span><span>Questo mese</span><span>In ritardo</span></div><div class=\"scheda\">"
        + _tabella(3) + "<div class=\"legenda\"><span class=\"stato fatto\" id=\"l1\">Consegnato</span><span class=\"stato attesa\" id=\"l2\">In attesa di conferma</span>"
        "<span class=\"stato fermo\" id=\"l3\">Sospeso</span></div></div></div>"),

    "cruscotto": _pagina("Cruscotto", "Cruscotto", """
.riepilogo { margin-bottom: 20px; }
.riepilogo .kpi { padding: 14px; }
.riepilogo .valore { font-size: 20px; letter-spacing: 0; }
.ultimi .scheda { min-height: 120px; }
""", _testa("Cruscotto", "Dati al 30 novembre 2026") + "<section class=\"griglia cinque riepilogo\">"
        + "".join(f"<div class=\"kpi\"><div class=\"nome\" id=\"n{i}\">{n}</div><div class=\"valore\" id=\"v{i}\">{v}</div><div class=\"nota\">{x}</div></div>"
                  for i, (n, v, x) in enumerate([("Ordini aperti", "148", "+12 sul mese"), ("Cantieri attivi", "23", "+2 sul mese"), ("Fatturato", "1.284.650,40 €", "+4,1%"),
                                                 ("Da incassare", "312.904,75 €", "-1,8%"), ("Ore lavorate", "9.412", "+310")]))
        + "</section><section class=\"griglia tre ultimi\">" + "".join(
            f"<div class=\"scheda\"><h2>{t}</h2><ul class=\"elenco\">" + "".join(f"<li><span>{c}</span><span>{k + 3}</span></li>" for k, c in enumerate(CLIENTI[j * 4:j * 4 + 4])) + "</ul></div>"
            for j, t in enumerate(["Nuovi clienti", "Solleciti", "In consegna"])) + "</section><div class=\"scheda\"><h2>Ultimi ordini</h2>" + _tabella(5, 6) + "</div>"),

    "fatture": _pagina("Fatture", "Fatture", """
.contenitore { max-width: 980px; }
.barra-stato { display: flex; gap: 24px; color: var(--tenue); margin-bottom: 16px; }
@media (min-width: 1200px) { .corpo { padding-left: 40px; padding-right: 40px; } .contenitore { max-width: none; } }
@media (min-width: 1600px) { .corpo { padding-left: 80px; padding-right: 80px; } }
""", "<div class=\"contenitore\">" + _testa("Fatture emesse", "Novembre 2026", "<button class=\"pulsante primo\" id=\"b1\">Nuova fattura</button>")
        + "<div class=\"barra-stato\"><span id=\"s1\">31 emesse</span><span id=\"s2\">4 scadute</span></div><div class=\"scheda\">" + _tabella(7, 14) + "</div></div>"),

    "clienti": _pagina("Clienti", "Clienti", """
.cartellini { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }
.cartellino { position: relative; background: var(--carta); border: 1px solid var(--linea); border-radius: 8px; padding: 18px; min-height: 150px; }
.cartellino h3 { font-size: 15px; margin-bottom: 6px; }
.cartellino .dati { color: var(--tenue); font-size: 13px; }
.cartellino:hover { border-color: var(--blu); }
.menu-azioni { position: absolute; right: 12px; top: 120px; width: 190px; background: var(--carta); border: 1px solid var(--linea);
  border-radius: 6px; box-shadow: 0 6px 18px #0003; z-index: 5; }
.menu-azioni a { display: block; padding: 9px 14px; }
.aperto { z-index: 2; }
""", _testa("Clienti", "16 anagrafiche") + "<section class=\"cartellini\">" + "".join(
            f"<article class=\"cartellino{' aperto' if i == 1 else ''}\"><h3 id=\"c{i}\">{c}</h3><p class=\"dati\">Referente n. {i + 1}<br>{3 + i * 2 % 7} cantieri</p>"
            + ("<div class=\"menu-azioni\"><a href=\"#\" id=\"m1\">Apri la scheda</a><a href=\"#\" id=\"m2\">Nuovo preventivo</a><a href=\"#\" id=\"m3\">Invia sollecito</a></div>" if i == 1 else "")
            + "</article>" for i, c in enumerate(CLIENTI[:4])) + "".join(
            f"<article class=\"cartellino\"><h3>{c}</h3><p class=\"dati\">Referente n. {i + 5}<br>{2 + i} cantieri</p></article>" for i, c in enumerate(CLIENTI[4:12])) + "</section>"),

    "rapporti": _pagina("Rapporti", "Rapporti", """
.grafico svg { display: block; background: #f9fafb; }
.grafico text { font: 12px Arial, sans-serif; fill: var(--testo); }
.grafico .legenda text { font-size: 12px; }
""", _testa("Rapporto delle ore", "Per settimana") + "<div class=\"scheda grafico\"><h2>Ore lavorate e previste</h2><svg id=\"g\" width=\"900\" height=\"360\"></svg></div><div class=\"scheda\">"
        + _tabella(9, 8) + "</div>", """
const ore = [212, 248, 231, 305, 342, 398, 410, 467];
const previste = [220, 230, 240, 280, 320, 360, 400, 430];
const svg = document.getElementById('g');
const M = { alto: 30, basso: 40, sinistra: 50, destra: 30 };
const larghezza = 900 - M.sinistra - M.destra, altezza = 360 - M.alto - M.basso;
const massimo = 500;
const px = (i) => M.sinistra + (i + 0.5) * larghezza / ore.length;
const py = (v) => M.alto + altezza - v / massimo * altezza;
const aggiungi = (testo) => { svg.innerHTML += testo; };
for (let v = 0; v <= 500; v += 100) {
  aggiungi(`<line x1="${M.sinistra}" x2="${900 - M.destra}" y1="${py(v)}" y2="${py(v)}" stroke="#d5dce2"/>`
    + `<text x="${M.sinistra - 8}" y="${py(v) + 4}" text-anchor="end">${v}</text>`);
}
aggiungi(`<polyline fill="none" stroke="#9aa7b3" stroke-dasharray="5 4" points="${previste.map((v, i) => `${px(i)},${py(v)}`).join(' ')}"/>`);
aggiungi(`<polyline fill="none" stroke="#1f4e79" stroke-width="2" points="${ore.map((v, i) => `${px(i)},${py(v)}`).join(' ')}"/>`);
ore.forEach((v, i) => aggiungi(`<circle cx="${px(i)}" cy="${py(v)}" r="4" fill="#1f4e79"/>`
  + `<text id="o${i}" x="${px(i)}" y="${py(v) - 12}" text-anchor="middle">${v}</text>`
  + `<text x="${px(i)}" y="345" text-anchor="middle">Sett. ${40 + i}</text>`));
const riquadro = { x: M.sinistra + 20, y: 34, larghezza: 170, altezza: 52 };
aggiungi(`<g class="legenda"><rect x="${riquadro.x}" y="${riquadro.y}" width="${riquadro.larghezza}" height="${riquadro.altezza}" fill="#fff" stroke="#d5dce2"/>`
  + `<text id="k1" x="${riquadro.x + 40}" y="${riquadro.y + 21}">Ore lavorate</text><text id="k2" x="${riquadro.x + 40}" y="${riquadro.y + 41}">Ore previste</text></g>`);
"""),

    "squadre": _pagina("Squadre", "Squadre", """
.competenze th.ruota { vertical-align: bottom; padding: 8px 4px; text-align: center; }
.competenze th.ruota span { display: inline-block; writing-mode: vertical-rl; transform: rotate(180deg); white-space: nowrap; }
.competenze td { text-align: center; }
.competenze td:first-child { text-align: left; }
.competenze thead th { overflow: hidden; }
.compatta th, .compatta td { padding-top: 5px; padding-bottom: 5px; }
.compatta .ruota span { max-height: none; overflow: hidden; }
""", _testa("Squadre", "Competenze e abilitazioni") + "<div class=\"scheda\"><table class=\"competenze compatta\"><thead><tr><th>Operatore</th>"
        + "".join(f"<th class=\"ruota\"><span id=\"r{i}\">{x}</span></th>" for i, x in enumerate(
            ["Gru a torre", "Piattaforme elevabili", "Escavatori", "Ponteggi", "Spazi confinati", "Primo soccorso", "Antincendio", "Lavori in quota"]))
        + "</tr></thead><tbody>" + "".join(f"<tr><td>{n}</td>" + "".join(f"<td>{'si' if (i * 7 + k * 3) % 4 else '-'}</td>" for k in range(8)) + "</tr>" for i, n in enumerate(
            ["Bianchi Luca", "Riva Marco", "Sala Irene", "Conti Paolo", "Greco Anna", "Galli Pietro", "Molteni Sara", "Brambilla Ugo", "Redaelli Ivan", "Valsecchi Rosa"]))
        + "</tbody></table><p class=\"piede\" id=\"p1\">Le abilitazioni si rinnovano ogni cinque anni.</p></div>"),

    "scadenze": _pagina("Scadenze", "Scadenze", """
.velo { position: fixed; inset: 0; background: #16324c99; display: flex; align-items: center; justify-content: center; z-index: 30; }
.finestra { width: 520px; max-height: 620px; background: var(--carta); border-radius: 10px; display: flex; flex-direction: column; overflow: hidden; }
.finestra header { padding: 18px 24px; border-bottom: 1px solid var(--linea); flex: none; }
.finestra .contenuto { padding: 8px 24px; overflow: auto; flex: 1 1 auto; min-height: 0; }
.finestra footer { padding: 14px 24px; border-top: 1px solid var(--linea); display: flex; justify-content: flex-end; gap: 8px; flex: none; }
.finestra .elenco li { padding: 11px 0; }
""", _testa("Scadenze", "Prossimi 30 giorni") + "<div class=\"scheda\">" + _tabella(11, 10) + "</div><div class=\"velo\"><section class=\"finestra\"><header><h2 id=\"h1\">Rinnova le scadenze scelte</h2></header>"
        "<div class=\"contenuto\"><ul class=\"elenco\">" + "".join(f"<li><span>{c}</span><span>{i + 4}/12/2026</span></li>" for i, c in enumerate(CLIENTI[:14]))
        + "</ul></div><footer><button class=\"pulsante\" id=\"a1\">Annulla</button><button class=\"pulsante primo\" id=\"a2\">Rinnova tutte</button></footer></section></div>"),

    "documenti": _pagina("Documenti", "Documenti", """
.con-nota .scheda { margin-right: 260px; }
.nota-laterale { position: absolute; right: 32px; top: 152px; width: 236px; background: var(--ambra-chiaro); border-radius: 8px; padding: 16px; }
.nota-laterale h3 { font-size: 14px; margin-bottom: 6px; }
.riga-doc td:nth-child(3) { color: var(--tenue); }
@media (max-width: 1100px) { .nota-laterale { position: static; width: auto; } .con-nota .scheda { margin-right: 0; } }
""", "<div class=\"con-nota\">" + _testa("Documenti", "Archivio del cantiere") + "<aside class=\"nota-laterale\"><h3 id=\"x1\">Da firmare</h3><p id=\"x2\">Due verbali aspettano la firma del direttore dei lavori.</p></aside>"
        "<div class=\"scheda\"><table><thead><tr><th>Documento</th><th>Autore</th><th>Caricato</th><th id=\"d0\">Dimensione</th></tr></thead><tbody>"
        + "".join(f"<tr class=\"riga-doc\"><td>{d}</td><td>{a}</td><td>{g}/11/2026</td><td id=\"d{g}\">{k}</td></tr>" for g, (d, a, k) in enumerate(
            [("Piano operativo", "Sala", "2,4 MB"), ("Verbale di consegna", "Riva", "310 KB"), ("Notifica preliminare", "Conti", "95 KB"), ("Libretto gru", "Greco", "5,1 MB"),
             ("Foto del 12", "Galli", "18 MB"), ("Verbale riunione", "Sala", "120 KB"), ("Elenco imprese", "Riva", "44 KB"), ("Disegno tetto", "Conti", "7,7 MB")], 1))
        + "</tbody></table></div></div>"),

    "magazzino": _pagina("Magazzino", "Magazzino", """
.giacenze tbody tr:nth-child(even) td { background: #f1f4f7; }
.giacenze tr.totale td { font-weight: bold; }
.giacenze tbody tr.totale td { background: var(--blu); color: var(--carta); }
.giacenze td:last-child { text-align: right; }
""", _testa("Magazzino", "Giacenze per reparto") + "<div class=\"scheda\"><table class=\"giacenze\"><thead><tr><th>Articolo</th><th>Reparto</th><th class=\"num\">Pezzi</th></tr></thead><tbody>"
        + "".join(f"<tr><td>{a}</td><td>{r}</td><td>{p}</td></tr>" for a, r, p in [("Viti 4x40", "Ferramenta", "12.400"), ("Tasselli 8 mm", "Ferramenta", "3.150"), ("Cavo 3x2,5", "Elettrico", "840"),
            ("Interruttori", "Elettrico", "212"), ("Tubo multistrato", "Idraulica", "560"), ("Raccordi 20", "Idraulica", "1.904"), ("Pannelli isolanti", "Edilizia", "388"), ("Cemento 25 kg", "Edilizia", "96"), ("Guaina", "Edilizia", "41")])
        + "<tr class=\"totale\"><td id=\"z1\">Totale</td><td id=\"z2\">4 reparti</td><td id=\"z3\">19.591</td></tr></tbody></table><p class=\"piede\" id=\"z4\">Conteggio del 28 novembre.</p></div>"),

    "turni": _pagina("Turni", "Turni", """
.agenda { position: relative; height: 430px; border-top: 1px solid var(--linea); }
.agenda .ora { position: absolute; top: 0; bottom: 0; border-left: 1px solid var(--linea); padding-left: 4px; font-size: 11px; color: var(--tenue); }
.agenda .impegno { position: absolute; height: 44px; border-radius: 6px; padding: 4px 10px; background: var(--blu-chiaro); border: 1px solid var(--blu); white-space: nowrap; font-size: 13px; }
.agenda .impegno.urgente { background: var(--rosso-chiaro); border-color: var(--rosso); }
""", _testa("Turni", "Giovedi' 3 dicembre") + "<div class=\"scheda\"><h2>Impegni della giornata</h2><div class=\"agenda\" id=\"agenda\"></div></div>", """
const impegni = [
  ['Scavo lotto A', 7, 10], ['Consegna ferro', 8, 10.5, true], ['Getto platea', 9, 13], ['Montaggio gru', 11, 15],
  ['Sopralluogo ASL', 11.5, 14, true], ['Armatura muri', 13.5, 17], ['Collaudo gru', 15.5, 18], ['Pulizia area', 16, 18.5],
];
const agenda = document.getElementById('agenda');
const inizio = 7, fine = 19, ampia = 930, perOra = ampia / (fine - inizio);
for (let h = inizio; h < fine; h += 1) {
  agenda.insertAdjacentHTML('beforeend', `<div class="ora" style="left:${(h - inizio) * perOra}px">${h}:00</div>`);
}
const corsie = [];
impegni.forEach(([nome, da, a, urgente], i) => {
  let corsia = corsie.findIndex((libera) => libera <= da);
  if (corsia < 0) { corsia = corsie.length; corsie.push(0); }
  corsie[corsia] = a;
  agenda.insertAdjacentHTML('beforeend', `<div class="impegno${urgente ? ' urgente' : ''}" style="left:${(da - inizio) * perOra}px;`
    + `width:${(a - da) * perOra}px;top:${28 + corsia * 52}px"><span id="i${i}">${nome}</span></div>`);
});
"""),

    "attivita": _pagina("Attivita'", "Attivita'", """
.bacheca { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.colonna { background: #e3e8ed; border-radius: 8px; padding: 12px; }
.colonna h2 { font-size: 14px; margin-bottom: 10px; }
.compito { background: var(--carta); border-radius: 6px; padding: 12px; margin-bottom: 10px; border-left: 4px solid var(--blu); }
.compito .nome { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; line-height: 20px; }
.compito .chi { color: var(--tenue); font-size: 12px; margin-top: 6px; }
.fitta .compito { padding: 10px 12px; }
.fitta .compito .nome { max-height: 60px; }
""", _testa("Attivita'", "Cantiere di via Volta") + "<section class=\"bacheca fitta\">" + "".join(
            f"<div class=\"colonna\"><h2>{t}</h2>" + "".join(f"<div class=\"compito\"><div class=\"nome\" id=\"q{j}{i}\">{x}</div><div class=\"chi\">{p}</div></div>" for i, (x, p) in enumerate(v)) + "</div>"
            for j, (t, v) in enumerate([
                ("Da fare", [("Ordinare i parapetti per il lato nord prima della consegna del ponteggio", "Sala"), ("Chiamare il fornitore", "Riva"), ("Aggiornare il piano operativo con le due nuove imprese in subappalto", "Conti")]),
                ("In corso", [("Armatura del muro di contenimento", "Greco"), ("Verificare gli estintori", "Galli"), ("Tracciare gli scarichi", "Riva")]),
                ("Fatte", [("Recinzione", "Sala"), ("Allaccio della corrente di cantiere con quadro provvisorio e verifica di terra", "Redaelli"), ("Cartello", "Conti")])])) + "</section>"),

    "mezzi": _pagina("Mezzi", "Mezzi", """
.pianta svg { display: block; }
.pianta text { font: bold 13px Arial, sans-serif; fill: #16324c; }
.pianta .misura { font: 11px Arial, sans-serif; fill: #5b6b79; }
""", _testa("Mezzi", "Posizione nel piazzale") + "<div class=\"scheda pianta\"><h2>Piazzale</h2><svg id=\"p\" width=\"920\" height=\"420\"></svg></div><div class=\"scheda\">" + _tabella(13, 6) + "</div>", """
const aree = [
  { nome: 'Officina', x: 20, y: 20, l: 240, a: 150, colore: '#dbe8f4' },
  { nome: 'Lavaggio', x: 20, y: 190, l: 240, a: 90, colore: '#d9efe2' },
  { nome: 'Carburante', x: 20, y: 300, l: 240, a: 100, colore: '#fbe9c6' },
  { nome: 'Gru e piattaforme', x: 290, y: 20, l: 340, a: 260, colore: '#eef1f4' },
  { nome: 'Uscita', x: 290, y: 300, l: 340, a: 100, colore: '#f8dcdc' },
  { nome: 'Deposito attrezzi', x: 660, y: 20, l: 240, a: 380, colore: '#e6e2f3' },
  { nome: 'Gru 12 t', x: 320, y: 90, l: 130, a: 70, colore: '#ffffff' },
  { nome: 'Gru 25 t', x: 470, y: 90, l: 130, a: 70, colore: '#ffffff' },
  { nome: 'Piattaforma', x: 320, y: 180, l: 280, a: 70, colore: '#ffffff' },
];
const disegno = document.getElementById('p');
const forme = [], scritte = [];
aree.forEach((r, i) => {
  forme.push(`<rect x="${r.x}" y="${r.y}" width="${r.l}" height="${r.a}" fill="${r.colore}" stroke="#8fa3b5"/>`);
  scritte.push(`<text id="w${i}" x="${r.x + r.l / 2}" y="${r.y + 28}" text-anchor="middle">${r.nome}</text>`);
  scritte.push(`<text class="misura" x="${r.x + r.l / 2}" y="${r.y + 46}" text-anchor="middle">${r.l / 20} x ${r.a / 20} m</text>`);
});
disegno.innerHTML = [...forme, ...scritte].join('');
"""),
}

# (prima, dopo). Una sostituzione per pagina.
DIFETTI: dict[str, tuple[str, str]] = {
    # Il tema ridefinisce il colore del testo di uno stato, lontano da dove si usa.
    "ordini": (".tema-chiaro { --ombra: 0 1px 3px #0002; }", ".tema-chiaro { --ombra: 0 1px 3px #0002; --ambra: #e5bd6d; --rosso: #a32626; }"),
    # Una cifra lunga non sta piu' nella sua colonna, e la scheda taglia.
    "cruscotto": (".riepilogo .valore { font-size: 20px; letter-spacing: 0; }", ".riepilogo .valore { font-size: 25px; letter-spacing: .5px; }"),
    # A questa larghezza il margine in alto non tiene piu' conto della testata fissa.
    "fatture": (".corpo { padding-left: 40px; padding-right: 40px; }", ".corpo { padding: 40px; }"),
    # Ogni cartellino diventa un piano a se': il menu finisce sotto quello dopo.
    "clienti": (".aperto { z-index: 2; }", ".cartellino { z-index: 1; }"),
    # La legenda cade sui valori alti.
    "rapporti": ("x: M.sinistra + 20, y: 34,", "x: 900 - M.destra - 180, y: 34,"),
    # Le intestazioni ruotate hanno un'altezza massima piu' corta di loro.
    "squadre": (".compatta .ruota span { max-height: none;", ".compatta .ruota span { max-height: 92px;"),
    # Il contenuto non cede spazio e i pulsanti escono dalla finestra.
    "scadenze": ("overflow: auto; flex: 1 1 auto; min-height: 0; }", "overflow: auto; flex: 1 0 auto; }"),
    # La scheda passa sotto la nota.
    "documenti": (".con-nota .scheda { margin-right: 260px; }", ".con-nota .scheda { margin-right: 70px; }"),
    # La riga pari vince sullo sfondo del totale, e resta il testo bianco.
    "magazzino": (".giacenze tbody tr.totale td { background: var(--blu); color: var(--carta); }",
                  ".giacenze .totale td { background: var(--blu); color: var(--carta); }"),
    # La corsia si libera all'inizio dell'impegno, non alla fine.
    "turni": ("corsie[corsia] = a;", "corsie[corsia] = Math.min(a, da + 1);"),
    # Tre righe di testo in uno spazio da una e mezza.
    "attivita": (".fitta .compito .nome { max-height: 60px; }", ".fitta .compito .nome { max-height: 30px; }"),
    # Le scritte finiscono sotto le forme disegnate dopo.
    "mezzi": ("disegno.innerHTML = [...forme, ...scritte].join('');",
              "disegno.innerHTML = aree.map((_, i) => scritte[2 * i] + scritte[2 * i + 1] + forme[i]).join('');"),
}


# Testi da controllare che nascono dallo script della pagina.
DALLO_SCRIPT: dict[str, dict[str, str]] = {
    "rapporti": {**{f"#o{i}": str(v) for i, v in enumerate([212, 248, 231, 305, 342, 398, 410, 467])}, "#k1": "Ore lavorate", "#k2": "Ore previste"},
    "turni": {f"#i{i}": t for i, t in enumerate(["Scavo lotto A", "Consegna ferro", "Getto platea", "Montaggio gru", "Sopralluogo ASL",
                                                "Armatura muri", "Collaudo gru", "Pulizia area"])},
    "mezzi": {f"#w{i}": t for i, t in enumerate(["Officina", "Lavaggio", "Carburante", "Gru e piattaforme", "Uscita", "Deposito attrezzi",
                                                "Gru 12 t", "Gru 25 t", "Piattaforma"])},
}
# Stanno sotto la finestra aperta, anche a pagina giusta.
COPERTI = {"scadenze": {"#t1", "#t2"}}


def giusta(nome: str) -> str:
    return PAGINE[nome]


def rotta(nome: str) -> str:
    prima, dopo = DIFETTI[nome]
    assert PAGINE[nome].count(prima) == 1, nome
    return PAGINE[nome].replace(prima, dopo)


__all__ = ["ALTA", "DIFETTI", "LARGA", "PAGINE", "giusta", "rotta"]
