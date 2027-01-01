"""``web_fetch`` e la ricerca su piu' motori. Nessun test esce in rete."""

from __future__ import annotations

import json
import socket
import sys
import types
from pathlib import Path

import httpx
import pytest

from core.strumenti import pagina_web, ricerca_web
from core.tools import ToolContext, WorkspaceError, dispatch

PUBBLICO = "93.184.216.34"
PAGINA = """<!doctype html><html><head><title> Guida &amp; note </title>
<style>p{color:red}</style><script>var x = "<p>no</p>";</script></head><body>
<nav><a href="/menu">Menu</a></nav>
<main><h1>Installare</h1><p>Serve   <b>Python</b>&nbsp;3.12.</p>
<ul><li>primo</li><li><a href="/due?a=1#x">secondo passo</a></li></ul>
<pre>def f():
    return  1</pre><table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>
%s</main><footer>piede</footer></body></html>"""


@pytest.fixture
def ctx(tmp_path: Path) -> ToolContext:
    return ToolContext(workspace=str(tmp_path), web_search_enabled=True)


@pytest.fixture
def rete(monkeypatch: pytest.MonkeyPatch):
    """DNS e server finti. ``rete.rotte`` va da URL logico a risposta."""
    stato = types.SimpleNamespace(rotte={}, dns={}, chiamate=[])

    def risolvi(host, porta, **_):
        ip = stato.dns.get(host, PUBBLICO)
        if ip is None:
            raise socket.gaierror("ignoto")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, porta))]

    def servi(richiesta: httpx.Request) -> httpx.Response:
        stato.chiamate.append(richiesta)
        chiave = f"{richiesta.headers['host']}{richiesta.url.raw_path.decode()}"
        return stato.rotte.get(chiave) or httpx.Response(404)

    monkeypatch.setattr(pagina_web.socket, "getaddrinfo", risolvi)
    monkeypatch.setattr(pagina_web, "_proxy_per", lambda *_: None)
    monkeypatch.setattr(
        pagina_web, "_crea_client",
        lambda proxy: httpx.Client(transport=httpx.MockTransport(servi)),
    )
    return stato


def _html(testo: str, **kw) -> httpx.Response:
    return httpx.Response(200, html=testo, **kw)


def _chiama(ctx: ToolContext, url: str) -> dict:
    return json.loads(dispatch(ctx, "web_fetch", {"url": url}))


def test_una_pagina_diventa_testo_leggibile(ctx, rete, tmp_path) -> None:
    rete.rotte["sito.it/guida"] = _html(PAGINA % ("<p>" + "riempitivo " * 60 + "</p>"))
    esito = _chiama(ctx, "https://sito.it/guida")
    testo = esito["testo"]
    assert esito["titolo"] == "Guida & note"
    assert "# Installare" in testo and "Serve Python 3.12." in testo
    assert "- primo\n" in testo
    assert "def f():\n    return  1" in testo          # il codice non si tocca
    assert "| a | b" in testo and "| 1 | 2" in testo
    for fuori in ("Menu", "piede", "color:red", "var x"):
        assert fuori not in testo
    intero = (tmp_path / esito["deposito"]).read_text(encoding="utf-8")
    assert "secondo passo: https://sito.it/due?a=1" in intero


def test_ci_si_collega_all_indirizzo_controllato(ctx, rete) -> None:
    rete.rotte["sito.it/"] = _html("<p>ciao a tutti")
    assert "ciao" in _chiama(ctx, "sito.it")["testo"]
    richiesta = rete.chiamate[0]
    assert richiesta.url.host == PUBBLICO
    assert richiesta.extensions["sni_hostname"] == "sito.it"


@pytest.mark.parametrize("ip", [
    "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "0.0.0.0", "100.64.0.1", "::1",
    "::ffff:127.0.0.1", "fe80::1", "64:ff9b::7f00:1", "224.0.0.1",
])
def test_la_rete_interna_non_si_legge(ctx, rete, ip) -> None:
    rete.dns["trucco.it"] = ip
    assert "rete interna" in _chiama(ctx, "http://trucco.it/")["error"]
    assert not rete.chiamate


def test_il_controllo_si_rifa_a_ogni_redirect(ctx, rete) -> None:
    rete.dns["interno.it"] = "192.168.1.1"
    rete.rotte["sito.it/"] = httpx.Response(302, headers={"location": "http://interno.it/x"})
    assert "rete interna" in _chiama(ctx, "https://sito.it/")["error"]
    assert len(rete.chiamate) == 1
    rete.rotte["sito.it/"] = httpx.Response(302, headers={"location": "file:///etc/passwd"})
    assert "URL non valido" in _chiama(ctx, "https://sito.it/")["error"]


@pytest.mark.parametrize("url", ["", "ftp://sito.it/x", "https://u:p@sito.it/", "http://[::1", "x y"])
def test_url_sbagliati(ctx, rete, url) -> None:
    rete.dns["x y"] = None
    assert "error" in _chiama(ctx, url)
    assert not rete.chiamate


def test_errori_con_un_consiglio(ctx, rete) -> None:
    rete.rotte["sito.it/no"] = httpx.Response(403)
    assert "altra fonte" in _chiama(ctx, "https://sito.it/no")["hint"]
    assert "web_search" in _chiama(ctx, "https://sito.it/manca")["hint"]
    rete.dns["assente.it"] = None
    assert "non esiste" in _chiama(ctx, "https://assente.it")["error"]


