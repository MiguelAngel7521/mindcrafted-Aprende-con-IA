(async function () {
  'use strict';
  const $ = id => document.getElementById(id), core = window.MindCraftedWorld;
  const canvas = $('world'), ctx = canvas.getContext('2d');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let engine, session, packageData, tracker, saves, last = 0, held = null, heldAt = 0;
  let uiKey = '', camera = {x: 0, y: 0}, time = 0, drawn = 0;
  let menu = 'start', resuming = false, leaving = false, look = null, props = [], banner = null, sparks = [], finished = false, ground = {};
  const restoredAt = {}, scenery = core.scenery;
  // Logical units stay at 48 per tile; the backing store is denser so names read crisply.
  const sprites = {}, cell = 48, density = 2, view = {width: 864, height: 624};
  const keyMap = {ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', w: 'up', s: 'down', a: 'left', d: 'right'};
  function node(tag, text, cls) { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; }
  function status(text) { $('feedback').textContent = text; }
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  let audio = null, muted = false;
  function sound(notes, length = .11) {
    // Short synthesized cues: nothing to download, and never the only signal of an event.
    if (muted || !window.AudioContext || !navigator.userActivation?.hasBeenActive) return;
    audio ||= new AudioContext();
    notes.forEach((frequency, i) => {
      const at = audio.currentTime + i * length, tone = audio.createOscillator(), volume = audio.createGain();
      tone.type = 'triangle'; tone.frequency.value = frequency;
      volume.gain.setValueAtTime(.05, at); volume.gain.exponentialRampToValueAtTime(.0005, at + length * 1.6);
      tone.connect(volume).connect(audio.destination); tone.start(at); tone.stop(at + length * 1.7);
    });
  }
  function localStorageSafe() { try { return window.localStorage; } catch (_) { return null; } }
  function safeLink(value) { try { const url = new URL(value, location.href); return url.origin === location.origin && ['http:', 'https:'].includes(url.protocol) ? url.href : '#'; } catch (_) { return '#'; } }
  const ACTIONS = {
    classification_item: (s, id) => s.carrying === id ? 'devolverlo a su lugar' : s.configuration[id] !== null ? 'traerlo de vuelta' : 'recogerlo',
    classification_zone: s => s.carrying ? 'dejar aquí lo que llevas' : 'retirar el último objeto',
    timeline_stage: (s, id) => s.configuration.at(-1) === id ? 'retroceder' : s.configuration.includes(id) ? 'revisar esta etapa' : `recorrerla como paso ${s.configuration.length + 1}`
  };
  function nearbyClue(entity) {
    return entity.type === 'classification_item' ? engine.puzzles.get(entity.puzzleId).mechanics.items.find(i => i.id === entity.controlId).clue + ' · ' : '';
  }
  const VERBS = {npc: 'conversar', router: 'cambiar la ruta', machine_slot: 'instalar o retirar un componente', machine_parameter: 'ajustarlo',
    resource_load: 'cambiar su destino', resource_target: 'ver cuánto admite', exit: 'seguir el viaje', switch: 'activarlo', console: 'comprobar tu solución'};
  function verb(entity) {
    const state = engine.state.puzzles[entity.puzzleId];
    if (ACTIONS[entity.type]) return ACTIONS[entity.type](state, entity.controlId);
    if (entity.type === 'connection_node') return !state.selectedNode ? 'tomar el cable desde aquí' : state.selectedNode === entity.controlId ? 'soltar el cable' : 'conectar o desconectar el cable';
    return VERBS[entity.type] || 'interactuar';
  }
  function prompt() {
    const s = engine.state, nearby = engine.nearby()[0], state = s.puzzles[engine.currentPuzzle().id];
    if (s.dialogue) return `${engine.dialogueLine().speaker} está hablando contigo.`;
    if (s.completed) return 'Todo vuelve a funcionar.';
    if (nearby) return `${nearby.label} · ${nearbyClue(nearby)}E para ${verb(nearby)}.`;
    return state.selectedNode ? 'Llevas un cable. Camina hasta otro componente y pulsa E.' : 'Explora el lugar. Acércate a algo para interactuar.';
  }
  function goalText() {
    if (session ? session.completed : engine.state.completed) return 'Aventura terminada';
    const {entity, kind} = scenery.goal(engine);
    if (kind === 'talk') return `Habla con ${entity.label}`;
    if (kind === 'leave') return session && session.index + 1 < packageData.campaign.regions.length ? 'Sigue el camino hacia el este' : 'Llega a la salida';
    return engine.puzzles.get(entity.puzzleId).title;
  }
  function refresh() {
    const s = engine.state, p = engine.currentPuzzle(), state = s.puzzles[p.id], line = engine.dialogueLine();
    const regions = packageData.campaign?.regions.length || 1, index = session?.index || 0;
    const boss = engine.spec.bosses?.[0], encounter = boss && s.bosses[boss.id];
    $('position').textContent = boss ? `Fase ${Math.min(encounter.phaseIndex + 1, boss.phases.length)} de ${boss.phases.length}`
      : `Zona ${index + 1} de ${regions} · Reto ${engine.spec.puzzles.indexOf(p) + 1} de ${engine.spec.puzzles.length}`;
    const solved = Object.values(s.puzzles).filter(p => p.solved).length;
    $('progress').textContent = `${solved} de ${engine.spec.puzzles.length}`;
    $('xp').textContent = (session ? session.xp : s.xp) + ' XP';
    $('goal').textContent = goalText();
    const map = scenery.minimap(engine); $('map').setAttribute('viewBox', map.viewBox);
    $('map').replaceChildren(...map.shapes.map(shape => {
      const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      for (const [name, value] of Object.entries(shape)) rect.setAttribute(name, value);
      return rect;
    }));
    $('quest-title').textContent = p.title;
    $('objective').textContent = state.solved ? 'Lo has conseguido: el paso está abierto hacia el este.' : p.objective;
    $('interaction').textContent = prompt();
    $('interact').disabled = s.completed || !engine.nearby()[0] && !s.dialogue;
    $('dialogue').hidden = !s.dialogue;
    if (line) {
      if ($('speaker').textContent !== line.speaker) $('portrait').src = scenery.portrait(line.speaker);
      $('speaker').textContent = line.speaker; $('dialogue-text').textContent = line.text;
    }
    const items = (session ? session.inventory : s.inventory).length;
    $('inventory').textContent = plural(items, 'recuerdo recuperado', 'recuerdos recuperados') + '.';
    $('undo').disabled = !engine.canUndo((engine.bossSystem.currentPuzzle() || p).id);
    $('reset').disabled = state.solved || !engine.active(p.id) || !!s.dialogue;
    $('hint').disabled = $('reset').disabled;
    const learned = tracker.summary().records, nextKey = JSON.stringify([p.id, index, s.quests, learned]);
    if (nextKey !== uiKey) {
      uiKey = nextKey;
      const mark = {complete: ['✓', 'Conseguida'], active: ['◆', 'En curso']};
      $('missions').replaceChildren(...engine.spec.quests.map(q => {
        const [icon, name] = mark[s.quests[q.id]] || ['○', 'Por descubrir'], item = node('li', undefined, 'mission ' + (s.quests[q.id] || 'locked'));
        item.append(node('span', icon, 'mark'), node('span', q.title), node('span', name, 'sr-only')); return item;
      }));
      $('journey').replaceChildren(...(packageData.campaign?.regions || []).map((region, i) => {
        const item = node('li', i <= index ? region.world.title : '···', i < index ? 'complete' : i === index ? 'active' : 'locked');
        if (i === index) item.setAttribute('aria-current', 'step'); return item;
      }));
      $('rule-list').replaceChildren(...p.knowledge.requiredRules.map(r => { const n = node('div', undefined, 'rule'); const more = node('details'); more.append(node('summary', 'Leer en los apuntes'), node('blockquote', r.evidence)); n.append(node('p', r.description), more); return n; }));
      $('mastery').replaceChildren(...learned.map(skill));
    }
    if ((session ? session.completed : s.completed) && !finished) epilogue();
  }
  let skillNames = null;
  function skillName(record) {
    // Several rules can practise one skill; the idea they share names it better than the last of them.
    if (!skillNames) {
      skillNames = new Map();
      for (const p of (session ? session.engines : [engine]).flatMap(e => [...e.puzzles.values()])) for (const r of p.knowledge.requiredRules) {
        if (skillNames.has(r.skill)) continue;
        const shared = p.knowledge.requiredRules.filter(other => other.skill === r.skill).length > 1, name = shared ? p.knowledge.concept : r.description;
        skillNames.set(r.skill, name[0].toUpperCase() + name.slice(1));
      }
    }
    return skillNames.get(record.skillId) || record.label;
  }
  function skill(record) {
    const item = node('div', undefined, 'skill'), meter = node('meter'), percent = Math.round(record.mastery * 100);
    meter.min = 0; meter.max = 1; meter.value = record.mastery; meter.setAttribute('aria-label', skillName(record));
    item.append(node('span', skillName(record)), node('strong', percent + '%'), meter); return item;
  }
  function epilogue() {
    finished = true;
    const engines = session ? session.engines : [engine], solved = engines.flatMap(e => [...e.puzzles.values()].map(p => ({p, s: e.state.puzzles[p.id]})));
    const total = name => solved.reduce((sum, item) => sum + (item.s[name] || 0), 0), last = solved.at(-1).p;
    $('ending').textContent = `${packageData.title} vuelve a estar en pie. ${plural(solved.length, 'lugar recuperó', 'lugares recuperaron')} su color, y quienes te acompañaron recordarán cómo lo hiciste.`;
    $('last-words').textContent = `«${last.reflection}» — ${engines.at(-1).mentor(last.id)}`;
    $('tally').textContent = `${plural(solved.length, 'reto resuelto', 'retos resueltos')}, ${total('errors') ? plural(total('errors'), 'intento fallido que supiste corregir', 'intentos fallidos que supiste corregir') : 'ningún intento fallido'}, ${total('hintsUsed') ? plural(total('hintsUsed'), 'pista', 'pistas') : 'ninguna pista'} y ${session ? session.xp : engine.state.xp} XP.`;
    $('memories').replaceChildren(...solved.map(({p}) => { const item = node('li'); item.append(node('strong', p.title), node('span', p.objective)); return item; }));
    $('mastered').replaceChildren(...tracker.summary().records.map(skill));
    $('completion').hidden = false; $('app').classList.add('finished');
    if (menu !== 'start') { $('completion').scrollIntoView({block: 'start'}); $('completion-title').focus({preventScroll: true}); }
  }
  function screen(x, y) { return [x * cell - Math.round(camera.x * cell), y * cell - Math.round(camera.y * cell)]; }
  function rect(x, y, w, h, color) { ctx.fillStyle = color; ctx.fillRect(Math.round(x), Math.round(y), w, h); }
  function label(text, x, y, color = '#dcebe5', max = 150) {
    ctx.font = '600 13px "Trebuchet MS", Verdana, sans-serif';
    let shown = String(text);
    while (shown.length > 4 && ctx.measureText(shown).width > max - 10) shown = shown.slice(0, -2).trimEnd() + '…';
    const width = ctx.measureText(shown).width + 12;
    ctx.fillStyle = '#0b151be0'; ctx.fillRect(x - width / 2, y - 12, width, 18);
    ctx.fillStyle = color; ctx.textAlign = 'center'; ctx.fillText(shown, x, y + 2);
  }
  function wrapLabel(text, x, y, color, max = 134) {
    // Academic names are often long: two short lines stay readable where one would be cut.
    const words = text.split(' '), lines = [''];
    for (const word of words) {
      if (lines.at(-1) && (lines.at(-1) + ' ' + word).length > 19) lines.push(word); else lines[lines.length - 1] += (lines.at(-1) ? ' ' : '') + word;
    }
    if (lines.length > 2) { lines[1] = lines.slice(1).join(' ').slice(0, 18) + '…'; lines.length = 2; }
    lines.forEach((line, i) => label(line, x, y + i * 16, color, max));
    return lines.length * 16;
  }
  function relic(id, x, y, color, size = 4) {
    // Deterministic mirrored glyph: every object is recognizable without revealing its category.
    let seed = 2166136261;
    for (const c of id) seed = Math.imul(seed ^ c.charCodeAt(0), 16777619) >>> 0;
    rect(x - size * 3.5, y - size * 3.5, size * 7, size * 7, '#0a1d25');
    for (let row = 0; row < 5; row++) for (let col = 0; col < 3; col++) {
      seed = Math.imul(seed ^ (seed >>> 13), 1274126177) >>> 0;
      if (seed % 5 < 3) for (const c of new Set([col, 4 - col])) rect(x + (c - 2.5) * size, y + (row - 2.5) * size, size, size, color);
    }
  }
  function drawArchive(p) {
    const s = engine.state.puzzles[p.id], result = core.classificationZones.result(p.mechanics, s.configuration);
    for (const e of engine.entities.values()) {
      if (e.puzzleId !== p.id || e.type !== 'classification_zone') continue;
      const [x, y] = screen(e.x + .5, e.y + 1), wide = p.mechanics.zones.length === 2 ? 190 : 138;
      const failed = !!s.effect && result.affectedZones.includes(e.controlId);
      rect(x - wide / 2, y + 2, wide, 150, s.solved ? '#1d463a' : failed ? '#4a2d2b' : '#1b3a42');
      ctx.strokeStyle = s.solved ? '#96efbe' : failed ? '#ee977a' : '#3d6871'; ctx.lineWidth = 2; ctx.strokeRect(x - wide / 2 + 3, y + 5, wide - 6, 144);
      const stored = p.mechanics.items.filter(i => s.configuration[i.id] === e.controlId);
      stored.forEach((item, i) => {
        const col = stored.length > 3 ? i % 2 : .5, row = stored.length > 3 ? Math.floor(i / 2) : i, px = x + (col - .5) * 62, py = y + 34 + row * 44;
        const bob = s.solved && !reduced.matches ? Math.sin(time * 3 + i) * 2 : 0;
        relic(item.id, px, py + bob - 5, s.solved ? '#b9f5d0' : '#e0c98a', 3); label(item.label, px, py + 15, '#e5ede9', stored.length > 3 ? 62 : 130);
      });
    }
  }
  function drawTimeline(p) {
    const s = engine.state.puzzles[p.id], path = s.configuration;
    const controls = new Map([...engine.entities.values()].filter(e => e.puzzleId === p.id && e.type === 'timeline_stage').map(e => [e.controlId, e]));
    const points = path.map(id => screen(controls.get(id).x + .5, controls.get(id).y + .9));
    const color = s.solved ? '#96efbe' : s.effect && !s.effect.ok ? '#ee977a' : '#73babc';
    for (let i = 1; i < points.length; i++) {
      const [ax, ay] = points[i - 1], [bx, by] = points[i];
      ctx.strokeStyle = color; ctx.lineWidth = 6; ctx.globalAlpha = .35; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
      ctx.lineWidth = 2; ctx.globalAlpha = 1; ctx.stroke();
      const phase = reduced.matches ? .5 : (time * .6 + i * .13) % 1;
      rect(ax + (bx - ax) * phase - 4, ay + (by - ay) * phase - 4, 8, 8, s.solved ? '#e8ffd1' : color);
    }
  }
  function drawConnections(p) {
    const state = engine.state.puzzles[p.id], connections = new Set(state.effect?.connections || state.connections);
    const controls = new Map([...engine.entities.values()].filter(e => e.puzzleId === p.id && e.type === 'connection_node').map(e => [e.controlId, e]));
    for (const edge of p.mechanics.edges) {
      const a = controls.get(edge.source), b = controls.get(edge.target);
      const [ax, ay] = screen(a.x + .5, a.y + .5), [bx, by] = screen(b.x + .5, b.y + .5);
      // Curves separate opposite directions and avoid drawing a long edge through
      // an unrelated component on the same row or column.
      const dx = bx - ax, dy = by - ay, length = Math.hypot(dx, dy), bend = Math.min(64, length * .3);
      const cx = (ax + bx) / 2 - dy / length * bend, cy = (ay + by) / 2 + dx / length * bend;
      const point = t => [(1 - t) ** 2 * ax + 2 * (1 - t) * t * cx + t * t * bx,
        (1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t * t * by];
      const active = connections.has(edge.id), candidate = state.selectedNode === edge.source;
      ctx.strokeStyle = active ? state.solved ? '#96efbe' : state.effect?.invalidEdges.includes(edge.id) ? '#ee977a' : state.effect ? '#e0bf7e' : '#73babc' : candidate ? '#e0bf7e' : '#315058';
      ctx.lineWidth = active ? 4 : candidate ? 2 : 1; ctx.setLineDash(active ? [] : [4, 7]);
      ctx.beginPath(); ctx.moveTo(ax, ay); ctx.quadraticCurveTo(cx, cy, bx, by); ctx.stroke(); ctx.setLineDash([]);
      if (active || candidate) {
        const t = .68, [mx, my] = point(t), angle = Math.atan2((1 - t) * (cy - ay) + t * (by - cy), (1 - t) * (cx - ax) + t * (bx - cx));
        ctx.beginPath(); ctx.moveTo(mx - Math.cos(angle - .5) * 10, my - Math.sin(angle - .5) * 10);
        ctx.lineTo(mx, my); ctx.lineTo(mx - Math.cos(angle + .5) * 10, my - Math.sin(angle + .5) * 10); ctx.stroke();
        if (state.solved) {
          const phase = reduced.matches ? .5 : time / 1.8 % 1;
          const [px, py] = point(phase);
          rect(px - 3, py - 3, 6, 6, '#e8ffd1');
        }
      }
    }
  }
  function drawBoss() {
    const boss = engine.spec.bosses?.[0]; if (!boss) return;
    const state = engine.state.bosses[boss.id];
    for (let i = 0; i < boss.phases.length; i++) {
      const p = engine.puzzles.get(boss.phases[i].puzzleId), anchor = engine.entities.get(p.world.anchorEntity);
      const [x,y] = screen(anchor.x + .5, anchor.y - 1);
      const color = i < state.phaseIndex ? '#96efbe' : i === state.phaseIndex ? '#e0bf7e' : '#315058';
      rect(x-20,y-9,40,8,color); label(`Fase ${i+1}`,x,y-20,color);
      if (i) {
        const previous = engine.entities.get(engine.puzzles.get(boss.phases[i-1].puzzleId).world.anchorEntity);
        const [px,py] = screen(previous.x+.5, previous.y-1);
        ctx.strokeStyle=color;ctx.lineWidth=3;ctx.setLineDash(i<=state.phaseIndex?[]:[4,7]);
        ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(x,y);ctx.stroke();ctx.setLineDash([]);
      }
      for (const [j,binding] of boss.phases[i].bindings.entries()) {
        const value=state.shared[binding.variable];
        if(value!==undefined) label(`${value} · ${boss.sharedState.find(v=>v.id===binding.variable).label}`,x,y+28+j*20,'#96efbe',200);
      }
    }
  }
  function drawResource(p) {
    const state = engine.state.puzzles[p.id], result = core.resourceBalance.result(p.mechanics, state.configuration);
    const controls = new Map([...engine.entities.values()].filter(e => e.puzzleId === p.id && e.controlId).map(e => [e.controlId, e]));
    for (const load of p.mechanics.loads) {
      const target = state.configuration[load.id];
      if (!target) continue;
      const a = controls.get(load.id), b = controls.get(target), [ax, ay] = screen(a.x + .5, a.y + .5), [bx, by] = screen(b.x + .5, b.y + .5);
      ctx.strokeStyle = state.solved ? '#96efbe' : result.incompatible.includes(load.id) || result.overloaded.includes(target) ? '#ee977a' : '#73babc';
      ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
      const phase = state.solved && !reduced.matches ? time / 2 % 1 : .5;
      for (let i = 0; i < Math.min(load.amount, 6); i++) rect(ax + (bx - ax) * phase - 3 + i * 5, ay + (by - ay) * phase - 3, 4, 6, ctx.strokeStyle);
    }
  }
  function drawMachine(p) {
    const s = engine.state.puzzles[p.id], m = p.mechanics, result = core.machineConfiguration.result(m, s.configuration);
    const anchor = engine.entities.get(p.world.anchorEntity), [ax, ay] = screen(anchor.x + .5, anchor.y + .5);
    for (const e of engine.entities.values()) {
      if (e.puzzleId !== p.id || !['machine_slot', 'machine_parameter'].includes(e.type)) continue;
      const [bx, by] = screen(e.x + .5, e.y + .5);
      ctx.strokeStyle = s.solved ? '#96efbe' : s.effect && result.affectedControls.includes(e.controlId) ? '#ee977a' : '#315058';
      ctx.lineWidth = s.solved ? 3 : 1; ctx.setLineDash(s.solved ? [] : [5, 4]);
      ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ax, by); ctx.lineTo(bx, by); ctx.stroke(); ctx.setLineDash([]);
      if (s.solved) {
        const phase = reduced.matches ? .5 : time / 2 % 1;
        rect(ax + (bx - ax) * phase - 3, by - 3, 6, 6, '#e8ffd1');
      }
    }
    for (const [i, capacity] of result.capacities.entries()) {
      label(`${capacity.load}/${capacity.max} ${capacity.unit}`, ax, ay + 76 + i * 18,
        capacity.load > capacity.max ? '#ee977a' : '#c5e1d9', 185);
    }
  }
  function draw() {
    const {player} = engine.state, region = engine.region, still = reduced.matches;
    const columns = view.width / cell;
    const targetX = Math.max(0, Math.min(region.width - columns, player.x - columns / 2 + .5));
    const targetY = Math.max(0, Math.min(region.height - 13, player.y - 7));
    camera.x = still ? targetX : camera.x + (targetX - camera.x) * .22;
    camera.y = still ? targetY : camera.y + (targetY - camera.y) * .22;
    drawn = time;
    ctx.setTransform(density, 0, 0, density, 0, 0); ctx.imageSmoothingEnabled = false;
    // Repaint only while a place is recovering its colour.
    const waves = [...engine.puzzles.keys()].map(id => [engine.state.puzzles[id].solved, Math.min(40, Math.floor((drawn - (restoredAt[engine.region.title + id] ?? -99)) * 14))]);
    const groundKey = [engine.region.title, session?.index, still, waves].join();
    if (groundKey !== ground.key) ground = {key: groundKey, layer: scenery.paintGround(engine, look, lit)};
    rect(0, 0, view.width, view.height, look.wall[1]);
    ctx.drawImage(ground.layer, -Math.round(camera.x * cell), -Math.round(camera.y * cell));
    for (const p of engine.puzzles.values()) {
      const s = engine.state.puzzles[p.id];
      if (p.archetype === 'classification_zones') { drawArchive(p); continue; }
      if (p.archetype === 'timeline_path') { drawTimeline(p); continue; }
      if (p.archetype === 'machine_configuration') { drawMachine(p); continue; }
      if (p.archetype === 'resource_balance') { drawResource(p); continue; }
      if (p.archetype === 'node_connect') { drawConnections(p); continue; }
      if (p.archetype !== 'route_network') continue;
      // Automatic recovery clears controls, but leaves the failed traffic visible.
      const routes = s.effect?.routes || s.routes;
      const byControl = new Map([...engine.entities.values()].filter(e => e.puzzleId === p.id && e.type === 'router').map(e => [e.controlId, e]));
      for (const edge of p.mechanics.edges) {
        const a = byControl.get(edge.source), b = byControl.get(edge.target);
        const [ax, ay] = screen(a.x + .5, a.y + .5), [bx, by] = screen(b.x + .5, b.y + .5);
        const active = routes[edge.source] === edge.target;
        ctx.strokeStyle = active ? s.solved ? '#96efbe' : s.effect && !s.effect.ok ? '#e68d77' : '#73babc' : '#315058';
        ctx.lineWidth = active ? 4 : 1; ctx.setLineDash(active ? [] : [4, 7]);
        ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke(); ctx.setLineDash([]);
        if (active) {
          const traversed = s.effect?.paths.some(path => path.some((id, i) => id === edge.source && path[i + 1] === edge.target));
          if (traversed) {
            const jammed = s.effect.congested.includes(edge.target);
            const phase = jammed ? .82 : reduced.matches ? .5 : time / 1.6 % 1;
            rect(ax + (bx - ax) * phase - 3, ay + (by - ay) * phase - 3, 6, 6, jammed ? '#ee977a' : '#e8ffd1');
          }
          const mid = .68, angle = Math.atan2(by - ay, bx - ax), mx = ax + (bx - ax) * mid, my = ay + (by - ay) * mid;
          ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(mx - Math.cos(angle - .5) * 9, my - Math.sin(angle - .5) * 9); ctx.moveTo(mx, my); ctx.lineTo(mx - Math.cos(angle + .5) * 9, my - Math.sin(angle + .5) * 9); ctx.stroke();
        }
      }
    }
    drawBoss();
    const actors = [...engine.entities.values(), ...props, {type: 'player', ...player}];
    for (const p of engine.puzzles.values()) if (p.archetype === 'push_blocks') engine.state.puzzles[p.id].blocks.forEach((b, i) => actors.push({type: 'block', x: b.x + p.world.offset.x, y: b.y + p.world.offset.y, label: p.mechanics.blocks[i].kind}));
    actors.sort((a, b) => a.y - b.y || (a.type === 'goal' ? -1 : 1));
    for (const e of actors) {
      const [x, y] = screen(e.x, e.y), s = engine.state.puzzles[e.puzzleId];
      if (x < -140 || x > view.width + 140) continue;
      if (e.type === 'scenery') {
        const image = sprites[e.sprite], seed = scenery.hash(e.x + e.sprite), sway = still || !/oak|pine|fern/.test(e.sprite) ? 0 : Math.sin(time * 1.1 + seed % 7) * .012;
        if (!image?.complete || !image.naturalWidth) { rect(x + 6, y + 10, 36, 34, look.wall[0]); rect(x + 10, y + 6, 28, 10, look.wall[2]); continue; }
        ctx.save(); ctx.translate(x + 24, y + 46); ctx.transform(1, 0, sway, 1, 0, 0);
        ctx.drawImage(scenery.tinted(image, lit(e.x, e.y) ? 'none' : 'saturate(.4) brightness(.74)'), -image.naturalWidth / 2, -image.naturalHeight + 4); ctx.restore();
      }
      else if (e.type === 'guardian') {
        const boss = engine.spec.bosses[0], phase = engine.state.bosses[boss.id].phaseIndex, calm = e.phase < phase, awake = e.phase === phase;
        const image = sprites['adventure-boss-' + (e.phase % 3 + 1)], lift = still || !awake ? 0 : Math.sin(time * 2.4) * 5;
        const filter = calm ? 'saturate(.8) brightness(1.15)' : awake ? 'none' : 'saturate(.2) brightness(.45)';
        if (image?.complete && image.naturalWidth) ctx.drawImage(scenery.tinted(image, filter), x - 6, y - 66 + lift, 108, 108); else rect(x + 10, y - 40 + lift, 76, 78, '#39415f');
        label(calm ? 'En calma' : awake ? 'Despierto' : 'Dormido', x + 48, y + 54, calm ? '#96efbe' : awake ? '#f0c777' : '#93a4b0');
      }
      else if (e.type === 'goal') { rect(x + 2, y + 2, 44, 44, '#728c4960'); ctx.strokeStyle = '#b9ca7b'; ctx.lineWidth = 2; ctx.strokeRect(x + 4, y + 4, 40, 40); label(e.label, x + 24, y + 46, '#cddbad', 115); }
      else if (e.type === 'door') {
        if (engine.isOpen(e)) { rect(x + 3, y, 5, 48, '#7fcf9f'); rect(x + 40, y, 5, 48, '#7fcf9f'); }
        else { rect(x + 3, y - 12, 42, 60, '#496776'); rect(x + 10, y - 7, 28, 51, '#213b46'); for (let n = 0; n < 4; n++) rect(x + 11, y + 2 + n * 10, 26, 4, '#c78869'); }
      } else if (e.type === 'exit') { rect(x + 7, y - 8, 34, 51, '#598a72'); rect(x + 11, y - 4, 26, 43, '#a9efba'); label(session && session.index + 1 < packageData.campaign.regions.length ? 'Camino →' : 'Salida', x + 24, y - 17, '#b6edc2'); }
      else if (e.type === 'player' || e.type === 'npc') {
        ctx.fillStyle = '#07171b99'; ctx.beginPath(); ctx.ellipse(x + 24, y + 42, 16, 6, 0, 0, Math.PI * 2); ctx.fill();
        if (e.type === 'npc') {
          scenery.person(ctx, e.label, x, y - 28, time, still);
          label(s.solved ? e.label + ' ✓' : e.label, x + 24, y - 36, s.solved ? '#96efbe' : '#f3e3bd');
        } else {
          const image = sprites['adventure-explorer-sheet'] || sprites.player, frames = {down: 0, left: 4, right: 8, up: 12};
          const frame = frames[player.direction] + (held && !still ? Math.floor(time * 8) % 4 : 0);
          if (image?.complete && image.naturalWidth) ctx.drawImage(image, frame * 32, 0, 32, 48, x + 2, y - 24, 44, 66);
          else { rect(x + 14, y + 7, 20, 29, '#6cd3aa'); rect(x + 14, y - 3, 20, 17, '#edcc9d'); rect(x + 12, y - 6, 24, 8, '#3f596c'); rect(x + 16, y + 35, 6, 7, '#172129'); rect(x + 27, y + 35, 6, 7, '#172129'); }
          for (const [id, held] of Object.entries(engine.state.puzzles)) if (held.carrying) {
            relic(held.carrying, x + 24, y - 36, '#e0c98a', 3);
            label(engine.puzzles.get(id).mechanics.items.find(i => i.id === held.carrying).label, x + 24, y - 56, '#ffe9a8');
          }
        }
      } else if (e.type === 'block') { rect(x + 7, y + 6, 34, 34, '#b88e58'); rect(x + 11, y + 10, 26, 24, '#665b46'); label(e.label, x + 24, y + 24, '#fff0c1', 42); }
      else if (e.type === 'machine_slot' || e.type === 'machine_parameter') {
        const m = engine.puzzles.get(e.puzzleId).mechanics, isSlot = e.type === 'machine_slot';
        const result = core.machineConfiguration.result(m, s.configuration);
        const definition = (isSlot ? m.slots : m.parameters).find(c => c.id === e.controlId);
        const value = (isSlot ? m.components : definition.values).find(c => c.id === s.configuration[e.controlId]);
        const failed = s.effect && result.affectedControls.includes(e.controlId);
        const color = s.solved ? '#86d9ab' : failed ? '#ee977a' : value ? '#73babc' : '#30494f';
        rect(x + 6, y + 3, 36, 38, '#4a686c'); rect(x + 14, y + 8, 20, 14, color);
        if (isSlot) {
          rect(x + 11, y + 25, 26, 12, '#0a1d25');
          if (value) { rect(x + 14, y + 27, 20, 8, color); for (let i = 0; i < 3; i++) rect(x + 16 + i * 6, y + 36, 3, 5, '#e0bf7e'); }
        } else {
          const index = definition.values.findIndex(v => v.id === value?.id);
          for (let i = 0; i < definition.values.length; i++) rect(x + 10 + i * 6, y + 29, 4, 7, i === index ? color : '#0a1d25');
        }
        label(e.label, x + 24, y - 10, '#c5e1d9', 140);
        label(value?.label || 'Sin componente', x + 24, y + 56, color, 140);
        if (failed) label('Revisa esto', x + 24, y + 76, '#ee977a', 120);
      }
      else if (e.type === 'classification_item') {
        const away = s.configuration[e.controlId] !== null || s.carrying === e.controlId;
        rect(x + 8, y + 26, 32, 14, '#4a686c'); rect(x + 12, y + 22, 24, 6, away ? '#0a1d25' : '#7d9a8f');
        if (!away) relic(e.controlId, x + 24, y + 9 + (reduced.matches ? 0 : Math.sin(time * 2 + e.x) * 1.5), '#e0c98a');
        wrapLabel(e.label, x + 24, y + 54, away ? '#7d9a8f' : '#e5ede9');
      }
      else if (e.type === 'classification_zone') {
        const failed = s.effect && s.effect.affectedZones.includes(e.controlId), color = s.solved ? '#86d9ab' : failed ? '#ee977a' : s.carrying ? '#e0bf7e' : '#73babc';
        rect(x + 4, y + 10, 40, 32, '#4a686c'); rect(x + 8, y + 14, 32, 18, '#0a1d25'); rect(x + 14, y + 20, 20, 5, color);
        if (s.carrying && !s.solved) { const lift = reduced.matches ? 0 : Math.sin(time * 5) * 3; rect(x + 21, y - 32 + lift, 6, 9, color); rect(x + 17, y - 25 + lift, 14, 4, color); }
        wrapLabel(e.label, x + 24, y - 10, color);
      }
      else if (e.type === 'timeline_stage') {
        const order = s.configuration.indexOf(e.controlId), failed = s.effect && !s.effect.ok && s.effect.affectedStages.includes(e.controlId);
        const color = s.solved ? '#96efbe' : failed ? '#ee977a' : order >= 0 ? '#e0bf7e' : '#4f7078';
        ctx.fillStyle = '#0a1d25'; ctx.beginPath(); ctx.ellipse(x + 24, y + 36, 24, 11, 0, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = color; ctx.lineWidth = order >= 0 ? 3 : 1; ctx.stroke();
        rect(x + 18, y - 2, 12, 38, '#3b565c'); rect(x + 14, y - 8, 20, 18, order >= 0 || s.solved ? color : '#0a1d25');
        if (order >= 0) label(String(order + 1), x + 24, y + 4, '#fff3cf', 24);
        wrapLabel(e.label, x + 24, y + 62, order >= 0 ? color : '#c5e1d9', 150);
      }
      else if (e.type === 'resource_load' || e.type === 'resource_target') {
        const m = engine.puzzles.get(e.puzzleId).mechanics, result = core.resourceBalance.result(m, s.configuration);
        const isLoad = e.type === 'resource_load', definition = (isLoad ? m.loads : m.targets).find(c => c.id === e.controlId);
        const bad = isLoad ? result.incompatible.includes(e.controlId) : result.overloaded.includes(e.controlId);
        const color = s.solved ? '#86d9ab' : bad ? '#ee977a' : isLoad && s.configuration[e.controlId] ? '#73babc' : '#30494f';
        rect(x + 8, y + 4, 32, 35, '#4a686c'); rect(x + 14, y + 8, 20, 14, color);
        label(e.label, x + 24, y - 9, '#c5e1d9', 130);
        label(definition.kind.replaceAll('_', ' '), x + 24, y + 51, '#c5e1d9', 125);
        if (isLoad) {
          label(`${definition.amount} u → ${m.targets.find(t => t.id === s.configuration[e.controlId])?.label || 'sin destino'}`, x + 24, y + 70, color, 125);
          for (let i = 0; i < Math.min(definition.amount, 6); i++) rect(x + 9 + i * 5, y + 28, 4, 7, color);
        } else {
          const limits = m.allocationRules.filter(r => r.kind === 'capacity').flatMap(r => r.limits).filter(l => l.target === e.controlId);
          const maximum = Math.min(...limits.map(l => l.max)), load = result.loads[e.controlId];
          rect(x + 8, y + 28, 32, 8, '#0a1d25'); rect(x + 8, y + 28, Math.min(32, 32 * load / maximum), 8, bad ? '#ee977a' : '#73babc');
          label(`${load}/${maximum} u`, x + 24, y + 70, bad ? '#ee977a' : '#c5e1d9', 90);
        }
      }
      else if (e.type === 'connection_node') {
        const m = engine.puzzles.get(e.puzzleId).mechanics, selected = s.selectedNode === e.controlId;
        const failed = s.effect && (s.effect.degreeErrors.includes(e.controlId) || s.effect.cycleNodes.includes(e.controlId) ||
          m.edges.some(edge => s.effect.invalidEdges.includes(edge.id) && [edge.source, edge.target].includes(e.controlId)));
        const connected = m.edges.some(edge => (s.effect?.connections || s.connections).includes(edge.id) && [edge.source, edge.target].includes(e.controlId));
        const color = s.solved ? '#86d9ab' : selected ? '#e0bf7e' : failed ? '#ee977a' : connected ? '#73babc' : '#30494f';
        rect(x + 8, y + 4, 32, 35, '#4a686c'); rect(x + 14, y + 8, 20, 14, color);
        for (let i = 0; i < 3; i++) rect(x + 13 + i * 9, y + 29, 5, 5, color);
        if (selected) { ctx.strokeStyle = '#e0bf7e'; ctx.lineWidth = 2; ctx.strokeRect(x + 4, y, 40, 43); }
        label(e.label, x + 24, y - 9, selected ? '#e0bf7e' : '#c5e1d9', 145);
        const nodeKind = m.nodes.find(n => n.id === e.controlId).kind;
        // Material without categories uses one internal kind per node; it says nothing to a player.
        if (!/^nodo_[0-9a-f]+$/.test(nodeKind)) label(nodeKind.replaceAll('_', ' '), x + 24, y + 54, color, 130);
        if (failed) label('Revisa este enlace', x + 24, y + 74, '#ee977a', 150);
      }
      else {
        const network = ['route_network', 'node_connect', 'resource_balance', 'machine_configuration', 'classification_zones', 'timeline_path'].includes(engine.puzzles.get(e.puzzleId)?.archetype);
        const routes = s?.effect?.routes || s?.routes;
        const active = s?.solved || (e.type === 'switch' ? s?.sequence.includes(e.controlId) : !!routes?.[e.controlId]);
        const congested = s?.effect?.congested?.includes(e.controlId);
        const power = network && (e.type === 'console' || congested) && s?.effect && !s.effect.ok ? '#ee977a' : active ? '#86d9ab' : '#30494f';
        rect(x + 8, y + 8, 32, 33, '#0a1d25'); rect(x + 10, y + 4, 28, 28, '#4a686c'); rect(x + 14, y + 8, 20, 14, power);
        rect(x + 14, y + 26, 7, 3, s?.effect && !s.effect.ok ? '#ee977a' : '#d7bd7c');
        const text = e.type === 'router' ? `${e.controlId}${routes?.[e.controlId] ? ' → ' + routes[e.controlId] : ''}` : e.type === 'console' ? s.solved ? 'En marcha' : 'Comprobar' : e.label;
        label(text, x + 24, y - 6, active ? '#b2edc2' : '#b4ccd0', 120);
        if (e.type === 'router') {
          const n = engine.puzzles.get(e.puzzleId).mechanics.nodes.find(n => n.id === e.controlId);
          label(`carga ${s?.effect?.loads?.[e.controlId] || 0}/${n.capacity}`, x + 24, y + 49, congested ? '#ee977a' : '#d0bd91', 80);
          if (congested) for (let i = 0; i < Math.min(6, s.effect.loads[e.controlId]); i++) rect(x + 2 + i * 7, y + 35, 5, 5, '#ee977a');
        }
        if (network && e.type === 'console') {
          for (let i = 0; i < 3; i++) rect(x + 5 + i * 14, y + 37, 10, 5, s.solved ? '#96efbe' : '#30494f');
          if (s.solved || s.effect) label(s.solved ? 'Restaurado' : 'Algo no encaja', x + 24, y + 58, s.solved ? '#96efbe' : '#ee977a', 150);
        }
      }
    }
    const near = engine.nearby()[0], {entity: target, kind} = scenery.goal(engine), pulse = still ? 0 : Math.sin(time * 4) * 3;
    if (target && target !== near && !engine.state.dialogue) {
      const [gx, gy] = screen(target.x + .5, target.y), x = Math.max(26, Math.min(view.width - 26, gx)), away = x !== gx;
      ctx.fillStyle = '#f0c777'; ctx.beginPath();
      if (away) { const side = Math.sign(gx - x), y = Math.max(90, gy + 24); ctx.moveTo(x + side * (14 + pulse), y); ctx.lineTo(x - side * 8, y - 14); ctx.lineTo(x - side * 8, y + 14); }
      else { const y = gy - (kind === 'talk' ? 62 : 34) + pulse; ctx.moveTo(x, y + 9); ctx.lineTo(x - 9, y - 4); ctx.lineTo(x + 9, y - 4); }
      ctx.fill(); ctx.strokeStyle = '#4b3413'; ctx.lineWidth = 2; ctx.stroke();
    }
    if (near && !engine.state.dialogue && !menu) {
      const [x, y] = screen(near.x + .5, near.y), top = y - (near.type === 'npc' ? 74 : 48) + pulse / 2;
      rect(x - 13, top - 14, 26, 24, '#f3f7f1'); rect(x - 13, top + 7, 26, 3, '#8fa6a0');
      ctx.fillStyle = '#17302a'; ctx.font = '700 15px "Trebuchet MS", Verdana, sans-serif'; ctx.textAlign = 'center'; ctx.fillText('E', x, top + 3);
    }
    sparks = sparks.filter(spark => time - spark.at < 1.1);
    for (const spark of sparks) {
      const age = time - spark.at, [x, y] = screen(spark.x, spark.y);
      ctx.globalAlpha = Math.max(0, 1 - age / 1.1); rect(x + spark.dx * age, y + spark.dy * age + 70 * age * age, 6, 6, spark.color); ctx.globalAlpha = 1;
    }
    if (banner && time - banner.at < 3 && !menu) {
      ctx.globalAlpha = still ? 1 : Math.min(1, (3 - (time - banner.at)) * 1.6, (time - banner.at) * 4 + .1);
      ctx.fillStyle = '#0b151be8'; ctx.fillRect(0, 26, view.width, 74); ctx.fillStyle = '#f3e3bd'; ctx.textAlign = 'center';
      ctx.font = '32px Pixel, monospace'; ctx.fillText(banner.text, view.width / 2, 73, view.width - 40); ctx.globalAlpha = 1;
    }
  }
  function lit(x, y) {
    // Colour returns outwards from the console of the place that has just been restored.
    const p = scenery.district(engine, x);
    if (!engine.state.puzzles[p.id].solved) return false;
    const since = restoredAt[engine.region.title + p.id], anchor = engine.entities.get(p.world.anchorEntity);
    return since === undefined || reduced.matches || Math.hypot(x - anchor.x, y - anchor.y) < Math.floor((drawn - since) * 14);
  }
  function enterRegion() {
    look = scenery.place(engine.spec, session?.index || 0); props = scenery.objects(engine, look); sparks = [];
    banner = {text: engine.region.title, at: time};
    $('region-name').textContent = engine.region.title; $('introduction').textContent = engine.spec.introduction;
    document.documentElement.style.setProperty('--place', look.bloom[1]);
  }
  function showMenu(kind) {
    menu = kind; release(); $('menu').hidden = !kind; $('stage').dataset.menu = kind || ''; $('restart-confirm').hidden = true; $('menu-main').hidden = false;
    $('pause').setAttribute('aria-pressed', String(kind === 'pause'));
    if (!kind) return;
    $('menu-kicker').textContent = kind === 'pause' ? 'En pausa' : resuming ? 'Tu viaje te espera' : 'Una aventura con tus apuntes';
    $('start').textContent = kind === 'pause' ? 'Seguir jugando' : resuming ? 'Continuar' : 'Comenzar';
    $('restart').hidden = !resuming && kind === 'start';
    $('start').focus({preventScroll: true});
  }
  function play() { if (menu) { const first = menu === 'start'; showMenu(null); if (first) banner = {text: engine.region.title, at: time}; $('stage').focus({preventScroll: true}); } }
  function action(fn) {
    if (!engine || menu === 'pause') return;
    play(); fn(); if (session) session.advance(); refresh();
  }
  function release() { held = null; }
  function pause() { if (menu === 'pause') play(); else showMenu('pause'); }
  function frame(now) {
    const dt = Math.min((now - last) / 1000 || 0, .1); last = now;
    time += dt;
    if (!menu) { engine.tick(dt); if (held && now - heldAt >= 145) { heldAt = now; engine.move(held); } }
    draw(); requestAnimationFrame(frame);
  }
  try {
    const embedded = $('world-data');
    if (embedded) packageData = JSON.parse(embedded.textContent);
    else {
      const params = new URLSearchParams(location.search), course = params.get('course'), game = params.get('game');
      if (!course && !params.get('demo')) throw new Error('Falta seleccionar la aventura.');
      const response = await fetch(!course ? '/api/v2/demo/package' : game ? `/api/play/${encodeURIComponent(course)}/${encodeURIComponent(game)}/package` : `/api/v2/campaigns/${encodeURIComponent(course)}/package`);
      if (!response.ok) throw new Error('No se pudo cargar la región.');
      packageData = await response.json();
    }
    const config = packageData.config || {}, world = packageData.world;
    session = packageData.campaign ? new core.CampaignSession(packageData.campaign) : null;
    engine = session ? session.engine : new core.WorldEngine(world);
    const storage = localStorageSafe(), scope = (config.courseId || config.sourceHash || world.id) + ':' + (session ? 'campaign' : config.chunkId || world.id);
    tracker = window.MindCraftedBKT.createTracker({scope: config.courseId || config.sourceHash || world.id, storage});
    if(session)session.readMastery=skill=>tracker.get(skill);
    saves = new core.SaveSystem(storage, scope, config.worldHash);
    resuming = saves.load(session || engine);
    if (session) engine = session.engine;
    function configureNPC() {
      engine.npcSystem.configure({profiles:packageData.npcProfiles?.[engine.spec.id] || {},
        readMastery:skill=>tracker.get(skill).mastery,
        provider:typeof window.mindcraftedNPCProvider==='function'?window.mindcraftedNPCProvider:
          /^https?:$/.test(location.protocol)?async(context,{signal})=>{
            const response=await fetch('/api/v2/npc-dialogue',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(context),signal});
            if(!response.ok)throw Error('NPC_PROVIDER_UNAVAILABLE');return response.json();
          }:null});
    }
    configureNPC();
    const events = session ? session.events : engine.events;
    events.on('world.message', event => status(event.text));
    events.on('learning.observation', event => tracker.observe(event.skill, event.correct, {label: event.label, score: event.observations?.solutionQuality !== undefined ? event.observations.solutionQuality * 100 : event.correct ? 100 : 0, observations: event.observations, context:event.boss}));
    events.on('world.changed', () => { if (!saves.save(session || engine)) status('El guardado no está disponible. Puedes continuar en esta sesión.'); refresh(); });
    events.on('region.completed', () => status('Este lugar vuelve a funcionar gracias a ti.'));
    events.on('puzzle.solved', ({puzzleId}) => {
      const p = engine.puzzles.get(puzzleId), anchor = engine.entities.get(p.world.anchorEntity);
      restoredAt[engine.region.title + puzzleId] = time; sound([392, 494, 587, 784]);
      if (!reduced.matches) for (let i = 0; i < 26; i++) sparks.push({x: anchor.x + .5, y: anchor.y + .3, dx: Math.cos(i * 2.4) * (40 + i * 5), dy: -40 - i % 7 * 16, color: look.bloom[i % 3], at: time});
    });
    events.on('puzzle.failed', () => sound([220, 174], .15));
    events.on('entity.interacted', () => sound([523], .07));
    events.on('campaign.region.changed', () => {
      engine.npcSystem.cancel(); engine = session.engine; configureNPC(); release(); camera = {x: 0, y: 0}; uiKey = '';
      enterRegion(); sound([330, 440, 554]);
      status('Entraste en ' + engine.region.title + '. Tu avance está guardado.');
    });
    // A saved page carries its art; the application serves the same files.
    const art = {...Object.fromEntries(scenery.ART.map(id => [id, `/art/${id}.png`])), ...packageData.sprites};
    for (const [id, source] of Object.entries(art)) if (/^(data:image\/png;base64,|\/art\/[a-z0-9-]+\.png$)/.test(source)) { const image = new Image(); image.src = source; sprites[id] = image; }
    $('title').textContent = packageData.title; document.title = packageData.title + ' · MindCrafted';
    enterRegion(); banner = null;
    $('back').href = !session && config.courseId ? '/courses/' + encodeURIComponent(config.courseId) + '/' : '/';
    $('next').href = safeLink(config.nextGameUrl || $('back').href);
    $('interact').onclick = () => action(() => engine.interact());
    $('advance').onclick = () => action(() => engine.advanceDialogue());
    $('hint').onclick = () => action(() => engine.hint());
    $('undo').onclick = () => action(() => engine.undo());
    $('reset').onclick = () => action(() => engine.reset());
    $('pause').onclick = pause;
    $('start').onclick = play;
    $('restart').onclick = () => { $('menu-main').hidden = true; $('restart-confirm').hidden = false; $('restart-no').focus(); };
    $('restart-no').onclick = () => { $('restart-confirm').hidden = true; $('menu-main').hidden = false; $('restart').focus(); };
    $('restart-yes').onclick = $('again').onclick = () => { leaving = true; saves.clear(); tracker.clear(); location.reload(); };
    try { muted = storage?.getItem('mindcrafted_sound') === 'off'; } catch (_) { muted = false; }
    const showSound = () => { $('sound').textContent = muted ? 'Sonido: no' : 'Sonido: sí'; $('sound').setAttribute('aria-pressed', String(!muted)); };
    $('sound').onclick = () => { muted = !muted; try { storage?.setItem('mindcrafted_sound', muted ? 'off' : 'on'); } catch (_) { status('Tu navegador no permite recordar esta preferencia.'); } showSound(); };
    showSound();
    window.addEventListener('keydown', event => {
      if (event.altKey || event.ctrlKey || event.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) return;
      const k = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      if (k === 'Escape') { if (!event.repeat) pause(); return; }
      if (keyMap[k]) { event.preventDefault(); if (!event.repeat && menu !== 'pause') { const direction = keyMap[k]; action(() => engine.move(direction)); held = direction; heldAt = performance.now(); } }
      else if (['e', 'r', 'h', 'z'].includes(k)) { event.preventDefault(); if (!event.repeat) action(() => k === 'e' ? engine.interact() : k === 'r' ? engine.reset() : k === 'z' ? engine.undo() : engine.hint()); }
    });
    window.addEventListener('keyup', event => { if (keyMap[event.key] || keyMap[event.key.toLowerCase()]) release(); });
    window.addEventListener('blur', release);
    const keep = () => { if (!leaving) saves.save(session || engine); };
    document.addEventListener('visibilitychange', () => { release(); keep(); });
    for (const b of document.querySelectorAll('[data-direction]')) {
      b.onpointerdown = event => { event.preventDefault(); b.setPointerCapture(event.pointerId); if (menu === 'pause') return; const direction = b.dataset.direction; action(() => engine.move(direction)); held = direction; heldAt = performance.now(); };
      b.onpointerup = b.onpointercancel = release;
    }
    window.addEventListener('pagehide', keep);
    const resize = () => { view.width = innerWidth <= 600 ? 576 : 864; canvas.width = view.width * density; canvas.height = view.height * density; };
    window.addEventListener('resize', resize); resize();
    if (config.debug === true) {
      Object.defineProperty(window, 'worldEngine', {get: () => engine});
      window.__MINDCRAFTED_TEST__ = {getState: () => engine.snapshot(), getBKT: () => tracker.summary(), getCampaign: () => session?.snapshot(), getView: () => ({camera: {...camera}, cell, density, floor: (x, y) => scenery.floorColor(look, lit(x, y), x, y)})};
    }
    window.render_game_to_text = () => JSON.stringify({coordinates: 'tile coordinates; x right, y down', player: engine.state.player, nearby: engine.nearby(), quests: engine.state.quests, puzzles: engine.state.puzzles, flags: engine.state.flags, dialogue: engine.dialogueLine(), completed: engine.state.completed});
    $('app').hidden = false; $('loading').hidden = true; refresh();
    if (finished) { showMenu(null); $('completion-title').focus({preventScroll: true}); } else showMenu('start'); requestAnimationFrame(frame);
  } catch (error) { $('loading').textContent = 'No se pudo abrir el mundo: ' + error.message; $('loading').dataset.error = 'true'; }
})();
