"""Immagini che il modello puo' guardare: file del workspace e schermate.

Il risultato di un tool non contiene mai i byte dell'immagine: porta i suoi
dati (tipo, dimensioni) e il percorso di una **copia** in ``.deposito/``, il cui
nome e' l'impronta del contenuto. Due ragioni:

* la sessione salvata resta leggera, e ``ui_messages`` resta testo;
* la cronologia non cambia sotto i piedi del modello. Un grafico rigenerato
  dieci volte ha dieci copie: il risultato di tre passi fa continua a mostrare
  l'immagine di tre passi fa, e il prefisso gia' in cache resta valido.

I byte si allegano al confine, quando si costruiscono i messaggi per il modello
(``core/ciclo/messaggi.py``) e quando partono (``core/backend.py``).
"""

from __future__ import annotations

import base64
import functools
import hashlib
import html
import http.server
import os
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, unquote, urlsplit

import httpx

from .. import deposito as deposito_mod
from .. import sandbox as sandbox_mod
from .base import WorkspaceError, _err, _ok, resolve_path

if TYPE_CHECKING:
    from ..tools import ToolContext

MAX_BYTE_IMMAGINE = 4 * 1024 * 1024
# Oltre questo lato i server rifiutano o rimpiccioliscono fino a rendere
# illeggibile: meglio dirlo al modello, che puo' ritagliare con un comando.
MAX_LATO = 8_000
SUFFISSO_DEL_TIPO = {
    "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp",
}
ALLEGATA = '"immagine_allegata": true'
NON_ALLEGATA = '"immagine_allegata": "non piu\': rileggi il file se ti serve ancora"'
_RIFERIMENTO = re.compile(
    r'"immagine": "(\.deposito/img-[0-9a-f]{24}\.(?:png|jpg|gif|webp))"'
)
# I soli tool di cui si crede il riferimento: il testo di un comando o di una
# pagina web non deve poter allegare niente.
TOOL_CON_IMMAGINI = frozenset({"read_file", "read_files", "preview"})


class ImmagineNonValida(ValueError):
    """Il file non e' un'immagine che il server del modello accetterebbe."""


# ---------------------------------------------------------------------------
# Riconoscere un'immagine sana
# ---------------------------------------------------------------------------
#
# Il controllo e' severo apposta. Un'immagine guasta entra in cronologia e da
# li' viaggia a ogni passo: un server che la rifiuta rifiuterebbe ogni
# richiesta successiva, e la conversazione sarebbe morta.


def _png(dati: bytes) -> tuple[int, int]:
    pos, misura, finito = 8, None, False
    while pos + 12 <= len(dati):
        lungo = int.from_bytes(dati[pos:pos + 4], "big")
        tipo = dati[pos + 4:pos + 8]
        fine = pos + 8 + lungo
        if fine + 4 > len(dati):
            break
        if zlib.crc32(dati[pos + 4:fine]) != int.from_bytes(dati[fine:fine + 4], "big"):
            raise ImmagineNonValida("il PNG e' danneggiato")
        if tipo == b"IHDR":
            misura = struct.unpack(">II", dati[pos + 8:pos + 16])
        if tipo == b"IEND":
            finito = True
            break
        pos = fine + 4
    if misura is None or not finito:
        raise ImmagineNonValida("il PNG e' incompleto")
    return misura


def _jpeg(dati: bytes) -> tuple[int, int]:
    if b"\xff\xd9" not in dati[-4096:]:
        raise ImmagineNonValida("il JPEG e' incompleto")
    pos = 2
    while pos + 9 < len(dati):
        if dati[pos] != 0xFF:
            pos += 1
            continue
        segno = dati[pos + 1]
        if segno == 0xFF:
            pos += 1
            continue
        if 0xC0 <= segno <= 0xCF and segno not in (0xC4, 0xC8, 0xCC):
            alto, largo = struct.unpack(">HH", dati[pos + 5:pos + 9])
            return largo, alto
        if segno == 0x01 or 0xD0 <= segno <= 0xD8:
            pos += 2
            continue
        pos += 2 + int.from_bytes(dati[pos + 2:pos + 4], "big")
    raise ImmagineNonValida("il JPEG non dichiara le dimensioni")


