// Caricato prima di app.js (index.html), come impostazioni.js e progetti.js:
// le funzioni qui usano quelle di app.js (state, el, api, $id) solo quando
// vengono chiamate, mai al caricamento. Spezzato da app.js il 07/12/2026
// (punto 10 della review): il pannello di anteprima e la ricarica viva.

// ---------------------------------------------------------------------------
// Anteprima
// ---------------------------------------------------------------------------
//
// Due sorgenti, una sola scheda: un file del workspace (servito da
// /api/preview/file) oppure un'applicazione che l'agente ha avviato dentro la
// sandbox su una porta pubblicata. Per chi guarda sono la stessa cosa -- "fammi
// vedere" -- quindi hanno lo stesso posto e lo stesso gesto per aprirle.

const IMG_EXT = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'avif'];
const FRAME_EXT = ['html', 'htm', 'svg', 'pdf'];

function previewExt(path) {
  const dot = String(path || '').lastIndexOf('.');
  return dot === -1 ? '' : String(path).slice(dot + 1).toLowerCase();
}

function previewUrl(payload) {
  if (!payload) return '';
  if (payload.kind === 'app') {
    return `http://127.0.0.1:${payload.port}${payload.url_path || '/'}`;
  }
  return `/api/preview/file?path=${encodeURIComponent(payload.path)}`;
}

/** L'anteprima dichiarata dal modello (o dedotta da un write_file visuale).
 *
 * Si apre da sola, col file dentro. Quando l'anteprima era un overlay sopra la
 * chat questo sarebbe stato uno strappo \u2014 si stava leggendo, e la pagina
 * spariva \u2014 e infatti allora c'era una scheda da premere nella colonna di
 * destra. Da quando il pannello e' una colonna affiancata non copre niente:
 * la chat si stringe, e chiedere un clic in piu' per vedere una cosa che il
 * modello ha appena detto di voler mostrare era solo un passaggio a vuoto.
 */
function renderPreview(payload, { apri = true } = {}) {
  state.preview = payload || null;
  if (!payload) { closePreview(); return; }
  if (!apri) {
    // Entrare in una conversazione non e' chiedere di vedere qualcosa.
    // L'anteprima memorizzata nella chat e' il ricordo di cosa l'agente
    // mostrava l'ultima volta: riaprirla ad ogni ingresso significava
    // ritrovarsi mezzo schermo occupato da una pagina di ieri, per poi
    // chiuderla a mano ogni volta. Il pannello si apre quando l'agente mostra
    // qualcosa **adesso**, che e' l'unico momento in cui lo si e' chiesto.
    state.previewShown = null;
    closePreview();
    return;
  }
  // Cambio chat con anteprima identica a quella gia' mostrata: niente
  // riapertura dell'iframe (flash bianco + refetch del file). Se nel frattempo
  // da una goccia era stato aperto un altro file, il confronto qui sotto
  // fallisce e l'anteprima della conversazione torna giustamente in primo piano.
  if (JSON.stringify(state.previewShown || null) === JSON.stringify(payload)) return;
  openPreview(payload);
}

/** Mostra un file del workspace nel pannello, senza passare dall'agente.
 *
 * E' cio' che sta dietro al nome di una goccia: il file lo ha appena scritto
 * lui, guardarlo deve costare un clic e non una richiesta.
 */
function openPreviewFile(path) {
  openPreview({ kind: 'text', path, title: path.split('/').pop() });
}

/** Titolo, sottotitolo e link esterno del pannello.
 *
 * Sta in una funzione sua perche' l'indirizzo di una pagina si conosce solo
 * dopo aver chiesto al server: prima si disegna quello che si sa gia', poi si
 * corregge il resto. Scriverlo due volte a mano era il modo per ritrovarsi
 * l'iconcina "apri in una scheda" puntata al vecchio indirizzo.
 */
function aggiornaIntestazione(payload, url) {
  $('#ov-sub').textContent = payload.kind === 'app' ? url : (payload.path || '');
  $('#ov-external').href = url || '#';
}

