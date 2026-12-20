"""Confronta solo il registro a parità di riassunto e coda. Nessun tool viene eseguito."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import agent, compaction
from core.config import budgets_for
from core.evidenze import mostra_registro, nota_scritture, registro_tool
from server.stato import AppState


def checkpoints(storia):
    registro = []
    for i, m in enumerate(storia):
        if i and m["role"] == "user" and not m.get("hidden"):
            break
        if m["role"] != "summary":
            continue
        fine = next(
            (
                j
                for j in range(i + 1, len(storia))
                if storia[j]["role"] == "assistant" and storia[j]["ts"] > m["ts"]
            ),
            None,
        )
        if fine is None:
            break
        coda = storia[i + 1 : fine]
        registro = registro_tool(registro, storia[m["source_start"] : i], 32768)
        if mostra_registro(registro, coda):
            yield i, storia[:fine], registro


def rigenera(storia, backend, params, destinazione):
    """Usa gli stessi tagli del primo turno, assumendo archivio disponibile."""
    stato = fonte = ""
    registro = []
    risultati = []
    for i, m in enumerate(storia):
        if i and m["role"] == "user" and not m.get("hidden"):
            break
        if m["role"] != "summary":
            continue
        eventi = storia[m["source_start"] : i]
        testo = compaction.trascrizione(eventi)
        if stato:
            precedenti = compaction.limita_stato_attivo(compaction.numera_aperti(stato), fonte)
            testo = (
                "[STATO ATTIVO PRECEDENTE: confronta con i nuovi eventi]\n"
                + precedenti
                + "\n\n[NUOVI EVENTI]\n"
                + testo
            )
        testo = nota_scritture(registro) + testo
        registro = registro_tool(registro, eventi, 32768)
        riassunto = compaction.costruisci_riassunto(testo, backend=backend, params=params)
        if not riassunto:
            raise RuntimeError(f"Riassunto vuoto al checkpoint {i}")
        fonte = m.get("archive_path") or ""
        completo = compaction.stato_attivo(stato, riassunto)
        stato = compaction.limita_stato_attivo(completo, fonte)
        risultati.append({"checkpoint": i, "summary": riassunto, "active_state": stato})
        destinazione.write_text(json.dumps(risultati, indent=2), encoding="utf-8")
        print(i, len(stato), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sessione", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--riassunti", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    state = AppState()
    state.memories = []
    params = state.gen_params()
    params.seed = args.seed
    params.max_tokens = 4096
    schema = [
        t
        for t in state.tools_schema()
        if t["function"]["name"]
        not in {"manage_memory", "preview", "processo", "esplora", "lavoratore", "sculta"}
    ]
    storia = [
        json.loads(line) for line in args.sessione.read_text(encoding="utf-8").splitlines() if line
    ]
    if args.riassunti:
        rigenera(storia, state.backend(), params, args.output)
        return
    risultati = []
    for n, (i, prima, registro) in enumerate(checkpoints(storia)):
        for arm in "AB" if n % 2 == 0 else "BA":
            prefisso = prima.copy()
            prefisso[i] = dict(prima[i], evidenze=registro if arm == "B" else [])
            prompt = agent.build_api_messages(
                prefisso,
                system_prompt=state.system_prompt(),
                env_header=None,
                budgets=budgets_for(params.num_ctx),
            )
            chiamate = []
            for ev in state.backend().stream(prompt, schema, params):
                if ev.kind == "error":
                    raise RuntimeError(ev.text)
                if ev.tool_call:
                    fn = ev.tool_call
                    parametri = json.loads(fn["arguments"])
                    chiamate.append(
                        {
                            "tool": fn["name"],
                            "files": [
                                x.get("filepath")
                                for x in parametri.get("files", [parametri])
                                if x.get("filepath")
                            ],
                            "command": parametri.get("command"),
                        }
                    )
            risultato = {"checkpoint": i, "arm": arm, "chiamate": chiamate}
            print(i, arm, [c["tool"] for c in chiamate], flush=True)
            risultati.append(risultato)
            args.output.write_text(json.dumps(risultati, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
