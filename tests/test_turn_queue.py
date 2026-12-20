"""Coda con il server vero e il primo passo fermo su una barriera."""

import json
import threading

import pytest

import tests.test_agent_loop as fake
from server.runner import TurnInbox
from core.strumenti import esperimento
from tests.test_server import client, current_session, fake_ollama, read_sse  # noqa: F401


@pytest.fixture
def paused(client, monkeypatch):
    gate = threading.Event()
    entered = threading.Event()
    original = client.server.agent_mod.run_turn

    def run(**kwargs):
        for event in original(**kwargs):
            yield event
            if isinstance(event, client.server.agent_mod.StepStarted):
                entered.set()
                assert gate.wait(10)

    monkeypatch.setattr(client.server.agent_mod, "run_turn", run)
    sid = current_session(client)
    data = client.post("/api/chat", json={"session_id": sid, "prompt": "Leggi hello.py"}).json()
    try:
        assert entered.wait(10)
        yield sid, data["turn_id"], gate
    finally:
        gate.set()


def enqueue(client, paused, name, kind="steer"):
    sid, turn, _ = paused
    return client.post("/api/turn/queue", json={
        "session_id": sid, "turn_id": turn, "kind": kind, "message_id": name, "text": name,
    })


def collect(client, paused):
    sid, _, gate = paused
    gate.set()
    return read_sse(client.get(f"/api/stream/{sid}"))


def test_steer_follow_up_and_timing(client, paused, monkeypatch):
    sid, turn, _ = paused
    monkeypatch.setattr(fake, "SCRIPT", [
        [{"message": {"content": "", "tool_calls": [
            {"function": {"name": "read_file", "arguments": {"filepath": "hello.py"}}},
            {"function": {"name": "read_files", "arguments": {"files": [{"filepath": "hello.py"}]}}},
        ]}}],
        [{"message": {"content": "Ho letto hello.py. Fatto."}}],
    ])
    assert enqueue(client, paused, "dopo1", "follow_up").is_success
    assert enqueue(client, paused, "correzione").is_success
    assert enqueue(client, paused, "correzione").is_success
    assert enqueue(client, paused, "dopo2", "follow_up").is_success
    assert enqueue(client, (sid, "a" * 32, None), "scaduto").status_code == 409
    assert enqueue(client, ("altra", turn, None), "estraneo").status_code == 409
    assert len(client.get(f"/api/sessions/{sid}").json()["turn_queue"]) == 3
    events = collect(client, paused)
    assert [e["text"] for e in events if e["type"] == "queued_user"] == [
        "correzione", "dopo1", "dopo2",
    ]
    assert len({e["turn_id"] for e in events if e["type"] == "start"}) == 3
    assert [e["reason"] for e in events if e["type"] == "done"] == ["completed"]
    replay = read_sse(client.get(f"/api/stream/{sid}"))
    # I campioni di velocità intermedi sono volatili.
    assert [e for e in replay if e["type"] != "metriche"] == [
        e for e in events if e["type"] != "metriche"
    ]
    context = fake._Handler.calls[1]["messages"]
    positions = [i for i, m in enumerate(context) if m.get("content") == "correzione"]
    assert len(positions) == 1
    assert sum(m["role"] == "tool" for m in context[:positions[0]]) == 2
    assert all(m.get("content") != "dopo1" for m in context)
    payload = client.get(f"/api/sessions/{sid}").json()
    first, second, third = payload["turn_telemetry"]
    reads = first["file_reads"]
    assert [e["usage"]["file_reads"] for e in events if e["type"] in ("turn_result", "done")] == [
        reads, second["file_reads"], third["file_reads"],
    ]
    assert reads["calls"] == 2
    assert 0 < reads["wall_ms"] <= first["turn_wall_ms"]
    assert reads["percent"] == round(100 * reads["wall_ms"] / first["turn_wall_ms"], 3)
    assert second["file_reads"]["calls"] == third["file_reads"]["calls"] == 0
    assert payload["stats"]["cruscotto"]["ultimo"]["file_reads"] == third["file_reads"]
    assert enqueue(client, paused, "in_ritardo").status_code == 409


