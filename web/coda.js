// Lo stesso compositore per desktop e telefono. Solo il server decide quando
// un messaggio entra in cronologia. Il replay SSE non invia mai richieste.
function creaCoda(input, post, avvisa) {
  const actions = document.getElementById('turn-actions');
  const status = document.getElementById('turn-status');
  const drafts = new Map();
  const waiting = new Map();
  const recovered = new Set();
  const typed = new Map();
  let session, turn, sending = false;

  function draw() {
    actions.hidden = !turn;
    for (const button of actions.children) button.disabled = sending;
    status.replaceChildren();
    if (waiting.size) {
      const count = [...waiting.values()].filter(item => item.kind === 'steer').length;
      status.textContent = `In attesa · correzioni ${count} · richieste successive ${waiting.size - count}`;
    }
    const saved = drafts.get(session);
    if (saved?.size) {
      const recover = document.createElement('button');
      recover.type = 'button';
      recover.textContent = `Recupera bozze (${saved.size})`;
      recover.onclick = () => {
        input.value = [input.value, ...saved.values()].filter(Boolean).join('\n\n');
        input.dispatchEvent(new Event('input'));
        input.focus();
        for (const key of saved.keys()) recovered.add(key);
        saved.clear();
        draw();
      };
      status.appendChild(recover);
    }
    status.hidden = !status.childNodes.length;
  }

  function draft(id, item) {
    if (!drafts.has(id)) drafts.set(id, new Map());
    const key = item.turn_id + '/' + item.message_id;
    if (!recovered.has(key)) drafts.get(id).set(key, item.text);
  }

  async function send(kind) {
    if (!turn || sending) return;
    const text = input.value.trim();
    if (!text) return input.focus();
    if (text.length > 8192) return avvisa('Massimo 8192 caratteri per messaggio in coda.');
    const message_id = Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
    const item = {session_id: session, turn_id: turn, message_id, text, kind};
    sending = true;
    waiting.set(message_id, item);
    input.value = '';
    input.dispatchEvent(new Event('input'));
    draw();
    try {
      const reply = await post('/api/turn/queue', item);
      if (reply.status === 'delivered') waiting.delete(message_id);
    } catch (error) {
      if (waiting.delete(message_id) || session !== item.session_id) draft(item.session_id, item);
      avvisa(error.message);
    } finally {
      sending = false;
      draw();
    }
  }

  document.getElementById('turn-steer').onclick = () => send('steer');
  document.getElementById('turn-follow').onclick = () => send('follow_up');
  return {
    open(payload) {
      if (session && session !== payload.session_id) {
        typed.set(session, input.value);
        input.value = typed.get(payload.session_id) || '';
        input.dispatchEvent(new Event('input'));
      }
      session = payload.session_id;
      turn = payload.running && !payload.pending ? payload.turn_id : null;
      waiting.clear();
      for (const item of payload.turn_queue || []) {
        if (payload.running) waiting.set(item.message_id, item);
        else draft(session, item);
      }
      draw();
    },
    event(id, event) {
      if (session !== id) {
        session = id;
        waiting.clear();
        turn = null;
      }
      switch (event.type) {
        case 'start': turn = event.turn_id; break;
        case 'queued_user':
          waiting.delete(event.message_id);
          drafts.get(id)?.delete(event.turn_id + '/' + event.message_id);
          break;
        case 'queue_draft':
          waiting.delete(event.message_id);
          draft(id, event);
          break;
        case 'stopping': turn = null; break;
        case 'question':
        case 'done':
          turn = null;
          for (const item of waiting.values()) draft(id, item);
          waiting.clear();
          break;
        default: return;
      }
      draw();
    },
  };
}
