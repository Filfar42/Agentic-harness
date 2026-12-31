"""I nomi dei tool che servono a piu' moduli: schemi, dispatcher, anteprima.

Stanno da soli perche' gli schemi (``schemi.py``) e le implementazioni
(``core/tools.py``) li usano entrambi, e nessuno dei due deve importare
l'altro.
"""

from __future__ import annotations

from .. import sculta as sculta_mod


PREVIEW_TOOL = "preview"
PLAN_TOOL = "manage_plan"
DELEGA_TOOL = "esplora"
WIKI_SEARCH_TOOL = "wiki_search"
NOTES_TOOL = "manage_notes"
WEB_SEARCH_TOOL = "web_search"
WEB_FETCH_TOOL = "web_fetch"
ASK_USER_TOOL = "ask_user_question"
SCULTA_TOOL = sculta_mod.SCULTA_TOOL