def _webp(dati: bytes) -> tuple[int, int]:
    if len(dati) < 30 or int.from_bytes(dati[4:8], "little") + 8 > len(dati):
        raise ImmagineNonValida("il WebP e' incompleto")
    forma = dati[12:16]
    if forma == b"VP8X":
        return (1 + int.from_bytes(dati[24:27], "little"),
                1 + int.from_bytes(dati[27:30], "little"))
    if forma == b"VP8L":
        bit = int.from_bytes(dati[21:25], "little")
        return 1 + (bit & 0x3FFF), 1 + ((bit >> 14) & 0x3FFF)
    if forma == b"VP8 ":
        largo, alto = struct.unpack("<HH", dati[26:30])
        return largo & 0x3FFF, alto & 0x3FFF
    raise ImmagineNonValida("variante di WebP non riconosciuta")


def riconosci(dati: bytes) -> tuple[str, int, int]:
    """``(tipo MIME, larghezza, altezza)`` dai byte, non dal nome del file."""
    if dati.startswith(b"\x89PNG\r\n\x1a\n"):
        tipo, (largo, alto) = "image/png", _png(dati)
    elif dati.startswith(b"\xff\xd8\xff"):
        tipo, (largo, alto) = "image/jpeg", _jpeg(dati)
    elif dati[:6] in (b"GIF87a", b"GIF89a") and len(dati) > 13:
        if not dati.rstrip(b"\0").endswith(b";"):
            raise ImmagineNonValida("la GIF e' incompleta")
        tipo, (largo, alto) = "image/gif", struct.unpack("<HH", dati[6:10])
    elif dati[:4] == b"RIFF" and dati[8:12] == b"WEBP":
        tipo, (largo, alto) = "image/webp", _webp(dati)
    else:
        raise ImmagineNonValida("il contenuto non e' PNG, JPEG, GIF o WebP")
    if not (0 < largo <= MAX_LATO and 0 < alto <= MAX_LATO):
        raise ImmagineNonValida(
            f"misura {largo}x{alto} pixel, il massimo e' {MAX_LATO} per lato"
        )
    return tipo, largo, alto


# ---------------------------------------------------------------------------
# La copia e il riferimento
# ---------------------------------------------------------------------------


def scheda_immagine(ctx: ToolContext, dati: bytes, **dettagli: Any) -> dict[str, Any]:
    """Mette da parte l'immagine e torna i campi da dare al modello."""
    if len(dati) > MAX_BYTE_IMMAGINE:
        raise ImmagineNonValida(
            f"pesa {len(dati) / 1024 / 1024:.1f} MB, "
            f"il massimo e' {MAX_BYTE_IMMAGINE // (1024 * 1024)}"
        )
    tipo, largo, alto = riconosci(dati)
    nome = f"img-{hashlib.sha256(dati).hexdigest()[:24]}.{SUFFISSO_DEL_TIPO[tipo]}"
    percorso = deposito_mod.deposita_immagine(ctx.base, nome, dati)
    if percorso is None:
        raise ImmagineNonValida("non riesco a metterne da parte una copia sul disco")
    return {
        **dettagli, "tipo": tipo, "larghezza": largo, "altezza": alto,
        "immagine": percorso, "immagine_allegata": True,
    }


def riferimenti(messaggio: dict[str, Any]) -> list[str]:
    """Le copie citate da un risultato di tool, nell'ordine in cui compaiono."""
    if messaggio.get("name") not in TOOL_CON_IMMAGINI:
        return []
    return _RIFERIMENTO.findall(str(messaggio.get("content") or ""))


@functools.lru_cache(maxsize=32)
def _b64_della_copia(percorso: str) -> str:
    return base64.b64encode(Path(percorso).read_bytes()).decode("ascii")


def carica(base: str | Path, riferimento: str) -> str | None:
    """La copia in base64, o ``None`` se non c'e' piu'. Il nome e' l'impronta
    del contenuto, quindi tenerla in memoria non puo' dare un'immagine vecchia."""
    path = deposito_mod.percorso_immagine(Path(base), riferimento)
    if path is None:
        return None
    try:
        return _b64_della_copia(str(path))
    except OSError:
        return None


def leggi_immagine(ctx: ToolContext, path: Path, filepath: str) -> str:
    """``read_file`` su un'immagine, quando il modello la puo' vedere."""
    try:
        with path.open("rb") as stream:
            dati = stream.read(MAX_BYTE_IMMAGINE + 1)
        scheda = scheda_immagine(ctx, dati, filepath=filepath)
    except OSError as exc:
        return _err(f"Impossibile leggere '{filepath}': {exc}")
    except ImmagineNonValida as exc:
        return _err(
            f"Non posso mostrarti '{filepath}': {exc}.",
            hint="Con run_command o script puoi convertirla, ridurla o ritagliarla.",
        )
    ctx.known_files.add(ctx.touch(path))
    return _ok(scheda)


