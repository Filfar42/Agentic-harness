"""La prova del riuso del prompt, contro un server finto: non tocca Glimmer."""

from __future__ import annotations

import json
import sys
from itertools import pairwise
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "decisioni"))

import prova_prefisso as pp


def _client(occupato: bool = False) -> tuple[httpx.Client, list[list[dict[str, str]]]]:
    visti: list[list[dict[str, str]]] = []

    def rispondi(r: httpx.Request) -> httpx.Response:
        if r.url.path == "/slots":
            return httpx.Response(200, json=[{"is_processing": occupato}])
        m = json.loads(r.content)["messages"]
        visti.append(m)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": str(len(m))}}], "timings": {"prompt_ms": 10},
            "usage": {"prompt_tokens": 100, "prompt_tokens_details": {"cached_tokens": 80}}})
    return httpx.Client(base_url="http://finto", transport=httpx.MockTransport(rispondi)), visti


def test_la_cronologia_cresce_in_coda_e_la_coda_si_sposta():
    c, visti = _client()
    e = pp.prova(c, "m", 500, 4, "medium")
    turni = visti[:4]
    for a, b in pairwise(turni):
        assert b[: len(a) - 1] == a[:-1] and b[-1] != a[-1]
    assert visti[-1] == turni[-1] and visti[-2] != turni[-1]      # a freddo: la stessa domanda dopo un'altra
    assert e["risposta_uguale"] and e["quota_dalla_cache"] == .8


def test_se_il_server_lavora_non_si_manda_niente():
    c, visti = _client(occupato=True)
    assert not pp.libero(c) and not visti