@pytest.mark.parametrize("reason", ["stopped", "awaiting_user"])
def test_interrupted_queue_never_answers_or_restarts(client, paused, monkeypatch, reason):
    sid, _, _ = paused
    monkeypatch.setattr(fake, "SCRIPT", [
        [{"message": {"content": "", "tool_calls": [{"function": {
            "name": "ask_user_question", "arguments": {"question": "Formato?", "options": ["A", "B"]},
        }}]}}],
        [{"message": {"content": "Fatto."}}],
    ])
    assert enqueue(client, paused, "prima").is_success
    assert enqueue(client, paused, "dopo", "follow_up").is_success
    if reason == "stopped":
        assert client.post(f"/api/stop/{sid}").json()["ok"]
    events = collect(client, paused)
    assert [e["text"] for e in events if e["type"] == "queue_draft"] == ["prima", "dopo"]
    assert [e["reason"] for e in events if e["type"] == "done"] == [reason]
    assert not any(e["type"] == "queued_user" for e in events)
    if reason == "awaiting_user":
        assert enqueue(client, paused, "A").status_code == 409
        assert client.post("/api/answer", json={"session_id": sid, "answer": "A"}).is_success
        resumed = read_sse(client.get(f"/api/stream/{sid}"))
        assert not any(e["type"] == "queued_user" for e in resumed)
    assert not any(m.get("queue_kind") for m in client.server.STATE.messages(sid))


def test_duplicate_after_delivery_and_close():
    inbox = TurnInbox()
    args = (inbox.turn_id, "id", "steer", "prova")
    assert inbox.enqueue(*args) == "queued"
    inbox.delivered(inbox.pending()[0])
    assert inbox.finish(True) is None
    assert inbox.enqueue(*args) == "delivered"
    with pytest.raises(ValueError):
        inbox.enqueue(inbox.turn_id, "altro", "follow_up", "prova")


def test_steer_during_final_text_uses_same_turn(client, paused, monkeypatch):
    monkeypatch.setattr(fake, "SCRIPT", [
        [{"message": {"content": "Il risultato è pronto."}}],
        [{"message": {"content": "Ho applicato il vincolo."}}],
    ])
    assert enqueue(client, paused, "vincolo").is_success
    events = collect(client, paused)
    assert len([e for e in events if e["type"] == "start"]) == 1
    assert [e["text"] for e in events if e["type"] == "queued_user"] == ["vincolo"]
    assert any(m.get("content") == "vincolo" for m in fake._Handler.calls[1]["messages"])


def test_experiment_reaches_model_without_writing(client, monkeypatch):
    settings = client.server.STATE.settings
    settings["sandbox"] = "host"
    assert "prova_patch" not in {t["function"]["name"] for t in client.server.STATE.tools_schema()}
    settings["sandbox"] = "docker"
    assert "prova_patch" not in {t["function"]["name"] for t in client.server.STATE.tools_schema()}
    settings["prova_patch"] = True
    source = client.workspace / "hello.py"
    source.write_text("a=0\n", encoding="utf-8")
    (client.workspace / "test_hello.py").write_text("def test_a(): assert True\n", encoding="utf-8")

    def check(root, *_):
        assert root != client.workspace
        return {"test_a": "passed" if "a=1" in (root / "hello.py").read_text() else "failed"}

    monkeypatch.setattr(esperimento, "_pytest", check)
    monkeypatch.setattr(fake, "SCRIPT", [
        [{"message": {"content": "", "tool_calls": [{"function": {
            "name": "prova_patch", "arguments": {
                "test": "test_hello.py",
                "edits": [{"filepath": "hello.py", "old_string": "a=0", "new_string": "a=1"}],
            },
        }}]}}],
        [{"message": {"content": "Confermata la prima ipotesi nella copia."}}],
    ])
    sid = current_session(client)
    client.post("/api/chat", json={"session_id": sid, "prompt": "Prova la correzione di hello.py"})
    events = read_sse(client.get(f"/api/stream/{sid}"))
    assert any(e["type"] == "tool_end" and e["name"] == "prova_patch" and e["ok"] for e in events)
    message = next(m for m in fake._Handler.calls[1]["messages"] if m["role"] == "tool")
    assert json.loads(message["content"])["minima_confermata"] == [1]
    assert source.read_text(encoding="utf-8") == "a=0\n"


