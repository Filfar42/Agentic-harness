"""Le immagini: lette dal modello, spedite sul filo, fotografate."""

from __future__ import annotations

import base64
import json
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest

from core import backend as backend_mod
from core import deposito
from core.ciclo.messaggi import build_api_messages
from core.config import GenParams, budgets_for
from core.context import deposit_references
from core.strumenti import immagini
from core.strumenti.schemi import TOOLS_SCHEMA, con_immagini
from core.tools import ToolContext, dispatch, tool_preview, tool_read_file, tool_read_files


def png(largo: int = 4, alto: int = 3, colore: tuple[int, int, int] = (200, 10, 20)) -> bytes:
    def pezzo(tipo: bytes, corpo: bytes) -> bytes:
        return (struct.pack(">I", len(corpo)) + tipo + corpo
                + struct.pack(">I", zlib.crc32(tipo + corpo)))

    righe = (b"\0" + bytes(colore) * largo) * alto
    return (b"\x89PNG\r\n\x1a\n"
            + pezzo(b"IHDR", struct.pack(">IIBBBBB", largo, alto, 8, 2, 0, 0, 0))
            + pezzo(b"IDAT", zlib.compress(righe)) + pezzo(b"IEND", b""))


def pixel(dati: bytes, x: int, y: int) -> tuple[int, ...]:
    """Il colore di un punto, per PNG RGB/RGBA a 8 bit (qualunque filtro)."""
    pos, idat, testa = 8, b"", b""
    while pos < len(dati):
        lungo = int.from_bytes(dati[pos:pos + 4], "big")
        tipo, corpo = dati[pos + 4:pos + 8], dati[pos + 8:pos + 8 + lungo]
        testa = corpo if tipo == b"IHDR" else testa
        idat += corpo if tipo == b"IDAT" else b""
        pos += 12 + lungo
    largo, _alto, _bit, colore = struct.unpack(">IIBB", testa[:10])
    n = {2: 3, 6: 4}[colore]
    grezzo, sopra = zlib.decompress(idat), bytearray(largo * n)
    for riga in range(y + 1):
        inizio = riga * (1 + largo * n)
        filtro, dati_riga = grezzo[inizio], bytearray(grezzo[inizio + 1:inizio + 1 + largo * n])
        for i in range(largo * n):
            a = dati_riga[i - n] if i >= n else 0
            b = sopra[i]
            c = sopra[i - n] if i >= n else 0
            p = a + b - c
            paeth = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            dati_riga[i] = (dati_riga[i] + (0, a, b, (a + b) // 2, paeth)[filtro]) & 255
        sopra = dati_riga
    return tuple(sopra[x * n:x * n + 3])


@pytest.fixture
def ctx(tmp_path: Path) -> ToolContext:
    return ToolContext(workspace=str(tmp_path), vede_immagini=True)


def _tool(nome: str, contenuto: str, n: int = 0) -> list[dict]:
    return [
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"c{n}", "type": "function", "function": {"name": nome, "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": f"c{n}", "name": nome, "content": contenuto},
    ]


def _api(messaggi: list[dict], base: Path | None) -> list[dict]:
    return build_api_messages(messaggi, system_prompt="s", env_header=None, immagini_da=base,
                              budgets=budgets_for(65_536))


# --- riconoscimento ---------------------------------------------------------


def test_riconosce_il_tipo_dai_byte_e_non_dal_nome() -> None:
    assert immagini.riconosci(png(7, 5)) == ("image/png", 7, 5)
    gif = b"GIF89a" + struct.pack("<HH", 9, 8) + b"\0" * 10 + b";"
    assert immagini.riconosci(gif) == ("image/gif", 9, 8)
    jpeg = (b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08"
            + struct.pack(">HH", 30, 40) + b"\0" * 12 + b"\xff\xd9")
    assert immagini.riconosci(jpeg) == ("image/jpeg", 40, 30)


@pytest.mark.parametrize("dati", [
    b"testo", png()[:-20], png().replace(b"IDAT", b"IDAX"), png(9000, 1), b"\xff\xd8\xff\xe0",
    b"RIFF\0\0\0\0WEBP",
])
def test_un_immagine_guasta_non_entra_in_cronologia(dati: bytes) -> None:
    with pytest.raises(immagini.ImmagineNonValida):
        immagini.riconosci(dati)


# --- lettura ----------------------------------------------------------------


def test_read_file_apre_un_immagine_se_il_modello_vede(ctx: ToolContext, tmp_path: Path) -> None:
    (tmp_path / "g.png").write_bytes(png())
    esito = json.loads(tool_read_file(ctx, "g.png"))
    assert (esito["larghezza"], esito["altezza"]) == (4, 3)
    assert (tmp_path / esito["immagine"]).read_bytes() == png()
    assert base64.b64encode(png()).decode() not in json.dumps(esito)
    assert "g.png" in ctx.known_files


def test_senza_vista_resta_un_file_binario_e_lo_si_dice(tmp_path: Path) -> None:
    (tmp_path / "g.png").write_bytes(png())
    esito = json.loads(tool_read_file(ToolContext(workspace=str(tmp_path)), "g.png"))
    assert "binario" in esito["error"]
    assert "non legge le immagini" in esito["hint"]
    assert not (tmp_path / ".deposito").exists()


def test_un_file_che_non_e_un_immagine_torna_un_errore_utile(
    ctx: ToolContext, tmp_path: Path
) -> None:
    (tmp_path / "g.png").write_bytes(b"non sono un png")
    assert "run_command" in json.loads(tool_read_file(ctx, "g.png"))["hint"]


# --- verso il modello -------------------------------------------------------


def test_le_immagini_seguono_il_risultato_che_le_ha_aperte(
    ctx: ToolContext, tmp_path: Path
) -> None:
    (tmp_path / "a.png").write_bytes(png(colore=(1, 1, 1)))
    (tmp_path / "b.png").write_bytes(png(colore=(2, 2, 2)))
    testo = tool_read_files(ctx, [{"filepath": "a.png"}, {"filepath": "b.png"}])
    api = _api([{"role": "user", "content": "guarda"}, *_tool("read_files", testo)], tmp_path)
    attese = [base64.b64encode(png(colore=(n, n, n))).decode() for n in (1, 2)]
    assert api[-1]["images"] == attese
    assert deposit_references(_tool("read_files", testo)) == {
        v["immagine"] for v in json.loads(testo)["files"]
    }


def test_il_file_rigenerato_non_cambia_la_cronologia(ctx: ToolContext, tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(png(colore=(1, 1, 1)))
    messaggi = _tool("read_file", tool_read_file(ctx, "a.png"))
    prima = _api(messaggi, tmp_path)
    (tmp_path / "a.png").write_bytes(png(colore=(9, 9, 9)))
    assert _api(messaggi, tmp_path) == prima


def test_un_modello_che_non_vede_non_riceve_immagini(ctx: ToolContext, tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(png())
    api = _api(_tool("read_file", tool_read_file(ctx, "a.png")), None)
    assert "images" not in api[-1]
    assert immagini.ALLEGATA not in api[-1]["content"]
    assert "rileggi il file" in api[-1]["content"]


def test_le_immagini_vecchie_escono_a_blocchi(ctx: ToolContext, tmp_path: Path) -> None:
    messaggi: list[dict] = []
    allegate = []
    for n in range(9):
        (tmp_path / "a.png").write_bytes(png(colore=(n, n, n)))
        messaggi += _tool("preview", tool_read_file(ctx, "a.png"), n)
        allegate.append(sum(len(m.get("images") or ()) for m in _api(messaggi, tmp_path)))
    assert allegate == [1, 2, 3, 4, 5, 6, 7, 4, 5]


def test_il_testo_di_un_comando_non_allega_niente(ctx: ToolContext, tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(png())
    esito = tool_read_file(ctx, "a.png")
    assert "images" not in _api(_tool("run_command", esito), tmp_path)[-1]
    fuori = esito.replace(".deposito/img-", "../img-")
    assert "images" not in _api(_tool("read_file", fuori), tmp_path)[-1]


def test_sul_filo_openai_le_immagini_diventano_parti() -> None:
    b64 = base64.b64encode(png()).decode()
    messaggi = [{"role": "user", "content": "guarda", "images": [b64]},
                *_tool("read_file", "{}")]
    messaggi[-1]["images"] = [b64]
    corpo = backend_mod.LlamaCppBackend("http://x/v1")._payload(
        messaggi, None, GenParams(model="m"))
    for msg in (corpo["messages"][0], corpo["messages"][-1]):
        assert "images" not in msg
        assert msg["content"][1]["image_url"]["url"] == f"data:image/png;base64,{b64}"
    assert corpo["messages"][-1]["tool_call_id"] == "c0"
    assert messaggi[0]["images"] == [b64]          # l'ingresso non si tocca


def test_su_ollama_le_immagini_dei_tool_vanno_dopo_il_gruppo() -> None:
    gruppo = [*_tool("read_file", "{}", 1), {"role": "tool", "name": "x", "content": "y"}]
    gruppo[1]["images"] = ["AAA"]
    out = backend_mod.to_ollama_messages([*gruppo, {"role": "assistant", "content": "ok"}])
    assert [m["role"] for m in out] == ["assistant", "tool", "tool", "user", "assistant"]
    assert out[3]["images"] == ["AAA"]


def test_llamacpp_legge_la_vista_da_props(monkeypatch: pytest.MonkeyPatch) -> None:
    b = backend_mod.LlamaCppBackend("http://x/v1")
    for props, atteso in (({"modalities": {"vision": True}}, True),
                          ({"modalities": {"vision": False}}, False), ({}, None)):
        monkeypatch.setattr(b, "props", lambda p=props, **k: p)
        assert b.supports_vision("m") is atteso


def test_se_il_server_rifiuta_l_immagine_la_conversazione_continua(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    b = backend_mod.LlamaCppBackend("http://x/v1")
    visti = []

    def finto(payload, should_stop, deadline):
        visti.append(payload["messages"][-1]["content"])
        if isinstance(visti[-1], list):
            raise backend_mod._HTTPFailure(400, "failed to decode image")
        yield "ok"

    monkeypatch.setattr(b, "_openai_attempt", finto)
    messaggi = [{"role": "user", "content": "guarda", "images": ["iVBORw0KGgo="]}]
    assert list(b._tentativo(messaggi, None, GenParams(model="m"), None, 0.0)) == ["ok"]
    assert "ha rifiutato le immagini" in visti[1]


# --- schemi -----------------------------------------------------------------


def test_schermata_compare_solo_a_chi_vede() -> None:
    def azioni(schema: list[dict]) -> list[str]:
        fn = next(t["function"] for t in schema if t["function"]["name"] == "preview")
        return fn["parameters"]["properties"]["action"]["enum"]

    assert "schermata" not in azioni(TOOLS_SCHEMA)
    assert "schermata" in azioni(con_immagini(TOOLS_SCHEMA))


def test_il_dispatch_accetta_la_schermata_e_la_rifiuta_senza_vista(tmp_path: Path) -> None:
    cieco = ToolContext(workspace=str(tmp_path))
    esito = json.loads(dispatch(cieco, "preview", {"action": "schermata", "width": 390}))
    assert "non legge le immagini" in esito["error"]


# --- schermate vere ---------------------------------------------------------


def _browser() -> str | None:
    fissi = [Path("/opt/pw-browsers/chromium")]
    return next((str(p) for p in fissi if p.is_file()), None) or immagini.trova_browser()


@pytest.mark.skipif(_browser() is None, reason="nessun browser per le schermate")
def test_fotografa_una_pagina_con_il_suo_foglio_di_stile(
    ctx: ToolContext, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HARNESS_BROWSER", str(_browser()))
    (tmp_path / "sito").mkdir()
    (tmp_path / "sito/index.html").write_text(
        "<link rel=stylesheet href=/s.css><body><div></div>", encoding="utf-8")
    (tmp_path / "sito/s.css").write_text(
        "body{margin:0;background:#0a0}div{position:fixed;bottom:0;height:20px;width:100%;"
        "background:#00f}", encoding="utf-8")
    esito = json.loads(tool_preview(ctx, "schermata", path="sito/index.html",
                                    width=400, height=300))
    assert "error" not in esito, esito
    assert (esito["larghezza"], esito["altezza"]) == (400, 300)
    dati = (tmp_path / esito["immagine"]).read_bytes()
    assert pixel(dati, 5, 5) == (0, 170, 0)
    # La barra ancorata in fondo si vede, tutta e larga quanto la pagina.
    assert pixel(dati, 5, 279) == (0, 170, 0)
    assert pixel(dati, 5, 281) == pixel(dati, 398, 299) == (0, 0, 255)


@pytest.mark.skipif(_browser() is None, reason="nessun browser per le schermate")
def test_una_pagina_che_vieta_i_riquadri_si_fotografa_lo_stesso(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HARNESS_BROWSER", str(_browser()))
    originale = immagini._ServiCartella.end_headers

    def con_divieto(self) -> None:
        if self.path.startswith("/chiusa"):
            self.send_header("X-Frame-Options", "DENY")
        originale(self)

    monkeypatch.setattr(immagini._ServiCartella, "end_headers", con_divieto)
    (tmp_path / "chiusa.html").write_text("<body style='background:#0a0'>", encoding="utf-8")
    dati = immagini._foto_file(tmp_path, "chiusa.html", 600, 300)
    assert pixel(dati, 300, 150) == (0, 170, 0)


def test_il_server_delle_schermate_non_esce_dalla_cartella(tmp_path: Path) -> None:
    import functools
    import threading

    import httpx

    (tmp_path / "segreto.txt").write_text("no", encoding="utf-8")
    radice = tmp_path / "sito"
    radice.mkdir()
    (radice / "ok.html").write_text("si", encoding="utf-8")
    (radice / ".env").write_text("chiave", encoding="utf-8")
    gestore = functools.partial(immagini._ServiCartella, directory=str(radice))
    with immagini._ServerTemporaneo(("127.0.0.1", 0), gestore) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with httpx.Client(base_url=f"http://127.0.0.1:{server.server_address[1]}",
                          trust_env=False) as c:
            assert c.get("/ok.html").text == "si"
            for via in ("/.env", "/%2e%2e/segreto.txt", "/", "/..%5csegreto.txt"):
                assert c.get(via).status_code == 404, via
        server.shutdown()


@pytest.mark.skipif(shutil.which("Xvfb") is None, reason="serve Xvfb")
def test_fotografa_lo_schermo_finto() -> None:
    schermo = ":173"
    xvfb = subprocess.Popen(["Xvfb", schermo, "-screen", "0", "320x200x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if Path(f"/tmp/.X11-unix/X{schermo[1:]}").exists():
                break
            time.sleep(0.1)
        esito = subprocess.run([sys.executable, "-"], input=immagini.programma_foto_x11(schermo),
                               capture_output=True, text=True, timeout=30)
        assert esito.returncode == 0, esito.stderr
        dati = base64.b64decode(esito.stdout)
        assert immagini.riconosci(dati) == ("image/png", 320, 200)
        assert pixel(dati, 10, 10) == (0, 0, 0)
    finally:
        xvfb.terminate()
        xvfb.wait(10)


def test_il_deposito_pota_anche_le_immagini_ma_non_quelle_citate(tmp_path: Path) -> None:
    nomi = []
    for n in range(3):
        dati = bytes([n]) * 600_000
        nomi.append(deposito.deposita_immagine(tmp_path, f"img-{n:024x}.png", dati))
    assert deposito.pota(tmp_path, 1, protetti=[nomi[0]]) == 2
    assert deposito.percorso_immagine(tmp_path, nomi[0]) is not None
    assert deposito.percorso_immagine(tmp_path, "../x.png") is None
