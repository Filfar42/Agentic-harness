"""Compositore condiviso, con API simulata e JavaScript vero."""

from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")


def test_queue_replay_and_drafts():
    js = quickjs.Context()
    js.eval((Path(__file__).parents[1] / "web/coda.js").read_text(encoding="utf-8"))
    js.eval("""
        const nodes = {}, calls = [];
        const document = {
          createElement() {
            return {children: [], childNodes: [],
              replaceChildren() { this.childNodes = []; },
              appendChild(node) { this.childNodes.push(node); },
              set textContent(value) { this.childNodes = [value]; }};
          },
          getElementById(id) { return nodes[id] || (nodes[id] = this.createElement()); }
        };
        const input = {value: '', dispatchEvent() {}, focus() {}};
        const crypto = {getRandomValues: a => a.fill(calls.length + 1)};
        class Event {}
        const q = creaCoda(input, async (path, body) => {
          calls.push(body);
          return {status: 'queued'};
        }, () => {});
        const actions = nodes['turn-actions'], status = nodes['turn-status'];
        const session = {session_id:'a', turn_id:'one', running:true};
        q.open(session);
        input.value = 'primo';
        nodes['turn-steer'].onclick();
        nodes['turn-steer'].onclick();
        q.event('a', {...calls[0], type:'queued_user'});
    """)
    while js.execute_pending_job():
        pass
    assert js.eval("calls.length === 1 && calls[0].kind === 'steer' && status.hidden")
    js.eval("""
        input.value = 'secondo';
        nodes['turn-follow'].onclick();
        q.event('a', {type:'question'});
        q.event('a', {...calls[1], type:'queue_draft'});
        q.event('a', {type:'done'});
    """)
    while js.execute_pending_job():
        pass
    assert js.eval("calls[1].kind === 'follow_up' && actions.hidden && !status.hidden")
    js.eval("q.open({session_id:'b', running:false})")
    assert js.eval("status.hidden && input.value === ''")
    js.eval("""
        const stopped = {...session, running:false, turn_queue:[calls[1]]};
        q.open(stopped);
        status.childNodes[0].onclick();
        q.open(stopped);
    """)
    assert js.eval("input.value === 'secondo' && status.hidden && calls.length === 2")
