// Caricato prima di app.js (index.html), come impostazioni.js e progetti.js:
// le funzioni qui usano quelle di app.js (state, el, api, $id) solo quando
// vengono chiamate, mai al caricamento. Spezzato da app.js il 07/12/2026
// (punto 10 della review): la schermata di benvenuto con i controlli dell'ambiente.

// ---------------------------------------------------------------------------
// Prontezza dell'ambiente
// ---------------------------------------------------------------------------
//
// "Workspace pronto" era una speranza, non una verifica: la scritta compariva
// appena la pagina si apriva, con Ollama magari spento e Docker mai avviato. A
// scoprirlo era il primo messaggio dell'utente, sotto forma di errore dentro
// una tendina a metà turno.

const CHECK_ICON = { ok: '\u25cf', warn: '\u25d0', error: '\u25cf' };
const CHECK_ACTIONS = {
  docker: { label: 'Avvia Docker', run: () => runPrep('/api/prep/docker', 'Avvio Docker…') },
  image: { label: 'Costruisci l\'immagine', run: () => runPrep('/api/prep/image', 'Costruisco l\'immagine…') },
  // La sezione giusta, non la prima: dal server spento si arriva a
  // "Modello e server", dai comandi senza recinto a "Sandbox".
  settings: { label: 'Apri le impostazioni', run: (check) => impApri(check === 'docker' ? 'sandbox' : 'server') },
  workspace: { label: 'Scegli la cartella', run: () => browseWorkspace() },
};

function welcomeHtml() {
  const info = state.readiness;
  if (!info) {
    return '<div class="welcome"><h3>Controllo l\'ambiente…</h3>'
      + '<p>Verifico il server dei modelli, Docker e l\'immagine del progetto.</p></div>';
  }

  const rotti = info.checks.filter((c) => c.state === 'error');
  const avvisi = info.checks.filter((c) => c.state === 'warn');

  if (!rotti.length && !avvisi.length) {
    return '<div class="welcome"><h3>Workspace pronto</h3>'
      + '<p>Chiedi di ispezionare il progetto, scrivere codice o eseguire i test.<br>'
      + 'L\'agente lavora direttamente sui file della cartella.</p></div>';
  }

  const titolo = rotti.length ? 'Manca qualcosa' : 'Pronto, con qualche riserva';
  const righe = [...rotti, ...avvisi].map((c) => {
    const azione = CHECK_ACTIONS[c.action];
    return `<div class="check ${c.state}">`
      + `<span class="check-dot">${CHECK_ICON[c.state]}</span>`
      + `<span class="check-text"><b>${esc(c.label)}</b>${esc(c.detail) ? ' — ' + esc(c.detail) : ''}</span>`
      + (azione ? `<button class="mini-btn check-btn" data-action="${esc(c.action)}" data-check="${esc(c.id)}">${esc(azione.label)}</button>` : '')
      + '</div>';
  }).join('');

  return `<div class="welcome"><h3>${titolo}</h3><div class="checks">${righe}</div>`
    + `<p class="check-foot">${rotti.length
        ? 'Puoi scrivere lo stesso, ma il primo turno fallirà su questo.'
        : 'Si può lavorare: quello che manca peggiora il risultato, non lo impedisce.'}</p></div>`;
}

function bindWelcome() {
  $$('.check-btn').forEach((btn) => {
    btn.onclick = () => CHECK_ACTIONS[btn.dataset.action]?.run(btn.dataset.check);
  });
}

async function runPrep(path, messaggio) {
  try {
    await api(path, { method: 'POST' });
    toast(messaggio);
    refreshReadiness();
  } catch (error) { toast(error.message); }
}

async function refreshReadiness() {
  try {
    const info = await api('/api/readiness');
    state.readiness = info;
    const welcome = $('.welcome');
    if (welcome) {
      welcome.outerHTML = welcomeHtml();
      bindWelcome();
    }
    // Si continua a chiedere solo finché c'è un lavoro in corso: un polling
    // perenne su una pagina aperta tutto il giorno è traffico per niente.
    const lavorando = Object.values(info.jobs || {}).some((j) => j.state === 'running');
    clearTimeout(refreshReadiness._t);
    if (lavorando) {
      refreshReadiness._t = setTimeout(refreshReadiness, 2500);
    } else if (state.prepWasRunning) {
      const rotti = info.checks.filter((c) => c.state === 'error');
      toast(rotti.length ? `Ancora da sistemare: ${rotti[0].label}` : 'Ambiente pronto.');
    }
    state.prepWasRunning = lavorando;
  } catch { /* non critico: la schermata resta com'è */ }
}