# ---------------------------------------------------------------------------
# Schermate
# ---------------------------------------------------------------------------

# Lo schermo finto (Xvfb) fotografato parlando il protocollo X11 dal socket:
# niente xwd ne' ImageMagick, quindi funziona con le immagini Docker gia'
# costruite. Gira nel container e stampa il PNG in base64.
_FOTO_X11 = r'''
import base64, socket, struct, sys, zlib
s = socket.socket(socket.AF_UNIX); s.settimeout(15); s.connect("/tmp/.X11-unix/X" + DISPLAY)
def leggi(n):
    pezzi = []
    while n:
        p = s.recv(min(n, 1 << 20))
        if not p: sys.exit("lo schermo ha chiuso la connessione")
        pezzi.append(p); n -= len(p)
    return b"".join(pezzi)
s.sendall(struct.pack("<BxHHHHxx", 0x6C, 11, 0, 0, 0))
testa = leggi(8); corpo = leggi(struct.unpack("<H", testa[6:8])[0] * 4)
if testa[0] != 1: sys.exit("lo schermo rifiuta la connessione")
venditore, = struct.unpack("<H", corpo[16:18]); formati = corpo[21]
p = 32 + (venditore + 3) // 4 * 4 + formati * 8
radice, = struct.unpack("<I", corpo[p:p + 4]); w, h = struct.unpack("<HH", corpo[p + 20:p + 24])
s.sendall(struct.pack("<BBHIhhHHI", 73, 2, 5, radice, 0, 0, w, h, 0xFFFFFFFF))
testa = leggi(32)
if testa[0] != 1: sys.exit("lo schermo non si lascia leggere")
dati = leggi(struct.unpack("<I", testa[4:8])[0] * 4)
if len(dati) < w * h * 4: sys.exit("profondita' di colore non prevista")
righe = bytearray()
for y in range(h):
    r = dati[y * w * 4:(y + 1) * w * 4]; rgb = bytearray(w * 3)
    rgb[0::3] = r[2::4]; rgb[1::3] = r[1::4]; rgb[2::3] = r[0::4]
    righe += b"\0" + rgb
def pezzo(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
png = b"\x89PNG\r\n\x1a\n" + pezzo(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
png += pezzo(b"IDAT", zlib.compress(bytes(righe), 6)) + pezzo(b"IEND", b"")
print(base64.b64encode(png).decode())
'''


def programma_foto_x11(display: str) -> str:
    return f"DISPLAY = {display.lstrip(':')!r}\n{_FOTO_X11}"


def _foto_schermo(ctx: ToolContext) -> bytes:
    esito = sandbox_mod.run(
        "python3 -", ctx.workspace, timeout_s=30, image=ctx.docker_image,
        network=ctx.sandbox_network, ports=ctx.preview_ports,
        stdin_text=programma_foto_x11(sandbox_mod.GUI_DISPLAY),
    )
    if esito.returncode != 0:
        motivo = (esito.stderr or "").strip().splitlines()
        raise RuntimeError(motivo[-1] if motivo else "lo schermo non risponde")
    return base64.b64decode(esito.stdout.strip())


_BROWSER = (
    "chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "msedge", "microsoft-edge",
)


def trova_browser() -> str | None:
    """Un browser della macchina capace di fotografare una pagina senza finestra."""
    scelto = os.environ.get("HARNESS_BROWSER", "").strip()
    if scelto:
        return scelto if Path(scelto).is_file() else None
    if sys.platform == "win32":
        for variabile in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
            radice = os.environ.get(variabile)
            for relativo in (r"Microsoft\Edge\Application\msedge.exe",
                             r"Google\Chrome\Application\chrome.exe"):
                if radice and (Path(radice) / relativo).is_file():
                    return str(Path(radice) / relativo)
    if sys.platform == "darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Chromium"):
            path = Path(f"/Applications/{app}.app/Contents/MacOS/{app}")
            if path.is_file():
                return str(path)
    return next((trovato for nome in _BROWSER if (trovato := shutil.which(nome))), None)