def test_pdf_binari_e_pagine_enormi(ctx, rete, monkeypatch) -> None:
    rete.rotte["s.it/a"] = httpx.Response(200, content=b"%PDF-1.7 x")
    rete.rotte["s.it/b"] = httpx.Response(200, content=b"\0\1", headers={"content-type": "image/png"})
    assert "PDF" in _chiama(ctx, "https://s.it/a")["error"]
    assert "non e' una pagina di testo" in _chiama(ctx, "https://s.it/b")["error"]
    monkeypatch.setattr(pagina_web, "MAX_BYTE_PAGINA", 100)
    rete.rotte["s.it/c"] = _html("x" * 500)
    assert "supera" in _chiama(ctx, "https://s.it/c")["error"]


def test_una_pagina_lunga_sta_nel_budget_e_il_resto_sul_disco(ctx, rete, tmp_path) -> None:
    righe = "".join(f'<p>riga "{n}" del testo</p>' for n in range(5000))
    rete.rotte["s.it/l"] = _html(righe)
    grezzo = dispatch(ctx, "web_fetch", {"url": "https://s.it/l"})
    esito = json.loads(grezzo)
    assert len(grezzo) <= ctx.budgets.tool_result_max_chars
    assert len(grezzo) > ctx.budgets.tool_result_max_chars * 0.6
    assert esito["truncated"] is True
    assert esito["deposito"] in esito["testo"]
    assert 'riga "4321" del testo' in (tmp_path / esito["deposito"]).read_text(encoding="utf-8")


def test_il_guscio_di_una_pagina_javascript_si_dichiara(ctx, rete) -> None:
    rete.rotte["s.it/app"] = _html("<title>App</title><div>Loading</div><script>go()</script>")
    assert "JavaScript" in _chiama(ctx, "https://s.it/app")["nota"]


def test_un_menu_mai_chiuso_non_si_mangia_la_pagina(ctx, rete) -> None:
    rete.rotte["s.it/m"] = _html("<nav><a href=/x>x</a><p>il testo vero</p><script>no()</script>")
    esito = _chiama(ctx, "https://s.it/m")
    assert "il testo vero" in esito["testo"] and "no()" not in esito["testo"]


def test_i_pulsanti_dentro_il_codice_sono_codice(ctx, rete) -> None:
    rete.rotte["s.it/b"] = _html("<button>Copia</button><pre>const <button>porta</button> = 1</pre>")
    testo = _chiama(ctx, "https://s.it/b")["testo"]
    assert "const porta = 1" in testo and "Copia" not in testo


def test_codifica_dichiarata_e_testo_semplice(ctx, rete) -> None:
    rete.rotte["s.it/x"] = httpx.Response(
        200, content="perché".encode("latin-1"), headers={"content-type": "text/plain; charset=latin-1"})
    assert _chiama(ctx, "https://s.it/x")["testo"] == "perché"


def test_un_file_su_github_si_legge_grezzo(ctx, rete) -> None:
    rete.rotte["raw.githubusercontent.com/o/r/main/a.md"] = httpx.Response(200, text="# A")
    assert _chiama(ctx, "https://github.com/o/r/blob/main/a.md")["testo"] == "# A"


def test_senza_la_goccia_non_si_usa(tmp_path, rete) -> None:
    esito = _chiama(ToolContext(workspace=str(tmp_path)), "https://s.it")
    assert "non e' disponibile" in esito["error"]
    assert not rete.chiamate


# --- ricerca su piu' motori ---------------------------------------------------


def _ddgs_finta(monkeypatch, esito) -> list[dict]:
    chiamate: list[dict] = []

    class DDGS:
        def __init__(self, **_):
            pass

        def text(self, query, **kw):
            chiamate.append({"query": query, **kw})
            if isinstance(esito, Exception):
                raise esito
            return esito

    monkeypatch.setitem(sys.modules, "ddgs", types.SimpleNamespace(DDGS=DDGS))
    return chiamate


def test_la_ricerca_passa_prima_da_piu_motori(ctx, monkeypatch) -> None:
    chiamate = _ddgs_finta(monkeypatch, [
        {"title": "Uno", "href": "https://a.it/1", "body": "testo"}, {"title": "x", "href": "/no"}])
    monkeypatch.setattr(ricerca_web, "_cerca_su_duckduckgo", lambda *_: pytest.fail("di troppo"))
    esito = json.loads(dispatch(ctx, "web_search", {"query": "q", "max_results": 3}))
    assert esito["results"] == [{"title": "Uno", "url": "https://a.it/1", "snippet": "testo"}]
    assert chiamate[0]["max_results"] == 3


@pytest.mark.parametrize("esito", [RuntimeError("tutti rifiutano"), []])
def test_se_i_motori_non_rispondono_resta_la_via_diretta(ctx, monkeypatch, esito) -> None:
    _ddgs_finta(monkeypatch, esito)
    trovato = [{"title": "D", "url": "https://d.it", "snippet": ""}]
    monkeypatch.setattr(ricerca_web, "_cerca_su_duckduckgo", lambda *_: trovato)
    assert json.loads(dispatch(ctx, "web_search", {"query": "q"}))["results"] == trovato


def test_i_motori_chiesti_esistono_nella_libreria() -> None:
    from ddgs.engines import ENGINES

    assert set(ricerca_web._MOTORI.split(",")) <= set(ENGINES["text"])


def test_errore_di_permesso_e_un_workspace_error(tmp_path) -> None:
    with pytest.raises(WorkspaceError):
        pagina_web.tool_web_fetch(ToolContext(workspace=str(tmp_path)), "https://s.it")
