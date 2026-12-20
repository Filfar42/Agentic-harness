"""Conta le ripetizioni nelle tracce JSON o JSONL di presenze, senza rieseguire tool."""

import argparse
import ast
import json
import re
import shlex
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _file(m):
    if m["role"] != "tool" or m["name"] not in ("read_file", "read_files"):
        return []
    p = json.loads(m["content"])
    return p.get("files", [p])


def _righe(f):
    inizio = re.match(r"(\d+)-", f.get("range", ""))
    return set(enumerate(f.get("content", "").splitlines(), int(inizio[1]) if inizio else 1))


def _prompt(storia, j, budgets):
    from core.ciclo.messaggi import build_api_messages

    # Le compattazioni successive possono comparire prima del passo nel log.
    prima = [m for m in storia[:j] if m["role"] != "summary" or m["ts"] <= storia[j]["ts"]]
    return build_api_messages(prima, system_prompt="", env_header=None, budgets=budgets)


def replay_monitor(storia, inizio, fine):
    """Confronta le soglie a chiamate fisse. Non simula le risposte agli avvisi."""
    from core.ciclo.avanzamento import Avanzamento, Chiamata, leggi_esito
    from core.ciclo.visibilita import VistaLetture
    from core.config import budgets_for

    budgets = budgets_for(1048576, 32768)
    passi = [
        j
        for j in range(inizio, fine)
        if storia[j]["role"] == "assistant" and not storia[j].get("forzato")
    ]
    esiti = {}
    for versione in ("senza_vista", "con_vista"):
        av = Avanzamento()
        stop = None
        avvisi, recuperi, riorienta = [], [], []
        for i, j in enumerate(passi, 1):
            k = passi[i] if i < len(passi) else fine
            gruppo = [
                Chiamata(
                    m["name"], m.get("args") or {}, m.get("ok", True), leggi_esito(m["content"])
                )
                for m in storia[j + 1 : k]
                if m["role"] == "tool"
            ]
            vista = None
            if versione == "con_vista" and any(
                c.nome in ("read_file", "read_files", "run_command") for c in gruppo
            ):
                vista = VistaLetture.dal_prompt(_prompt(storia, j, budgets))
            if gruppo:
                av.registra_passo(i, gruppo, vista=vista)
            else:
                av.passo_a_vuoto()
            if av.recupero_in_corso:
                recuperi.append(i)
            if av.da_avvisare:
                avvisi.append(i)
                av.avvisato = True
            if av.da_riorientare:
                riorienta.append(i)
                av.riorientato = True
            if av.da_chiudere:
                stop = i
                break
        esiti[versione] = {
            "stop": stop,
            "avvisi": avvisi,
            "riorienta": riorienta,
            "recuperi": recuperi,
            "visibili": av.passi_visibili,
            "fuori_vista": av.passi_fuori_vista,
            "senza_progresso": av.senza_progresso,
        }
    return {"passi": len(passi), **esiti}


def visibilita(storia, fine):
    """Ricostruisce le letture visibili nei dieci passi prima di un 'continua'."""
    from core.config import budgets_for

    budgets = budgets_for(1048576, 32768)
    stats = Counter()
    passi = [j for j in range(fine) if storia[j]["role"] == "assistant"][-10:]
    for j, k in zip(passi, [*passi[1:], fine], strict=False):
        richiesti = [f for m in storia[j:k] for f in _file(m)]
        if not richiesti:
            continue
        api = _prompt(storia, j, budgets)
        viste = defaultdict(set)
        for m in api:
            for f in _file(m):
                if (
                    f.get("content")
                    and not f.get("truncated")
                    and "...troncato..." not in f["content"]
                ):
                    viste[f.get("filepath")].update(_righe(f))
        for f in richiesti:
            stats["richieste"] += 1
            if not f.get("content") or f.get("truncated"):
                stats["escluse"] += 1
                continue
            righe = _righe(f)
            comuni = righe & viste[f["filepath"]]
            stats["integrali"] += int(comuni == righe)
            stats["righe_visibili"] += len(comuni)
            stats["righe_richieste"] += len(righe)
    return dict(stats)


