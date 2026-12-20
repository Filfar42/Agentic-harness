"""Sonde dal vivo prima dei primi tre arresti della sessione Presenze."""

import argparse
import hashlib
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from benchmark_presenze import agent, esegui, tools
from misure_presenze import misure, replay_monitor
from core.ciclo.avanzamento import Avanzamento, Chiamata, leggi_esito
from core.ciclo.stato import StatoTurno


class SenzaVista(Avanzamento):
    """Controllo a contatori attivi, senza la classificazione del prompt."""

    def registra_passo(self, passo, chiamate, **_):
        return super().registra_passo(passo, chiamate)


def prefisso(storia, turno):
    utenti = [j for j, m in enumerate(storia) if m["role"] == "user" and not m.get("hidden")]
    a, b = utenti[turno - 1 : turno + 1]
    passi = [j for j in range(a, b) if storia[j]["role"] == "assistant"]
    if len(passi) != (161, 52, 36)[turno - 1]:
        raise ValueError("La sessione non corrisponde alla traccia Presenze")
    # Prima del primo avviso anticipato o recupero nella serie finale.
    taglio = passi[(151, 46, 34)[turno - 1]]
    return a, [
        m for m in storia[:taglio] if m["role"] != "summary" or m["ts"] <= storia[taglio]["ts"]
    ]


def ripristina(base, ws, ctx, messaggi):
    # Nessun comando della sessione è rieseguito. Copia solo i file con digest verificato.
    modificati = {}
    for m in messaggi:
        if m["role"] != "tool" or not m.get("ok"):
            continue
        if m["name"] == "manage_plan":
            esito = leggi_esito(tools.tool_manage_plan(ctx, **m["args"]))
            if "error" in esito:
                raise ValueError(esito["error"])
        if m["name"] in ("write_file", "edit_file", "edit_files"):
            dati = leggi_esito(m["content"])
            for f in dati.get("files", [dati]):
                modificati[f["filepath"]] = f["sha256"]
    progetto = (base / "progetto").resolve()
    for nome, sha in modificati.items():
        sorgente, dest = (progetto / nome).resolve(), (ws / nome).resolve()
        if not sorgente.is_relative_to(progetto) or not dest.is_relative_to(ws):
            raise ValueError(nome)
        raw = sorgente.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"Il file {nome} non coincide più con il checkpoint")
        dest.write_bytes(raw)


def prova(args, turno, prima):
    storia = [json.loads(r) for r in args.sessione.read_text(encoding="utf-8").splitlines() if r]
    inizio, messaggi = prefisso(storia, turno)
    av = SenzaVista() if prima else Avanzamento()
    passo = 0
    for m in messaggi[inizio:]:
        if m["role"] == "assistant":
            passo += 1
        if m["role"] == "tool":
            c = Chiamata(m["name"], m.get("args") or {}, m["ok"], leggi_esito(m["content"]))
            av.registra_passo(passo, [c])
        if m.get("rete") in ("rilettura", "ripetizione", "stallo", "oscillazione"):
            av.avvisato = True
        if m.get("rete") == "riorienta":
            av.riorientato = True
    if av.passi != passo or av.senza_progresso != (0, 4, 8)[turno - 1]:
        raise ValueError((av.passi, passo, av.senza_progresso))

    def prepara(ws, ctx, messages):
        ripristina(args.base, ws, ctx, messaggi)
        messages[:] = messaggi

    args.arm = f"ripresa-{turno}-" + ("prima" if prima else "dopo")
    args.steps = 12 - av.senza_progresso
    args.percorso_stabile = True
    print(args.arm, passo, av.senza_progresso, flush=True)
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(agent, "StatoTurno", new=lambda **kw: StatoTurno(avanzamento=av, **kw))
        )
        if prima:
            stack.enter_context(
                patch.object(agent.VistaLetture, "limita_cache", new=lambda *_: None)
            )
        esegui(args, prepara)


def confronta(sessione):
    """Solo aggregati. Per le ripartenze conta le righe già viste nel turno originale."""
    storia = [json.loads(r) for r in sessione.read_text(encoding="utf-8").splitlines() if r]
    utenti = [j for j, m in enumerate(storia) if m["role"] == "user" and not m.get("hidden")]
    risultati = {"monitor": {}, "riprese": [], "replay": []}
    for turno in range(4):
        storico = []
        etichetta = "monitor"
        coppia = {}
        if turno:
            etichetta = f"ripresa-{turno}"
            inizio, messaggi = prefisso(storia, turno)
            storico = messaggi[inizio:]
            risultati["riprese"].append(coppia)
            risultati["replay"].append(replay_monitor(storia, inizio, utenti[turno]))
        else:
            risultati["monitor"] = coppia
        prima = misure(storico)
        for versione in ("prima", "dopo"):
            p = Path(tempfile.gettempdir()) / f"presenze-{etichetta}-{versione}.json"
            esito = json.loads(p.with_suffix(".esito.json").read_text(encoding="utf-8"))
            nuovi = json.loads(p.read_text(encoding="utf-8"))
            totali = misure(storico + nuovi)
            delta = {k: v - prima[k] for k, v in totali.items()}
            if delta["passi"] != esito["passi"]:
                raise ValueError(f"Traccia incompleta o passi senza messaggio in {p}")
            coppia[versione] = {
                "fine": esito["fine"],
                "verifiche": esito["verifiche"],
                "monitor_letture": esito["monitor"],
                **delta,
            }
    return risultati


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("sessione", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--turni", type=int, nargs="+", choices=(1, 2, 3), default=[1, 2, 3])
    parser.add_argument(
        "--misure", action="store_true", help="Leggi le otto tracce, senza chiamare il modello"
    )
    args = parser.parse_args()
    if args.misure:
        print(json.dumps(confronta(args.sessione), indent=2))
        raise SystemExit
    for turno in args.turni:
        for prima in (turno % 2 == 1, turno % 2 == 0):
            prova(args, turno, prima)