# Nel nuovo headless la finestra comprende una barra che non si vede (93 pixel su
# Windows, 200 su Linux) e non scende sotto i 500 di larghezza. La pagina riceve
# quindi misure diverse da quelle chieste, e cio' che e' ancorato in fondo finisce
# fuori dalla foto. La si mette in un riquadro delle misure giuste, dentro una
# finestra piu' alta, e si taglia.
_MARGINE_FINESTRA = 300
_CORNICE = (
    '<!doctype html><style>html,body{{margin:0;overflow:hidden}}'
    'iframe{{display:block;border:0;width:{largo}px;height:{alto}px}}</style>'
    '<iframe src="{url}"></iframe>'
)


def _si_lascia_incorniciare(url: str) -> bool:
    """Una pagina puo' vietare i riquadri altrui: allora la foto sarebbe vuota."""
    try:
        with httpx.stream("GET", url, timeout=5, follow_redirects=True, trust_env=False) as risposta:
            testate = risposta.headers
    except httpx.HTTPError:
        return True
    regole = testate.get("content-security-policy", "").lower()
    return "x-frame-options" not in testate and "frame-ancestors" not in regole


def _foto_pagina(url: str, largo: int, alto: int) -> bytes:
    if not _si_lascia_incorniciare(url):
        return _scatta(url, largo, alto)
    with tempfile.TemporaryDirectory(prefix="harness-cornice-", ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "cornice.html").write_text(
            _CORNICE.format(largo=largo, alto=alto, url=html.escape(url, quote=True)), encoding="utf-8")
        with _servita(Path(tmp)) as radice:
            return _scatta(f"{radice}/cornice.html", largo, alto)


def _scatta(url: str, largo: int, alto: int) -> bytes:
    browser = trova_browser()
    if browser is None:
        raise RuntimeError("su questa macchina non trovo Chrome, Edge o Chromium")
    with tempfile.TemporaryDirectory(prefix="harness-foto-", ignore_cleanup_errors=True) as tmp:
        foto = Path(tmp) / "foto.png"
        base = [
            browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--disable-sync", "--force-device-scale-factor=1",
            f"--user-data-dir={Path(tmp) / 'profilo'}",
            f"--window-size={largo},{alto + _MARGINE_FINESTRA}", f"--screenshot={foto}",
        ]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            base.append("--no-sandbox")
        # Il tempo virtuale lascia finire fetch e animazioni; una pagina con una
        # connessione sempre aperta pero' puo' non arrivarci mai, e allora si
        # fotografa quello che c'e' al caricamento.
        for extra in (["--virtual-time-budget=4000"], []):
            try:
                subprocess.run(
                    [*base, *extra, url], capture_output=True, timeout=25,
                    stdin=subprocess.DEVNULL,
                )
            except subprocess.TimeoutExpired:
                pass
            except OSError as exc:
                raise RuntimeError(f"il browser non parte: {exc}") from exc
            if foto.is_file() and foto.stat().st_size:
                return ritaglia_png(foto.read_bytes(), alto)
    raise RuntimeError("il browser non ha prodotto nessuna foto della pagina")


def ritaglia_png(dati: bytes, alto: int) -> bytes:
    """Le prime ``alto`` righe di un PNG a 8 bit senza interlacciamento.

    I filtri del PNG guardano solo la riga sopra: tagliare in fondo non chiede
    di ricalcolarli. Un formato diverso torna intero.
    """
    pos, idat, testa, prima = 8, b"", b"", b""
    while pos + 12 <= len(dati):
        lungo = int.from_bytes(dati[pos:pos + 4], "big")
        tipo, corpo = dati[pos + 4:pos + 8], dati[pos + 8:pos + 8 + lungo]
        if tipo == b"IHDR":
            testa = corpo
        elif tipo == b"IDAT":
            idat += corpo
        elif tipo in (b"PLTE", b"tRNS"):
            prima += dati[pos:pos + 12 + lungo]
        pos += 12 + lungo
    if len(testa) != 13:
        return dati
    largo, altezza, bit, colore, _, _, intreccio = struct.unpack(">IIBBBBB", testa)
    canali = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(colore)
    if altezza <= alto or bit != 8 or intreccio or canali is None:
        return dati
    righe = zlib.decompress(idat)[: alto * (1 + largo * canali)]

    def pezzo(tipo: bytes, corpo: bytes) -> bytes:
        return (struct.pack(">I", len(corpo)) + tipo + corpo
                + struct.pack(">I", zlib.crc32(tipo + corpo)))

    nuova = struct.pack(">IIBBBBB", largo, alto, bit, colore, 0, 0, 0)
    return (dati[:8] + pezzo(b"IHDR", nuova) + prima
            + pezzo(b"IDAT", zlib.compress(righe, 6)) + pezzo(b"IEND", b""))


