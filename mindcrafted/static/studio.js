'use strict';
const $ = id => document.getElementById(id);
const el = (tag, text, className) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (className) n.className = className; return n; };
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const SAMPLE = `# La vida en el bosque

## Quién es quién en el bosque

La encina es un productor porque fabrica su alimento con la luz del sol.
El musgo es un productor porque fabrica su alimento con agua y luz.
El ciervo es un consumidor porque se alimenta de plantas.
El lobo es un consumidor porque se alimenta de otros animales.
El hongo es un descomponedor porque recicla la materia muerta.
La lombriz es un descomponedor porque devuelve nutrientes al suelo.

El lobo depende del ciervo. El ciervo depende de la hierba. La hierba depende de la luz solar.

## El viaje del agua

El ciclo del agua es un proceso con varias etapas:

1. Evaporación del mar
2. Condensación en nubes
3. Precipitación en la montaña
4. Escorrentía hacia los ríos
5. Infiltración en el suelo
`;
let source = {}, content = null, server = {has_api_key: false};

async function call(url, options) {
  let response;
  try { response = await fetch(url, options); }
  catch { throw Error('No hay conexión con MindCrafted. Comprueba que el programa sigue abierto.'); }
  const data = (response.headers.get('content-type') || '').includes('json') ? await response.json() : {};
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Algo no salió bien. Inténtalo de nuevo.');
  return data;
}
const post = (url, body) => call(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});

function show(stage) {
  const order = ['material', 'review', 'build'];
  order.forEach((name, i) => {
    $('stage-' + name).hidden = name !== stage;
    const step = $('step-' + (i + 1));
    step.toggleAttribute('aria-current', name === stage);
    if (name === stage) step.setAttribute('aria-current', 'step');
    step.classList.toggle('done', i < order.indexOf(stage));
  });
  $('assistant').hidden = stage === 'build';
  document.querySelector('.hero').hidden = stage !== 'material';
  if (stage !== 'material') $('h-' + stage).focus();
}
function status(id, text, kind = '') { $(id).textContent = text; $(id).className = 'status ' + kind; }

// 1 · Material
const TYPES = {pdf: '/api/import-pdf', pptx: '/api/import-pptx', txt: '/api/import-text', md: '/api/import-text', markdown: '/api/import-text'};
async function importFile(file) {
  if (!file) return;
  const kind = file.name.toLowerCase().split('.').pop();
  if (!TYPES[kind]) return status('file-status', kind === 'ppt' ? 'Ese PowerPoint es de un formato antiguo. Guárdalo como .pptx y súbelo otra vez.' : 'Ese tipo de archivo no nos sirve. Usa PDF, .pptx, .txt o .md.', 'bad');
  if (!file.size) return status('file-status', 'El archivo está vacío.', 'bad');
  if (file.size > 25 * 1024 * 1024) return status('file-status', 'El archivo pesa más de 25 MB. Sube solo el tema que estás estudiando.', 'bad');
  status('file-status', `Leyendo «${file.name}»…`);
  $('file').disabled = true;
  try {
    const data = await call(`${TYPES[kind]}?filename=${encodeURIComponent(file.name)}`, {method: 'POST', headers: {'Content-Type': kind === 'pdf' ? 'application/pdf' : 'application/octet-stream'}, body: file});
    $('notes').value = data.markdown;
    source = {name: data.filename, pageMap: data.pageMap, pagesWithoutText: data.pagesWithoutText, truncated: data.truncated, text: data.markdown};
    const size = data.pages ? plural(data.pages, 'página', 'páginas') : data.slides ? plural(data.slides, 'diapositiva', 'diapositivas') : 'Texto';
    status('file-status', `${size} de «${data.filename}». Puedes corregir el texto antes de seguir.`, 'good');
  } catch (error) { status('file-status', error.message, 'bad'); }
  finally { $('file').disabled = false; $('file').value = ''; }
}
$('file').addEventListener('change', e => importFile(e.target.files[0]));
for (const name of ['dragenter', 'dragover', 'dragleave', 'drop']) $('drop').addEventListener(name, e => {
  e.preventDefault(); $('drop').classList.toggle('over', name === 'dragenter' || name === 'dragover');
  if (name === 'drop') importFile(e.dataTransfer.files[0]);
});
$('use-sample').addEventListener('click', () => { $('notes').value = SAMPLE; source = {}; status('file-status', 'Ejemplo listo. Pulsa «Revisar mis apuntes».', 'good'); $('review').focus(); });

