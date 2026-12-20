"""Referto di una sessione di prova: passi, tool, solleciti, sotto-turni, token.

Uso:
    uv run python scripts/analisi_benchmark.py                  # ultima sessione
    uv run python scripts/analisi_benchmark.py <id-sessione>
    uv run python scripts/analisi_benchmark.py <id> --cartella chat_sessions --out referto.md

Legge ``<id>.jsonl`` (messaggi), ``<id>.telemetry.json`` (chiamate al modello)
e ``<id>.sottoturni.jsonl`` (esploratori, revisori, lavoratori: vedi
``core/tracce.py``). Scrive un referto Markdown su stdout o in ``--out``.

I solleciti dell'harness hanno la chiave ``rete`` dal 16/12/2026 (v2.41.0):
nelle sessioni precedenti compaiono come "senza etichetta".
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, UTC
from pathlib import Path
from typing import Any


def strip_risposta(contenuto: Any) -> str:
    """La risposta senza il pensiero, su una riga."""
    testo = str(contenuto or "").split("</think>")[-1]
    return " ".join(testo.split())


def _jsonl(p: Path) -> list[dict[str, Any]]:
    if not p.exists():
        return []
    out = []
    for riga in p.read_text(encoding="utf-8").splitlines():
        if riga.strip():
            try:
                out.append(json.loads(riga))
            except ValueError:
                continue
    return out


def _esito(contenuto: Any) -> dict[str, Any]:
    if isinstance(contenuto, dict):
        return contenuto
    try:
        v = json.loads(str(contenuto or ""))
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _fallito(nome: str, esito: dict[str, Any], msg: dict[str, Any]) -> bool:
    if msg.get("ok") is False or "error" in esito or "errore" in esito:
        return True
    return nome in ("run_command", "script") and esito.get("esito") not in (None, "ok", "IN CORSO")


def _ora(ts: float | None) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).astimezone().strftime("%H:%M:%S") if ts else "?"


def _chiamate(msgs: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    out = []
    for m in msgs:
        if m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                f = tc.get("function") or tc
                try:
                    args = json.loads(f.get("arguments") or "{}")
                except ValueError:
                    args = {}
                out.append((str(f.get("name")), args if isinstance(args, dict) else {}))
    return out


def tabella_tool(msgs: list[dict[str, Any]]) -> list[str]:
    conta: Counter[str] = Counter()
    falliti: Counter[str] = Counter()
    durata: defaultdict[str, float] = defaultdict(float)
    for m in msgs:
        if m.get("role") != "tool":
            continue
        nome = str(m.get("name"))
        esito = _esito(m.get("content"))
        conta[nome] += 1
        falliti[nome] += _fallito(nome, esito, m)
        durata[nome] += float(m.get("duration_s") or 0)
    righe = ["| tool | chiamate | fallite | secondi |", "|---|---:|---:|---:|"]
    righe += [f"| {n} | {c} | {falliti[n]} | {durata[n]:.1f} |" for n, c in conta.most_common()]
    return righe


def comandi_in_background(msgs: list[dict[str, Any]]) -> list[str]:
    """Quanti comandi sono passati in background e quanto tempo hanno coperto."""
    partiti = sum(1 for m in msgs if m.get("role") == "tool" and m.get("name") == "run_command"
                  and _esito(m.get("content")).get("esito") == "IN CORSO")
    if not partiti:
        return []
    esiti = []
    for m in msgs:
        if m.get("role") == "user" and m.get("rete") == "notifica_comando":
            testo = str(m.get("content") or "")
            corpo = testo.split("Esito:\n", 1)[-1].rsplit("\n</notifica>", 1)[0]
            esiti.append(_esito(corpo))
    secondi = sum(float(e.get("duration_s") or 0) for e in esiti)
    da_rifare = sum(1 for e in esiti if e.get("da_rifare"))
    rossi = sum(1 for e in esiti if e.get("esito") not in (None, "ok"))
    return ["## Comandi in background", "",
            f"- partiti in background: {partiti}; notifiche consegnate: {len(esiti)} "
            f"({rossi} rosse, {da_rifare} con file cambiati durante il comando)",
            f"- secondi di comando coperti dal background: {secondi:.1f}", ""]


def referto(cartella: Path, sid: str) -> str:
    msgs = _jsonl(cartella / f"{sid}.jsonl")
    sotto = _jsonl(cartella / f"{sid}.sottoturni.jsonl")
    tel_p = cartella / f"{sid}.telemetry.json"
    tel = json.loads(tel_p.read_text(encoding="utf-8")) if tel_p.exists() else {}
    out: list[str] = [f"# Referto della sessione {sid}", ""]

    # --- turni --------------------------------------------------------------
    ts = [m.get("ts") for m in msgs if isinstance(m.get("ts"), (int, float))]
    passi = [m for m in msgs if m.get("role") == "assistant"]
    utenti = [m for m in msgs if m.get("role") == "user" and not m.get("hidden")]
    out += ["## In breve", "",
            f"- messaggi dell'utente: {len(utenti)}; passi del modello: {len(passi)}; "
            f"chiamate ai tool: {len(_chiamate(msgs))}",
            f"- dalle {_ora(min(ts) if ts else None)} alle {_ora(max(ts) if ts else None)}"
            + (f" ({(max(ts) - min(ts)) / 60:.1f} min)" if ts else "")]
    for t in tel.get("turn_telemetry") or []:
        q = t.get("qualita") or {}
        out.append(f"- turno: fine `{t.get('turn_reason')}`, {t.get('steps')} passi, "
                   f"verifiche `{q.get('stato', '?')}`"
                   + (f", rosse: {', '.join(map(str, q.get('rosse') or []))[:200]}" if q.get("rosse") else ""))
    out.append("")

    # --- tool ----------------------------------------------------------------
    out += ["## Tool del modello principale", "", *tabella_tool(msgs), ""]
    falliti = []
    for m in msgs:
        if m.get("role") == "tool" and m.get("name") in ("run_command", "script"):
            e = _esito(m.get("content"))
            if _fallito(str(m.get("name")), e, m):
                cmd = str(e.get("command") or (m.get("args") or {}).get("command") or "")[:140]
                out_err = str(e.get("stderr") or e.get("output") or e.get("error") or "")[-160:]
                falliti.append(f"- `{cmd or m.get('name')}` -> {out_err.strip()!r}")
    if falliti:
        out += ["### Comandi falliti", "", *falliti[:25], ""]

    # --- comandi in background (``core/strumenti/attesa.py``) ---------------
    out += comandi_in_background(msgs)

    # --- solleciti ----------------------------------------------------------
    reti: Counter[str] = Counter()
    for m in msgs:
        if m.get("role") == "user" and m.get("hidden") and not m.get("kind"):
            reti[str(m.get("rete") or "senza etichetta")] += 1
    out += ["## Solleciti e note dell'harness", ""]
    out += [f"- {r}: {n}" for r, n in reti.most_common()] or ["- nessuno"]
    out.append("")

    # --- risposte "finali" riaperte (dal 17/12/2026) -------------------------
    # Una risposta con del testo dopo la quale l'harness ha riaperto il turno:
    # l'utente l'ha letta come la fine. Dovrebbero essere rare, perche' i
    # controlli di chiusura girano a piano chiuso, prima del riepilogo.
    riaperte = [m for m in msgs if m.get("role") == "assistant" and m.get("riaperta")]
    out += ["## Risposte finali riaperte", ""]
    out += [f"- {m['riaperta']}: {strip_risposta(m.get('content'))[:120]!r}"
            for m in riaperte] or ["- nessuna"]
    out.append("")

    # --- file ------------------------------------------------------------------
    scritti: Counter[str] = Counter()
    for nome, args in _chiamate(msgs):
        if nome in ("write_file", "edit_file"):
            scritti[str(args.get("filepath"))] += 1
        elif nome == "edit_files":
            for e in args.get("edits") or []:
                if isinstance(e, dict):
                    scritti[str(e.get("filepath"))] += 1
    for m in msgs:
        if m.get("role") == "tool" and m.get("name") == "script":
            for f in _esito(m.get("content")).get("file_scritti") or []:
                if isinstance(f, dict):
                    scritti[str(f.get("filepath") or f.get("path"))] += 1
    if scritti:
        out += ["## File scritti dal modello principale (scritture per file)", ""]
        out += [f"- {f}: {n}" for f, n in sorted(scritti.items())]
        out.append("")

    # --- sotto-turni -------------------------------------------------------
    out += ["## Sotto-turni", ""]
    if not sotto:
        out.append("- nessuno registrato (prima della v2.41.0 non si registravano)")
    for i, s in enumerate(sotto, 1):
        e = s.get("esito") or {}
        tool_figlio = Counter(n for n, _ in _chiamate(s.get("messaggi") or []))
        out.append(f"### {i}. {s.get('tipo')} al passo {s.get('passo_padre')}: "
                   f"{s.get('passi')} passi, {s.get('durata_s')} s")
        out.append("")
        out.append(f"- compito: {str(s.get('compito') or '').strip().splitlines()[0][:200] if s.get('compito') else ''}")
        out.append(f"- tool: {', '.join(f'{n} x{c}' for n, c in tool_figlio.most_common()) or 'nessuno'}")
        for chiave in ("verifica", "file_cambiati", "fuori_perimetro", "file_toccati", "esaurito", "errore"):
            if e.get(chiave):
                out.append(f"- {chiave}: {e[chiave]}")
        testo = e.get("referto") or e.get("rilievi") or ""
        if testo:
            out.append("- " + ("referto" if e.get("referto") else "rilievi") + ":")
            out += ["  > " + r for r in str(testo).strip().splitlines()[:12]]
        comandi = [a.get("command") for n, a in _chiamate(s.get("messaggi") or []) if n == "run_command"]
        if comandi:
            out.append("- comandi:")
            out += [f"  - `{str(c)[:160]}`" for c in comandi[:12]]
        out.append("")
    out.append("")

    # --- modello ---------------------------------------------------------------
    per_scopo: dict[str, Counter[str]] = defaultdict(Counter)
    for t in tel.get("turn_telemetry") or []:
        for scopo, v in ((t.get("totals") or {}).get("by_purpose") or {}).items():
            for k in ("calls", "usage_input_tokens", "usage_output_tokens", "wall_time_ms",
                      "eval_ms", "draft_n", "draft_accepted"):
                per_scopo[scopo][k] += int(v.get(k) or 0)
    if per_scopo:
        out += ["## Chiamate al modello", "",
                "| scopo | chiamate | token in | token out | secondi | tok/s generazione | draft accettati |",
                "|---|---:|---:|---:|---:|---:|---:|"]
        for scopo, c in sorted(per_scopo.items()):
            tps = c["usage_output_tokens"] / (c["eval_ms"] / 1000) if c["eval_ms"] else 0
            dr = f"{100 * c['draft_accepted'] / c['draft_n']:.0f}%" if c["draft_n"] else "-"
            out.append(f"| {scopo} | {c['calls']} | {c['usage_input_tokens']} | {c['usage_output_tokens']} "
                       f"| {c['wall_time_ms'] / 1000:.0f} | {tps:.0f} | {dr} |")
        out.append("")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sessione", nargs="?")
    ap.add_argument("--cartella", default="chat_sessions")
    ap.add_argument("--out")
    a = ap.parse_args()
    cartella = Path(a.cartella)
    sid = a.sessione
    if not sid:
        candidati = sorted(p for p in cartella.glob("*.jsonl") if ".sottoturni" not in p.name)
        if not candidati:
            print(f"Nessuna sessione in {cartella}", file=sys.stderr)
            return 2
        sid = max(candidati, key=lambda p: p.stat().st_mtime).name[: -len(".jsonl")]
    testo = referto(cartella, sid)
    if a.out:
        Path(a.out).write_text(testo, encoding="utf-8")
        print(f"Scritto {a.out}")
    else:
        print(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