class _ServiCartella(http.server.SimpleHTTPRequestHandler):
    """Una cartella del workspace, sola lettura, senza i file nascosti."""

    def translate_path(self, path: str) -> str:
        relativo = unquote(urlsplit(path).path).lstrip("/")
        try:
            trovato = resolve_path(self.directory, relativo or ".")
        except WorkspaceError:
            return os.path.join(self.directory, "\0assente")
        radice = Path(self.directory).resolve()
        if any(p.startswith(".") for p in trovato.relative_to(radice).parts):
            return os.path.join(self.directory, "\0assente")
        return str(trovato)

    def send_head(self) -> Any:
        if "\0" in self.translate_path(self.path):
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path: Any) -> None:  # noqa: ARG002
        self.send_error(404)

    def log_message(self, *args: Any) -> None:
        pass


class _ServerTemporaneo(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


@contextmanager
def _servita(cartella: Path) -> Iterator[str]:
    """La cartella su una porta locale, per il tempo di una foto."""
    gestore = functools.partial(_ServiCartella, directory=str(cartella))
    with _ServerTemporaneo(("127.0.0.1", 0), gestore) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}"
        finally:
            server.shutdown()


def _foto_file(radice: Path, relativo: str, largo: int, alto: int) -> bytes:
    with _servita(radice) as indirizzo:
        return _foto_pagina(f"{indirizzo}/{quote(relativo)}", largo, alto)


def tool_schermata(
    ctx: ToolContext, *, path: str = "", port: int = 0, url_path: str = "/",
    width: int = 0, height: int = 0, radice_di: Any,
) -> str:
    """``preview action='schermata'``: cio' che vede l'utente, visto dal modello.

    Senza indicazioni fotografa quello che c'e' nel pannello.
    """
    if not ctx.vede_immagini:
        return _err(
            "Il modello in uso non legge le immagini: una schermata non ti servirebbe.",
            hint="Verifica la pagina dal testo: HTML prodotto, log, risposte del server.",
        )
    largo = max(320, min(int(width or 1280), 1920))
    alto = max(240, min(int(height or 800), 4000))
    corrente = ctx.preview or {}
    schermo = False
    if not path and not port:
        if corrente.get("kind") == "app":
            port = int(corrente.get("port") or 0)
            schermo = corrente.get("mode") == "gui"
            if url_path in ("", "/"):
                url_path = str(corrente.get("url_path") or "/")
        elif corrente.get("path"):
            path = str(corrente["path"])
        else:
            return _err(
                "Non c'e' niente da fotografare: il pannello e' vuoto.",
                hint="Passa path (una pagina .html o .svg) o port (un'app avviata "
                     "con action='serve'), oppure apri prima l'anteprima.",
            )
    try:
        if schermo:
            dati, cosa = _foto_schermo(ctx), "schermo dell'applicazione"
        elif path:
            target = resolve_path(ctx.workspace, path)
            if not target.is_file():
                return _err(f"'{path}' non esiste o non e' un file.")
            if target.suffix.lower() not in {".html", ".htm", ".svg"}:
                return _err(
                    f"Una schermata di '{path}' non serve.",
                    hint="action='schermata' e' per pagine .html e .svg e per le app "
                         "avviate; un'immagine o un testo si aprono con la lettura.",
                )
            radice = (ctx.base / radice_di(ctx.workspace, path)).resolve()
            relativo = target.resolve().relative_to(radice).as_posix()
            dati, cosa = _foto_file(radice, relativo, largo, alto), path
        else:
            if ctx.sandbox != "docker" or not ctx.preview_ports or not (
                ctx.preview_ports[0] <= int(port) <= ctx.preview_ports[1]
            ):
                return _err(
                    f"La porta {port} non e' una di quelle dell'anteprima.",
                    hint="Avvia prima l'app con preview action='serve'.",
                )
            if not str(url_path or "/").startswith("/"):
                url_path = f"/{url_path}"
            cosa = f"http://127.0.0.1:{int(port)}{url_path or '/'}"
            dati = _foto_pagina(cosa, largo, alto)
        return _ok(scheda_immagine(ctx, dati, status="ok", schermata=cosa))
    except WorkspaceError as exc:
        return _err(str(exc))
    except (RuntimeError, ImmagineNonValida, sandbox_mod.SandboxError, ValueError) as exc:
        return _err(f"Schermata non riuscita: {exc}.")