/** Chiede al server di apparecchiare la cartella e torna l'indirizzo vivo.
 *
 * Null quando il server delle anteprime non c'e' (porta spenta, o tutte
 * occupate): chi chiama ripiega sull'iframe a origine opaca di prima, che
 * mostra la pagina senza storage ne' moduli. Peggio del nuovo, meglio di niente.
 */
async function previewHost(path) {
  try {
    const risposta = await api('/api/preview/host', {
      method: 'POST',
      body: JSON.stringify({ path }),
    });
    return risposta && risposta.url ? risposta : null;
  } catch {
    return null;
  }
}

async function openPreview(payload) {
  if (!payload) payload = state.preview;
  if (!payload) return;
  // Cosa c'e' davvero nel pannello adesso: puo' essere l'anteprima corrente
  // dell'agente oppure un file aperto da una goccia, e "ricarica" deve
  // ricaricare quello che si sta guardando, non l'altro.
  state.previewShown = payload;
  const body = $('#ov-body');
  let url = previewUrl(payload);
  // Cosa deve far scattare la ricarica viva. Per un'applicazione o una pagina
  // e' tutta la cartella servita (un foglio di stile riscritto cambia cio' che
  // si vede); per un .md o un'immagine solo quel file, senno' ogni salvataggio
  // del turno rileggerebbe un documento che non e' cambiato.
  state.previewRoot = payload.kind === 'app' ? (payload.root || '') : null;
  $('#ov-title').textContent = payload.title || payload.path || 'anteprima';
  $('#ov-icon').textContent = payload.kind === 'app'
    ? (payload.mode === 'terminal' ? '\u2b1a' : payload.mode === 'gui' ? '\u25a3' : '\u25b6')
    : '\u25f1';
  state.previewAperta = true;
  // ...ma non per forza visibile adesso: se l'agente apre un'anteprima mentre
  // si sta guardando la schermata di un progetto, il pannello resta
  // fermo e comparira' rientrando in una chat.
  sincronizzaAnteprima();
  aggiornaIntestazione(payload, url);
  body.innerHTML = '<div class="empty" style="padding:16px">Carico\u2026</div>';

  const ext = previewExt(payload.path || '');

  // Applicazioni e documenti che il browser sa gia' rendere vanno in un
  // iframe.
  //
  // Il sandbox di un'anteprima di FILE e' senza allow-same-origin di
  // proposito: quell'HTML lo ha scritto il modello e viene servito da
  // /api/preview/file, cioe' dalla stessa origine delle API dell'harness.
  // Li' allow-scripts e allow-same-origin insieme annullerebbero il sandbox --
  // la pagina potrebbe chiamare le nostre rotte e leggerne le risposte -- e
  // non vanno mai messi nella stessa lista.
  //
  // Un'applicazione e' un'altra cosa: sta su 127.0.0.1:82xx, che e' un'origine
  // **diversa** da quella dell'harness, quindi allow-same-origin non le da'
  // accesso ne' al nostro DOM ne' alle nostre risposte. Le serve per esistere:
  // con l'origine opaca il browser applica il CORS ai moduli ES e alle fetch,
  // e sia noVNC (`core/rfb.js`) sia ttyd (`/token`) vengono rifiutati da
  // 'origin: null'. Misurato in Chromium, non dedotto.
  if (payload.kind === 'app' || FRAME_EXT.includes(ext)) {
    // Una pagina passa dal server delle anteprime: e' li' che la sua cartella
    // e' montata su '/', quindi lo stile, gli script e le immagini si trovano
    // -- e l'origine e' diversa dalla nostra, quindi allow-same-origin non le
    // apre le API dell'harness.
    let stessaOrigine = payload.kind === 'app';
    if (payload.kind !== 'app') {
      const host = await previewHost(payload.path);
      if (host) {
        url = host.url;
        state.previewRoot = host.root || '';
        stessaOrigine = true;
      }
    }
    aggiornaIntestazione(payload, url);
    body.innerHTML = '';
    const frame = el('iframe', 'preview-frame');
    const permessi = ['allow-scripts', 'allow-forms', 'allow-popups', 'allow-modals'];
    if (stessaOrigine) permessi.push('allow-same-origin');
    frame.setAttribute('sandbox', permessi.join(' '));
    frame.src = url;
    body.appendChild(frame);
    return;
  }

  // Da qui in giù si costruisce markup attorno a file **scritti dal modello**
  // (o depositati dall'utente in `raw/`). Il percorso passa da `esc`, il
  // markdown da `markdown()`, e nessuno dei due lascia entrare HTML altrui.
  // Ma la difesa vera non è qui: è che tutto questo lo serve un'ALTRA origine
  // (server/previewhost.py, porta sua, niente cookie, niente CORS) e che
  // l'iframe qui sopra è `sandbox`ato senza `allow-same-origin` quando la
  // pagina non è nostra. Chi tocca questo blocco tenga presente che l'esca è
  // già passata due volte da un confine prima di arrivarci.
  if (IMG_EXT.includes(ext)) {
    body.innerHTML = `<div class="preview-pad"><img class="preview-img" src="${esc(url)}" alt=""></div>`;
    return;
  }

  // Markdown e codice li rende il client, con lo stesso markdown della chat:
  // cosi' un report dell'agente si legge come si legge una sua risposta.
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error('Non riesco a leggere il file.');
    const text = await response.text();
    if (ext === 'md' || ext === 'markdown') {
      body.innerHTML = `<div class="preview-pad markdown">${markdown(text)}</div>`;
    } else {
      body.innerHTML = `<div class="preview-pad"><pre><code>${esc(text)}</code></pre></div>`;
    }
  } catch (error) {
    body.innerHTML = `<div class="error-box" style="margin:16px">${esc(error.message)}</div>`;
  }
}