def letture_shell(comando):
    """Solo file letterali di cat e sed -n N,Mp. Ignora loop, glob e script."""
    lexer = shlex.shlex(comando, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return
    parte = []
    for token in [*tokens, ";"]:
        if token not in {";", "|", "||", "&&", "&"}:
            parte.append(token)
            continue
        args, parte = parte, []
        if not args:
            continue
        if args[0] == "cat":
            ambito, files = "intero", args[1:]
        elif (
            args[:2] == ["sed", "-n"] and len(args) > 3 and re.fullmatch(r"\d+(?:,\d+)?p", args[2])
        ):
            ambito, files = args[2], args[3:]
        else:
            continue
        for nome in files:
            if re.fullmatch(r"[\w./][\w./-]*", nome):
                yield nome, ambito


def aperture_script(codice):
    """Conta solo open('percorso') in modalità lettura, senza eseguire il codice."""
    try:
        albero = ast.parse(codice)
    except (SyntaxError, ValueError, RecursionError, TypeError):
        return
    for nodo in ast.walk(albero):
        if not (
            isinstance(nodo, ast.Call)
            and isinstance(nodo.func, ast.Name)
            and nodo.func.id == "open"
            and nodo.args
        ):
            continue
        path = nodo.args[0]
        if not isinstance(path, ast.Constant) or not isinstance(path.value, str):
            continue
        modo = (
            nodo.args[1]
            if len(nodo.args) > 1
            else next((k.value for k in nodo.keywords if k.arg == "mode"), None)
        )
        if modo is None or (isinstance(modo, ast.Constant) and modo.value in ("r", "rt", "rb")):
            yield path.value


def misure(messages, limite=None):
    visti = defaultdict(set)
    comandi = set()
    pytest = set()
    ricerche = set()
    shell = set()
    contatori = Counter(
        dict.fromkeys(
            (
                "passi",
                "compattazioni",
                "letture",
                "riletture",
                "troncate",
                "comandi",
                "errori_comando",
                "comandi_identici",
                "letture_shell",
                "ripetizioni_shell",
                "script",
                "aperture_script",
                "ricerche",
                "ricerche_identiche",
                "pytest",
                "pytest_ripetuti",
                "scritture",
                "riorientamenti",
            ),
            0,
        )
    )
    fine = float("inf")
    for m in messages:
        if m["role"] == "assistant" and not m.get("forzato"):
            if limite and contatori["passi"] >= limite:
                fine = m["ts"]
                break
            contatori["passi"] += 1
        if m.get("rete") == "riorienta":
            contatori["riorientamenti"] += 1
        if m["role"] != "tool":
            continue
        nome = m["name"]
        p = json.loads(m["content"])
        if nome == "script":
            contatori["script"] += 1
            contatori["aperture_script"] += sum(
                1 for _ in aperture_script((m.get("args") or {}).get("code", ""))
            )
        scrive = nome in ("write_file", "edit_file", "edit_files") or (
            nome == "script" and p.get("file_scritti")
        )
        if scrive and m.get("ok"):
            contatori["scritture"] += 1
            comandi.clear()
            pytest.clear()
            ricerche.clear()
            shell.clear()
        if nome == "search_files":
            chiave = json.dumps(m["args"], sort_keys=True)
            contatori["ricerche"] += 1
            contatori["ricerche_identiche"] += int(chiave in ricerche)
            ricerche.add(chiave)
        if nome in ("read_file", "read_files"):
            for f in p.get("files", [p]):
                if f.get("error") or not f.get("filepath"):
                    continue
                contatori["letture"] += 1
                if f.get("status") == "invariato":
                    contatori["riletture"] += 1
                    continue
                if f.get("truncated"):
                    contatori["troncate"] += 1
                    continue
                righe = _righe(f)
                viste = visti[f["filepath"]]
                if righe and righe <= viste:
                    contatori["riletture"] += 1
                viste.update(righe)
        if nome == "run_command":
            cmd = (p.get("command") or (m.get("args") or {}).get("command") or "").strip()
            if not cmd:
                continue
            contatori["comandi"] += 1
            contatori["errori_comando"] += int(m.get("ok") is False)
            contatori["comandi_identici"] += int(cmd in comandi)
            comandi.add(cmd)
            for chiave in letture_shell(cmd):
                contatori["letture_shell"] += 1
                contatori["ripetizioni_shell"] += int(chiave in shell)
                shell.add(chiave)
            for parte in re.split(r"[;|\n]|&&", cmd):
                match = re.fullmatch(r"\s*(?:python3? -m )?pytest(.*)", parte)
                if match:
                    identita = match[1].replace("2>&1", "").strip()
                    contatori["pytest"] += 1
                    contatori["pytest_ripetuti"] += int(identita in pytest)
                    pytest.add(identita)
    # I checkpoint sono inseriti al confine della coda, non in ordine temporale.
    contatori["compattazioni"] = sum(m["role"] == "summary" and m["ts"] < fine for m in messages)
    return dict(contatori)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tracce", type=Path, nargs="+")
    parser.add_argument("--passi", type=int)
    parser.add_argument("--visibilita", action="store_true")
    parser.add_argument("--replay", type=int, help="Riproduci il monitor sui primi N turni")
    args = parser.parse_args()
    for path in args.tracce:
        raw = path.read_text(encoding="utf-8")
        msgs = (
            json.loads(raw)
            if path.suffix == ".json"
            else [json.loads(x) for x in raw.splitlines() if x]
        )
        print(path.name, json.dumps(misure(msgs, args.passi)))
        if args.replay:
            turni = [i for i, m in enumerate(msgs) if m["role"] == "user" and not m.get("hidden")]
            for i, j in enumerate(turni[: args.replay]):
                fine = turni[i + 1] if i + 1 < len(turni) else len(msgs)
                print(i + 1, json.dumps(replay_monitor(msgs, j, fine)))
        if args.visibilita:
            for i, m in enumerate(msgs):
                if (
                    m["role"] == "user"
                    and not m.get("hidden")
                    and m["content"].strip().lower() == "continua"
                ):
                    print(i, json.dumps(visibilita(msgs, i)))
