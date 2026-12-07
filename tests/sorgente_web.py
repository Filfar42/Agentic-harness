"""Il sorgente JavaScript della pagina desktop, com'e' caricato dal browser.

``web/app.js`` e' stato spezzato in piu' file (``prontezza.js``,
``anteprima.js``), caricati prima di lui da ``index.html``. Un test che cerca
una funzione della pagina la cerca qui, non in un file solo: cosi' spostare
codice fra i file non rompe test che non hanno niente di rotto.
"""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def script_della_pagina() -> list[Path]:
    """I file js locali di ``index.html``, nell'ordine di caricamento."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    return [WEB / nome for nome in re.findall(r'<script src="/static/([\w.-]+\.js)"', html)]


def js_della_pagina() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in script_della_pagina())