// 2 · Review
function citation(ref) {
  const box = document.createDocumentFragment();
  box.append(el('blockquote', ref.quote), el('cite', ref.page ? `${ref.lesson}, página ${ref.page}` : ref.lesson));
  return box;
}
function renderReview(review) {
  const {adventure} = review;
  $('review-summary').textContent = adventure.possible
    ? `Tus apuntes dan para ${plural(adventure.challenges, 'reto', 'retos')} en ${plural(adventure.regions, 'lugar', 'lugares')}. Comprueba que las frases son correctas: el juego las tomará como ciertas.`
    : 'Todavía no hay suficiente para construir una aventura.';
  $('review-limits').replaceChildren();
  if (review.limitations.length) {
    const box = el('div', undefined, 'limits'), list = el('ul');
    list.append(...review.limitations.map(text => el('li', text))); box.append(el('strong', 'Ten en cuenta'), list); $('review-limits').append(box);
  }
  $('review-goals').replaceChildren(...review.objectives.map(goal => {
    const item = el('li'), more = el('details'), summary = el('summary', 'Ver de dónde sale');
    more.append(summary, ...goal.evidence.map(citation));
    item.append(el('b', goal.text), el('p', `${goal.challenge.title}: ${goal.challenge.action} Dificultad ${goal.complexity}.`), more);
    return item;
  }));
  if (!review.objectives.length) $('review-goals').append(el('li', 'Aún nada. Añade ejemplos o pasos y vuelve a revisar.'));
  const defined = new Map(review.definitions.map(d => [d.term.toLowerCase(), d.text]));
  const concepts = new Map(review.concepts.map(c => [c.label.toLowerCase(), {label: c.label, text: c.definition}]));
  for (const d of review.definitions) if (!concepts.has(d.term.toLowerCase())) concepts.set(d.term.toLowerCase(), {label: d.term, text: d.text});
  $('count-concepts').textContent = concepts.size;
  $('review-concepts').replaceChildren(...[...concepts].slice(0, 60).map(([key, c]) => {
    const box = el('div'); box.append(el('dt', c.label)); const text = c.text || defined.get(key); if (text) box.append(el('dd', text)); return box;
  }));
  $('count-relations').textContent = review.relations.length;
  $('review-relations').replaceChildren(...review.relations.slice(0, 120).map(r => { const item = el('li'); item.append(citation(r.ref)); return item; }));
  $('create').disabled = !adventure.possible && !aiReady();
}
async function review() {
  const markdown = $('notes').value;
  if (!markdown.trim()) { status('file-status', 'Primero sube un archivo o escribe tus apuntes.', 'bad'); $('notes').focus(); return; }
  const same = source.text === markdown, button = $('review');
  button.disabled = true; button.textContent = 'Leyendo…';
  try {
    const data = await post('/api/v2/analyze', {markdown, hasAi: aiReady(), name: source.name, truncated: source.truncated, ...(same ? {pageMap: source.pageMap, pagesWithoutText: source.pagesWithoutText} : {})});
    content = data.content; $('title').value = content.course.title; renderReview(data.review); show('review');
  } catch (error) { status('file-status', error.message, 'bad'); }
  finally { button.disabled = false; button.textContent = 'Revisar mis apuntes'; }
}
$('review').addEventListener('click', review);
$('back').addEventListener('click', () => { show('material'); $('notes').focus(); });

// 3 · Build
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
async function create() {
  content.course.title = $('title').value.trim() || 'Mi aventura'; content.course.difficulty = $('difficulty').value;
  show('build'); $('bar').value = 5; $('bar').hidden = false; $('build-hint').hidden = false;
  $('h-build').textContent = 'Construyendo tu aventura'; $('build-result').replaceChildren(); $('build-status').textContent = 'Preparando el terreno…';
  try {
    const started = await post('/api/v2/generate', {content, mode: 'auto', ...credentials()});
    let seen = 0, failures = 0;
    for (;;) {
      await wait(900);
      let job;
      try { job = await call('/api/jobs/' + started.job_id); failures = 0; }
      catch (error) { if (++failures > 8) throw error; continue; }
      for (const entry of job.logs.slice(seen)) {
        let message; try { message = JSON.parse(entry.msg); } catch { continue; }
        if (message.type === 'progress' || message.type === 'substep') { $('build-status').textContent = message.label; $('bar').value = Math.max($('bar').value, message.pct || 0); }
        if (message.type === 'game') $('build-status').textContent = `Creando «${message.title}»`;
      }
      seen = job.logs.length;
      if (job.status === 'failed') throw Error(job.error);
      if (job.status === 'completed') return ready(job.result, started.course_id);
    }
  } catch (error) {
    $('bar').hidden = true; $('build-hint').hidden = true; $('h-build').textContent = 'No pudimos terminarla'; $('build-status').textContent = error.message;
    const again = el('button', 'Volver a la revisión', 'button primary'); again.type = 'button'; again.addEventListener('click', () => show('review')); $('build-result').append(again);
  }
}
function ready(result, id) {
  $('bar').value = 100; $('build-hint').hidden = true; $('h-build').textContent = 'Tu aventura está lista';
  const done = result.games.filter(g => g.status === 'success'), challenges = done.reduce((n, g) => n + (g.puzzle_count || 0), 0);
  $('build-status').textContent = `${plural(done.length, 'lugar', 'lugares')} y ${plural(challenges, 'reto', 'retos')}${result.boss_status === 'complete' ? ', con una gran prueba al final' : ''}. ${result.notice || ''}`;
  const play = el('a', 'Entrar en el mundo', 'button primary'); play.href = result.play_url || '/play?course=' + encodeURIComponent(id);
  const row = el('div', undefined, 'row'), other = el('button', 'Crear otra', 'button ghost');
  other.type = 'button'; other.addEventListener('click', () => { show('material'); }); row.append(other, play); $('build-result').append(row); play.focus();
}
$('create').addEventListener('click', create);

