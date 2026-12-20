"""Confronto a parità di prompt e passi, in una copia Docker del benchmark."""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import agent, prompts, sandbox, tools
from server.stato import AppState


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("arm", help="Etichetta della traccia, esegue il codice presente su disco")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--steps", type=int, default=60)
    parser.add_argument(
        "--percorso-stabile",
        action="store_true",
        help="Mostra nel prompt /work, il percorso reale nel container",
    )
    args = parser.parse_args()
    if not args.arm.replace("-", "").replace("_", "").isalnum():
        parser.error("Usa solo lettere, cifre, trattini e trattini bassi per la traccia")
    esegui(args)


def esegui(args, prepara=None):
    """Un turno isolato. Le sonde possono impostare una cronologia iniziale."""
    state = AppState()
    state.memories = []
    with tempfile.TemporaryDirectory(prefix="presenze-") as tmp:
        ws = Path(tmp).resolve()
        shutil.copytree(args.base / "modello", ws, dirs_exist_ok=True)
        state.settings.update(
            workspace_dir=str(ws), sandbox="docker", progetti=[], profilo_agente="capace"
        )
        schema = [
            t
            for t in state.tools_schema()
            if t["function"]["name"]
            not in {"manage_memory", "preview", "processo", "esplora", "lavoratore", "sculta"}
        ]
        names = [t["function"]["name"] for t in schema]
        ctx = tools.ToolContext(
            workspace=str(ws),
            sandbox="docker",
            sandbox_network=False,
            docker_image=state.settings["docker_image"],
            tool_consentiti=frozenset(names),
        )
        params = state.gen_params()
        params.seed = args.seed
        messages = [
            {"role": "user", "content": (args.base / "PROMPT.md").read_text(encoding="utf-8")}
        ]
        if prepara:
            prepara(ws, ctx, messages)
        storico = list(messages) if prepara else []
        preesistenti = {id(m) for m in storico}
        out = Path(tempfile.gettempdir()) / f"presenze-{args.arm}.json"
        env = prompts.build_env_header(str(ws), tool_names=names, sandbox="docker")
        if args.percorso_stabile:
            env = env.replace(f"working_directory: {ws}", "working_directory: /work", 1)
        print(out, params)
        try:
            for ev in agent.run_turn(
                backend=state.backend(),
                params=params,
                tools_schema=schema,
                tool_ctx=ctx,
                ui_messages=messages,
                system_prompt=state.system_prompt(),
                env_header=env,
                max_steps=args.steps,
                profilo="capace",
                plan_gate=False,
                auto_preview=False,
                abilita_delega=False,
                memoria_progetto=False,
                compact_max_tokens=32768,
                soglia=0.75,
            ):
                if isinstance(
                    ev,
                    (
                        agent.StepStarted,
                        agent.TurnFinished,
                        agent.AgentError,
                        agent.HistoryCompacted,
                    ),
                ):
                    print(type(ev).__name__, getattr(ev, "step", ""), getattr(ev, "reason", ""))
                    nuovi = [m for m in messages if id(m) not in preesistenti]
                    out.write_text(json.dumps(nuovi), encoding="utf-8")
                    if isinstance(ev, agent.AgentError):
                        print(ev)
                    if isinstance(ev, agent.TurnFinished):
                        esito = {
                            "fine": ev.reason,
                            "passi": ev.steps,
                            "verifiche": ev.qualita.get("stato"),
                            "letture": ev.telemetry.get("file_reads"),
                            "monitor": ev.telemetry.get("monitor_letture"),
                            "durata_ms": ev.telemetry.get("turn_wall_ms"),
                        }
                        out.with_suffix(".esito.json").write_text(
                            json.dumps(esito), encoding="utf-8"
                        )
                if isinstance(ev, agent.ToolFinished):
                    print(ev.name, ev.ok)
        finally:
            sandbox.stop(ws)


if __name__ == "__main__":
    main()