def test_failed_follow_up_save_returns_draft(client, paused, monkeypatch):
    state = client.server.STATE
    save = state.save

    def fail_on_follow_up(sid, **kwargs):
        if state.messages(sid)[-1].get("queue_kind") == "follow_up":
            raise OSError("disco pieno")
        return save(sid, **kwargs)

    monkeypatch.setattr(state, "save", fail_on_follow_up)
    assert enqueue(client, paused, "secondo", "follow_up").is_success
    events = collect(client, paused)
    assert [e["reason"] for e in events if e["type"] == "done"] == ["persistence_error"]
    assert [e["text"] for e in events if e["type"] == "queue_draft"] == ["secondo"]
    assert not any(m.get("queue_kind") for m in state.messages(paused[0]))


@pytest.mark.parametrize("when", ["read_file", "write_file", "follow_up"])
def test_steering_before_dispatch_preserves_tool_pairs(client, monkeypatch, when):
    """Correzione durante una lettura o dopo il diario ma prima della scrittura."""
    agent = client.server.agent_mod
    gate, reached = threading.Event(), threading.Event()
    original = agent.run_turn

    def run(**kwargs):
        for event in original(**kwargs):
            yield event
            if isinstance(event, agent.ToolStarted) and event.name == (
                "write_file" if when == "write_file" else "read_file"
            ):
                reached.set()
                assert gate.wait(10)

    monkeypatch.setattr(agent, "run_turn", run)
    monkeypatch.setattr(fake, "SCRIPT", [
        [{"message": {"content": "", "tool_calls": [
            {"function": {"name": "read_file", "arguments": {"filepath": "hello.py"}}},
            {"function": {"name": "write_file", "arguments": {"filepath": "mobile.txt", "content": "x"}}},
            {"function": {"name": "read_file", "arguments": {"filepath": "mobile.txt"}}},
        ]}}],
        [{"message": {"content": "Ho terminato il controllo."}}],
    ])
    sid = current_session(client)
    start = client.post("/api/chat", json={"session_id": sid, "prompt": "Crea mobile.txt"}).json()
    try:
        assert reached.wait(10)
        kind = "follow_up" if when == "follow_up" else "steer"
        assert enqueue(client, (sid, start["turn_id"], gate), "vincolo", kind).is_success
    finally:
        gate.set()
    events = read_sse(client.get(f"/api/stream/{sid}"))
    assert (client.workspace / "mobile.txt").exists() == (when == "follow_up")
    messages = client.server.STATE.messages(sid)
    calls = next(m["tool_calls"] for m in messages if m.get("tool_calls"))
    tools = [m for m in messages if m["role"] == "tool"]
    assert [t["tool_call_id"] for t in tools] == [c["id"] for c in calls]
    assert len(tools) == 3 and tools[0]["ok"]
    assert messages.index(tools[-1]) < next(i for i, m in enumerate(messages) if m.get("queue_kind"))
    if kind == "steer":
        for result in tools[1:]:
            assert json.loads(result["content"])["error_code"] == "steering_pending"
        final = next(e for e in events if e["type"] == "done")
        assert final["telemetry"]["tools_deferred_by_steering"] == 2
        assert final["telemetry"]["file_reads"]["calls"] == 1
        assert any(e["type"] == "note" and "write_file" in e["message"] for e in events)