// ---------------------------------------------------------------------------
// Ricarica viva
// ---------------------------------------------------------------------------
//
// L'agente scrive, l'anteprima si aggiorna. Senza, il pannello mostra la
// versione di due passi fa e si guarda una correzione che "non ha funzionato"
// solo perche' nessuno ha premuto ricarica.
//
// Il segnale ce l'abbiamo gia': i tool_end di write_file/edit_file sono gli
// stessi da cui nascono le gocce dei file. Nessun evento nuovo dal server,
// nessun watcher sul disco -- l'informazione era gia' qui.

let ricaricaVivaTimer = null;

/** Il salvataggio appena arrivato riguarda cio' che si sta guardando? */
function toccaLAnteprima(path) {
  const mostrata = state.previewShown;
  if (!mostrata || !state.previewAperta || !path) return false;
  // Il terminale e lo schermo sono dell'utente: ricaricarli gli butterebbe via
  // quello che ci sta facendo a meta'.
  if (mostrata.mode === 'terminal' || mostrata.mode === 'gui') return false;
  const radice = state.previewRoot;
  if (radice === null || radice === undefined) return path === mostrata.path;
  return radice === '' || path === radice || path.startsWith(radice + '/');
}

/** Rimette in pagina quello che c'e' gia', con il contenuto nuovo.
 *
 * Rassegnare `src` invece di rifare `openPreview` evita il lampo bianco e la
 * seconda richiesta al server delle anteprime: la cartella e' gia' quella
 * giusta, e' cambiato solo cio' che c'e' dentro.
 */
function ricaricaAnteprima() {
  const frame = $('#ov-body iframe');
  if (frame) {
    frame.src = frame.src;
    return;
  }
  openPreview(state.previewShown);
}

function forseRicarica(name, args, content, ok) {
  const file = fileTocca(name, args, content, ok);
  if (!file || !toccaLAnteprima(file.path)) return;
  // Un turno che riscrive sei file di fila e' una ricarica sola: si aspetta
  // che la raffica finisca, senno' si guarda una pagina a meta'.
  clearTimeout(ricaricaVivaTimer);
  ricaricaVivaTimer = setTimeout(ricaricaAnteprima, 400);
}