// Optional assistant
function stored() { try { return JSON.parse(localStorage.getItem('edgc_api') || '{}'); } catch { return {}; } }
const aiReady = () => server.has_api_key || Boolean($('ai-key').value.trim());
function credentials() {
  const key = $('ai-key').value.trim();
  return key ? {api_key: key, model: $('ai-model').value.trim(), base_url: $('ai-url').value.trim()} : {};
}
function assistantState() { $('assistant-state').textContent = aiReady() ? 'activado' : 'opcional'; }
$('ai-save').addEventListener('click', () => {
  localStorage.setItem('edgc_api', JSON.stringify({key: $('ai-key').value.trim(), model: $('ai-model').value.trim(), baseUrl: $('ai-url').value.trim()}));
  assistantState(); status('ai-status', $('ai-key').value.trim() ? 'Guardado en este navegador.' : 'Asistente desactivado.', 'good');
});
$('ai-test').addEventListener('click', async () => {
  if (!aiReady()) return status('ai-status', 'Escribe una clave para probarla.', 'bad');
  status('ai-status', 'Probando…');
  try { await post('/api/ai-chat', {...credentials(), messages: [{role: 'user', content: 'Responde únicamente con OK.'}], max_tokens: 10}); status('ai-status', 'El asistente responde.', 'good'); }
  catch (error) { status('ai-status', error.message, 'bad'); }
});

// Library
async function library() {
  const list = $('library'); list.replaceChildren(el('li', 'Buscando…'));
  try {
    const courses = await call('/api/courses');
    list.replaceChildren(...courses.map(course => {
      const item = el('li'), text = el('div'), actions = el('div', undefined, 'row');
      text.append(el('strong', course.title), el('p', plural(course.total_lessons, 'lugar', 'lugares')));
      const play = el('a', 'Jugar', 'button primary'); play.href = course.play_url; play.setAttribute('aria-label', `Jugar ${course.title}`);
      const remove = el('button', 'Eliminar', 'button ghost'); remove.type = 'button'; remove.setAttribute('aria-label', `Eliminar ${course.title}`);
      remove.addEventListener('click', async () => {
        if (!confirm(`¿Eliminar «${course.title}»? No se puede deshacer.`)) return;
        try { await call('/api/courses/' + encodeURIComponent(course.id), {method: 'DELETE'}); library(); } catch (error) { alert(error.message); }
      });
      actions.append(remove, play); item.append(text, actions); return item;
    }));
    if (!courses.length) list.append(el('li', 'Todavía no has creado ninguna. Empieza con tus apuntes o prueba la aventura de muestra.'));
  } catch (error) { list.replaceChildren(el('li', error.message)); }
}
function pane(name) {
  for (const id of ['create', 'library']) { $('pane-' + id).hidden = id !== name; id === name ? $('tab-' + id).setAttribute('aria-current', 'page') : $('tab-' + id).removeAttribute('aria-current'); }
  if (name === 'library') { library(); $('h-library').focus(); }
}
$('tab-create').addEventListener('click', () => pane('create'));
$('tab-library').addEventListener('click', () => pane('library'));

(async () => {
  const saved = stored(); $('ai-key').value = saved.key || '';
  try { server = await call('/api/config'); } catch { /* The page still works; actions report the connection problem. */ }
  $('ai-model').value = saved.model || server.model || ''; $('ai-url').value = saved.baseUrl || server.base_url || ''; assistantState();
})();
