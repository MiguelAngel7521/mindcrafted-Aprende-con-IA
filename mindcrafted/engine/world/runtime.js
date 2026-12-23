(async function () {
  'use strict';
  const $ = id => document.getElementById(id), core = window.MindCraftedWorld;
  const canvas = $('world'), ctx = canvas.getContext('2d');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let engine, session, packageData, tracker, saves, paused = false, last = 0, held = null, heldAt = 0;
  let uiKey = '', camera = {x: 0, y: 0}, time = 0;
  const sprites = {}, cell = 48;
  const keyMap = {ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', w: 'up', s: 'down', a: 'left', d: 'right'};
  function node(tag, text, cls) { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; }
  function status(text) { $('feedback').textContent = text; }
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
  function refresh() {
    const s = engine.state, p = engine.currentPuzzle(), state = s.puzzles[p.id];
    $('position').textContent = session ? `REGIÓN ${session.index + 1} / ${packageData.campaign.regions.length} · SECTOR ${engine.spec.puzzles.indexOf(p) + 1}` : `SECTOR ${engine.spec.puzzles.indexOf(p) + 1} / ${engine.spec.puzzles.length}`;
    const boss = engine.spec.bosses?.[0], encounter = boss && s.bosses[boss.id];
    if (boss) $('position').textContent = `${boss.title} · FASE ${Math.min(encounter.phaseIndex + 1, boss.phases.length)} / ${boss.phases.length}`;
    $('progress').textContent = `${Object.values(s.puzzles).filter(p => p.solved).length} / ${engine.spec.puzzles.length}`;
    $('xp').textContent = (session ? session.xp : s.xp) + ' XP';
    $('quest-title').textContent = p.title; $('objective').textContent = state.solved ? 'Compuerta abierta. Avanza hacia el este para continuar.' : p.objective;
    const nearby = engine.nearby()[0], line = engine.dialogueLine();
    $('interaction').textContent = s.dialogue ? `${line.speaker} está conversando contigo. El mundo sigue aquí.` : nearby ? `${nearby.label} · ${nearbyClue(nearby)}E para ${nearby.type === 'npc' ? 'conversar' : ACTIONS[nearby.type] ? ACTIONS[nearby.type](s.puzzles[nearby.puzzleId], nearby.controlId) : nearby.type === 'router' ? 'cambiar la ruta' : nearby.type === 'connection_node' ? state.selectedNode ? 'conectar/desconectar con el origen seleccionado' : 'seleccionar como origen' : nearby.type === 'machine_slot' ? 'instalar o retirar un componente' : nearby.type === 'machine_parameter' ? 'ajustar el parámetro' : nearby.type === 'resource_load' ? 'reasignar la carga' : nearby.type === 'resource_target' ? 'inspeccionar capacidad' : nearby.type === 'exit' ? 'continuar' : nearby.type === 'switch' ? 'activar' : 'usar la consola'}.` : state.selectedNode ? 'Origen seleccionado. Camina a otro componente y pulsa E. R reinicia.' : 'Explora el distrito. Acércate a un objeto para interactuar.';
    $('interact').disabled = !nearby && !s.dialogue;
    $('dialogue').hidden = !s.dialogue;
    if (line) { $('speaker').textContent = line.speaker; $('dialogue-text').textContent = line.text; }
    $('completion').hidden = !(session ? session.completed : s.completed);
    $('inventory').textContent = `${(session ? session.inventory : s.inventory).length} núcleos de energía recuperados.`;
    $('undo').disabled = !engine.canUndo((engine.bossSystem.currentPuzzle() || p).id);
    $('reset').disabled = state.solved || !engine.active(p.id) || !!s.dialogue;
    const nextKey = JSON.stringify([p.id, s.quests, tracker.summary().records]);
    if (nextKey !== uiKey) {
      uiKey = nextKey;
      $('missions').replaceChildren(...engine.spec.quests.map(q => node('div', `${s.quests[q.id] === 'complete' ? '✓' : s.quests[q.id] === 'active' ? '◇' : '○'} ${q.title}`, 'mission ' + (s.quests[q.id] || 'locked'))));
      $('rule-list').replaceChildren(...p.knowledge.requiredRules.map(r => { const n = node('p', r.description); n.append(node('small', r.evidence)); return n; }));
      $('mastery').replaceChildren(...tracker.summary().records.map(r => { const n = node('div', r.label + ' · ' + Math.round(r.mastery * 100) + '%', 'skill'); const meter = node('meter'); meter.min = 0; meter.max = 1; meter.value = r.mastery; meter.setAttribute('aria-label', r.label); n.append(meter); return n; }));
    }
  }
  function screen(x, y) { return [(x - camera.x) * cell, (y - camera.y) * cell]; }
  function rect(x, y, w, h, color) { ctx.fillStyle = color; ctx.fillRect(Math.round(x), Math.round(y), w, h); }
  function label(text, x, y, color = '#c5e1d9', max = 130) {
    ctx.font = '12px Pixel, monospace'; ctx.fillStyle = '#0b1820e8';
    const clipped = text.length > 23 ? text.slice(0, 21) + '…' : text;
    const width = Math.min(max, ctx.measureText(clipped).width + 10);
    ctx.fillRect(x - width / 2, y - 11, width, 17); ctx.fillStyle = color; ctx.textAlign = 'center'; ctx.fillText(clipped, x, y + 1, max - 6);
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
      rect(x-20,y-9,40,8,color); label(`FASE ${i+1}`,x,y-20,color);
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
    const {player} = engine.state, region = engine.region;
    const columns = canvas.width / cell;
    const targetX = Math.max(0, Math.min(region.width - columns, player.x - columns / 2 + .5));
    const targetY = Math.max(0, Math.min(region.height - 13, player.y - 7));
    camera.x = reduced.matches ? targetX : camera.x + (targetX - camera.x) * .22;
    camera.y = reduced.matches ? targetY : camera.y + (targetY - camera.y) * .22;
    ctx.imageSmoothingEnabled = false; rect(0, 0, canvas.width, canvas.height, '#11232b');
    for (let y = Math.max(0, Math.floor(camera.y)); y < Math.min(region.height, camera.y + 14); y++) {
      for (let x = Math.max(0, Math.floor(camera.x)); x < Math.min(region.width, camera.x + columns + 1); x++) {
        const [sx, sy] = screen(x, y), wall = region.tiles[y][x] === '#';
        rect(sx, sy, cell, cell, wall ? '#283e45' : (x + y) % 2 ? '#152d34' : '#173137');
        if (wall) { rect(sx + 2, sy + 2, 44, 7, '#42575b'); rect(sx + 3, sy + 13, 42, 25, '#31484e'); rect(sx, sy + 42, 48, 6, '#0b1920'); }
        else { rect(sx, sy, 47, 1, '#254249'); rect(sx + 47, sy, 1, 48, '#0d252b'); if ((x * 17 + y * 13) % 9 === 0) rect(sx + 11, sy + 36, 5, 2, '#34564c'); }
      }
    }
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
    const actors = [...engine.entities.values(), {type: 'player', ...player}];
    for (const p of engine.puzzles.values()) if (p.archetype === 'push_blocks') engine.state.puzzles[p.id].blocks.forEach((b, i) => actors.push({type: 'block', x: b.x + p.world.offset.x, y: b.y + p.world.offset.y, label: p.mechanics.blocks[i].kind}));
    actors.sort((a, b) => a.y - b.y || (a.type === 'goal' ? -1 : 1));
    for (const e of actors) {
      const [x, y] = screen(e.x, e.y), s = engine.state.puzzles[e.puzzleId];
      if (x < -100 || x > canvas.width + 100) continue;
      if (e.type === 'goal') { rect(x + 2, y + 2, 44, 44, '#728c4960'); ctx.strokeStyle = '#b9ca7b'; ctx.lineWidth = 2; ctx.strokeRect(x + 4, y + 4, 40, 40); label(e.label, x + 24, y + 46, '#cddbad', 115); }
      else if (e.type === 'door') {
        if (engine.isOpen(e)) { rect(x + 3, y, 5, 48, '#7fcf9f'); rect(x + 40, y, 5, 48, '#7fcf9f'); }
        else { rect(x + 3, y - 12, 42, 60, '#496776'); rect(x + 10, y - 7, 28, 51, '#213b46'); for (let n = 0; n < 4; n++) rect(x + 11, y + 2 + n * 10, 26, 4, '#c78869'); }
      } else if (e.type === 'exit') { rect(x + 7, y - 8, 34, 51, '#598a72'); rect(x + 11, y - 4, 26, 43, '#a9efba'); label('SALIDA →', x + 24, y - 17, '#b6edc2'); }
      else if (e.type === 'player' || e.type === 'npc') {
        ctx.fillStyle = '#07171b99'; ctx.beginPath(); ctx.ellipse(x + 24, y + 40, 15, 6, 0, 0, Math.PI * 2); ctx.fill();
        const sprite = sprites.player;
        if (sprite?.complete && sprite.naturalWidth) {
          const frames = {down: 0, left: 4, right: 8, up: 12}, frame = e.type === 'npc' ? 0 : frames[player.direction] + (held && !reduced.matches ? Math.floor(time * 8) % 4 : 0);
          if (e.type === 'npc') ctx.filter = 'hue-rotate(100deg)';
          ctx.drawImage(sprite, frame * 32, 0, 32, 48, x + 5, y - 20, 38, 58); ctx.filter = 'none';
        } else { rect(x + 14, y + 7, 20, 29, e.type === 'npc' ? '#bcaada' : '#6cd3aa'); rect(x + 14, y - 3, 20, 17, '#edcc9d'); rect(x + 12, y - 6, 24, 8, '#3f596c'); rect(x + 16, y + 35, 6, 7, '#172129'); rect(x + 27, y + 35, 6, 7, '#172129'); }
        if (e.type === 'npc') label(`${e.label} · ${s.solved ? '✓' : '!'}`, x + 24, y - 24, '#d5c2e9');
        else for (const [id, held] of Object.entries(engine.state.puzzles)) if (held.carrying) {
          relic(held.carrying, x + 24, y - 34, '#e0c98a', 3);
          label(engine.puzzles.get(id).mechanics.items.find(i => i.id === held.carrying).label, x + 24, y - 54, '#ffe9a8');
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
        if (failed) label('REVISAR', x + 24, y + 74, '#ee977a', 100);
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
          label(`${definition.amount} u → ${s.configuration[e.controlId] || 'libre'}`, x + 24, y + 70, color, 125);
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
        label(m.nodes.find(n => n.id === e.controlId).kind.replaceAll('_', ' '), x + 24, y + 54, color, 130);
        if (failed) label('REVISAR RELACIÓN', x + 24, y + 72, '#ee977a', 120);
      }
      else {
        const network = ['route_network', 'node_connect', 'resource_balance', 'machine_configuration', 'classification_zones', 'timeline_path'].includes(engine.puzzles.get(e.puzzleId)?.archetype);
        const routes = s?.effect?.routes || s?.routes;
        const active = s?.solved || (e.type === 'switch' ? s?.sequence.includes(e.controlId) : !!routes?.[e.controlId]);
        const congested = s?.effect?.congested?.includes(e.controlId);
        const power = network && (e.type === 'console' || congested) && s?.effect && !s.effect.ok ? '#ee977a' : active ? '#86d9ab' : '#30494f';
        rect(x + 8, y + 8, 32, 33, '#0a1d25'); rect(x + 10, y + 4, 28, 28, '#4a686c'); rect(x + 14, y + 8, 20, 14, power);
        rect(x + 14, y + 26, 7, 3, s?.effect && !s.effect.ok ? '#ee977a' : '#d7bd7c');
        const text = e.type === 'router' ? `${e.controlId}${routes?.[e.controlId] ? ' → ' + routes[e.controlId] : ''}` : e.type === 'console' ? network && s.solved ? 'SISTEMA ACTIVO' : 'ACTIVAR / CONTROL' : e.label;
        label(text, x + 24, y - 6, active ? '#b2edc2' : '#b4ccd0', 120);
        if (e.type === 'router') {
          const n = engine.puzzles.get(e.puzzleId).mechanics.nodes.find(n => n.id === e.controlId);
          label(`carga ${s?.effect?.loads?.[e.controlId] || 0}/${n.capacity}`, x + 24, y + 49, congested ? '#ee977a' : '#d0bd91', 80);
          if (congested) for (let i = 0; i < Math.min(6, s.effect.loads[e.controlId]); i++) rect(x + 2 + i * 7, y + 35, 5, 5, '#ee977a');
        }
        if (network && e.type === 'console') {
          for (let i = 0; i < 3; i++) rect(x + 5 + i * 14, y + 37, 10, 5, s.solved ? '#96efbe' : '#30494f');
          label(s.solved ? 'DISTRITO CON ENERGÍA' : s.effect ? 'SISTEMA BLOQUEADO' : 'DISTRITO SIN ENERGÍA', x + 24, y + 56, s.solved ? '#96efbe' : '#e0bf7e', 150);
        }
      }
    }
    const near = engine.nearby()[0];
    if (near && !engine.state.dialogue) { const [x, y] = screen(near.x + .5, near.y); label('E', x, y - 41, '#132f25', 20); }
  }
  function action(fn) { if (!paused && engine) { fn(); if (session) session.advance(); refresh(); } }
  function release() { held = null; }
  function pause() { paused = !paused; release(); $('pause-note').hidden = !paused; $('pause').textContent = paused ? 'Continuar · Esc' : 'Pausa · Esc'; }
  function frame(now) {
    const dt = Math.min((now - last) / 1000 || 0, .1); last = now;
    if (!paused) { time += dt; engine.tick(dt); if (held && now - heldAt >= 145) { heldAt = now; engine.move(held); } }
    draw(); requestAnimationFrame(frame);
  }
  try {
    const embedded = $('world-data');
    if (embedded) packageData = JSON.parse(embedded.textContent);
    else {
      const params = new URLSearchParams(location.search), course = params.get('course'), game = params.get('game');
      if (!course) throw new Error('Falta seleccionar el curso.');
      const response = await fetch(game ? `/api/play/${encodeURIComponent(course)}/${encodeURIComponent(game)}/package` : `/api/v2/campaigns/${encodeURIComponent(course)}/package`);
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
    saves.load(session || engine);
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
    events.on('region.completed', () => status('Región completada. Puedes continuar el viaje cuando quieras.'));
    events.on('campaign.region.changed', () => {
      engine.npcSystem.cancel(); engine = session.engine; configureNPC(); release(); camera = {x: 0, y: 0}; uiKey = '';
      $('region-name').textContent = engine.region.title;
      $('introduction').textContent = engine.spec.introduction;
      status('Entraste en ' + engine.region.title + '. Tu progreso anterior está guardado.');
    });
    for (const [id, source] of Object.entries(packageData.sprites || {})) if (/^data:image\/png;base64,/.test(source)) { const image = new Image(); image.src = source; sprites[id] = image; }
    $('title').textContent = packageData.title; document.title = packageData.title + ' · MindCrafted';
    $('region-name').textContent = engine.region.title; $('introduction').textContent = engine.spec.introduction;
    $('back').href = config.courseId ? '/courses/' + encodeURIComponent(config.courseId) + '/' : '/';
    $('next').href = safeLink(config.nextGameUrl || $('back').href);
    $('interact').onclick = () => action(() => engine.interact());
    $('advance').onclick = () => action(() => engine.advanceDialogue());
    $('hint').onclick = () => action(() => engine.hint());
    $('undo').onclick = () => action(() => engine.undo());
    $('reset').onclick = () => action(() => engine.reset());
    $('pause').onclick = pause;
    window.addEventListener('keydown', event => {
      if (event.altKey || event.ctrlKey || event.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) return;
      const k = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      if (k === 'Escape') { if (!event.repeat) pause(); return; }
      if (keyMap[k]) { event.preventDefault(); if (!event.repeat) { held = keyMap[k]; heldAt = performance.now(); action(() => engine.move(held)); } }
      else if (['e', 'r', 'h', 'z'].includes(k)) { event.preventDefault(); if (!event.repeat) action(() => k === 'e' ? engine.interact() : k === 'r' ? engine.reset() : k === 'z' ? engine.undo() : engine.hint()); }
    });
    window.addEventListener('keyup', event => { if (keyMap[event.key] || keyMap[event.key.toLowerCase()]) release(); });
    window.addEventListener('blur', release);
    document.addEventListener('visibilitychange', () => { release(); saves.save(session || engine); });
    for (const b of document.querySelectorAll('[data-direction]')) {
      b.onpointerdown = event => { event.preventDefault(); b.setPointerCapture(event.pointerId); held = b.dataset.direction; heldAt = performance.now(); action(() => engine.move(held)); };
      b.onpointerup = b.onpointercancel = release;
    }
    window.addEventListener('pagehide', () => saves.save(session || engine));
    const resize = () => { canvas.width = innerWidth <= 600 ? 576 : 864; };
    window.addEventListener('resize', resize); resize();
    if (config.debug === true) {
      Object.defineProperty(window, 'worldEngine', {get: () => engine});
      window.__MINDCRAFTED_TEST__ = {getState: () => engine.snapshot(), getBKT: () => tracker.summary(), getCampaign: () => session?.snapshot(), getView: () => ({camera: {...camera}, cell})};
    }
    window.render_game_to_text = () => JSON.stringify({coordinates: 'tile coordinates; x right, y down', player: engine.state.player, nearby: engine.nearby(), quests: engine.state.quests, puzzles: engine.state.puzzles, flags: engine.state.flags, dialogue: engine.dialogueLine(), completed: engine.state.completed});
    $('app').hidden = false; $('loading').hidden = true; refresh(); $('stage').focus(); requestAnimationFrame(frame);
  } catch (error) { $('loading').textContent = 'No se pudo abrir el mundo: ' + error.message; $('loading').dataset.error = 'true'; }
})();
