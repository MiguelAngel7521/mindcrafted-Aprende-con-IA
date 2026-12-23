/* Look of the world: places, people and light. Presentation only; it never changes game state. */
(function (root) {
  'use strict';
  // floor: [asleep, restored], two tones each. The restored tones are the visible reward.
  const PLACES = {
    bosque: {floor: [['#25453d', '#294b42'], ['#3b6b49', '#407250']], wall: ['#2c4a3f', '#1b3029', '#4f7a59'], path: ['#38574a', '#7d8352'],
      tall: ['forest-oak', 'forest-pine', 'forest-pine'], low: ['forest-rock', 'forest-mushrooms', 'forest-fern', 'forest-beehive'], bloom: ['#e88fb0', '#f0c777', '#dfeee2']},
    archivo: {floor: [['#40373a', '#463c3e'], ['#7a5c41', '#826346']], wall: ['#4b3b39', '#2c2222', '#8d6c54'], path: ['#57474c', '#a7584c'],
      tall: ['math-library', 'math-orrery', 'math-board'], low: ['math-crate', 'shared-planter', 'math-table', 'math-balance'], bloom: ['#f0c777', '#d9a066', '#f4e5bd']},
    taller: {floor: [['#2e3c46', '#32424d'], ['#48626b', '#4e6972']], wall: ['#3b4d5a', '#202b35', '#6d8c98'], path: ['#425560', '#6f8f8d'],
      tall: ['tech-server', 'lab-reactor', 'lab-lamp'], low: ['lab-battery', 'lab-coil', 'tech-beacon', 'lab-workbench'], bloom: ['#6fe0d2', '#f0c777', '#cfeef2']},
    cumbre: {floor: [['#353f54', '#39445a'], ['#5f7896', '#6681a0']], wall: ['#465269', '#262e3f', '#90a4bf'], path: ['#4a5672', '#9fb2c7'],
      tall: ['forest-pine', 'forest-rock', 'forest-pine'], low: ['forest-rock', 'forest-fern', 'lab-lamp'], bloom: ['#eaf3ff', '#bcd5f0', '#f0c777']},
    noche: {floor: [['#2c2647', '#31294e'], ['#3d4a72', '#42507a']], wall: ['#3b3158', '#1d1730', '#6e5f9a'], path: ['#43396a', '#7f73ad'],
      tall: ['forest-pine', 'math-orrery', 'lab-reactor'], low: ['forest-rock', 'tech-beacon', 'lab-coil'], bloom: ['#b9a4f0', '#f0c777', '#96efbe']}};
  const ART = ['adventure-explorer-sheet', 'adventure-boss-1', 'adventure-boss-2', 'adventure-boss-3',
    ...new Set(Object.values(PLACES).flatMap(place => [...place.tall, ...place.low]))];
  const JOURNEY = ['bosque', 'archivo', 'taller', 'cumbre'];
  // Original characters on a 16×24 grid; each part is [x, y, w, h, colour].
  const PEOPLE = {
    Nilo: {skin: '#d9a47c', hair: '#e8e4d8', coat: '#8c5a3c', trim: '#f0c777', legs: '#3f3440',
      extra: [[4, 9, 8, 3, 'hair'], [5, 12, 6, 1, 'hair'], [5, 6, 2, 2, '#f4f0dc'], [9, 6, 2, 2, '#f4f0dc'], [7, 6, 2, 1, '#5a4636'], [12, 13, 3, 4, '#f4e5bd'], [12, 14, 3, 1, '#a86a4a']]},
    Alma: {skin: '#8f5f45', hair: '#2b1d2c', coat: '#b5524a', trim: '#f4e5bd', legs: '#2f3f4a',
      extra: [[2, 2, 12, 2, '#d9a066'], [4, 0, 8, 2, '#d9a066'], [4, 1, 8, 1, '#7a4a38'], [3, 4, 2, 9, 'hair'], [11, 4, 2, 9, 'hair'], [14, 6, 1, 17, '#c9a66b'], [13, 5, 3, 1, '#c9a66b']]},
    Iris: {skin: '#f0c9a4', hair: '#d2643f', coat: '#3f7f8c', trim: '#f0c777', legs: '#274450',
      extra: [[4, 2, 8, 2, '#29424c'], [5, 2, 2, 2, '#8fe5e0'], [9, 2, 2, 2, '#8fe5e0'], [2, 3, 2, 5, 'hair'], [12, 3, 2, 5, 'hair'], [3, 15, 10, 1, '#d9a066'], [11, 15, 2, 3, '#d8dfe0']]},
    Bruno: {skin: '#c68a62', hair: '#3a2a22', coat: '#d49a3f', trim: '#3b4d5a', legs: '#3b4d5a',
      extra: [[3, 1, 10, 3, '#e8d9a8'], [2, 4, 12, 1, '#b89a5a'], [5, 9, 6, 2, 'hair'], [5, 12, 1, 6, 'trim'], [10, 12, 1, 6, 'trim'], [2, 12, 2, 6, 'coat'], [12, 12, 2, 6, 'coat']]},
    Vega: {skin: '#e3b590', hair: '#5a4a8c', coat: '#e8edf0', trim: '#8c79c9', legs: '#38405c',
      extra: [[4, 1, 8, 2, 'hair'], [10, 0, 4, 3, 'hair'], [4, 6, 3, 2, '#7fe0d8'], [9, 6, 3, 2, '#7fe0d8'], [7, 6, 2, 1, '#38405c'], [4, 18, 8, 2, 'coat']]},
    Luna: {skin: '#edcc9d', hair: '#47536f', coat: '#6f8fb8', trim: '#f4e5bd', legs: '#2d3850',
      extra: [[3, 3, 2, 10, 'hair'], [11, 3, 2, 10, 'hair'], [7, 13, 2, 2, '#f0c777']]}};

  const hash = text => { let n = 2166136261; for (const c of String(text)) n = Math.imul(n ^ c.charCodeAt(0), 16777619) >>> 0; return n; };
  function place(spec, index = 0) { return PLACES[spec.bosses?.length ? 'noche' : JOURNEY[index % JOURNEY.length]]; }
  function district(engine, x) {
    const puzzles = [...engine.puzzles.values()];
    return puzzles[Math.max(0, Math.min(puzzles.length - 1, Math.floor((x - 1) / 22)))];
  }
  function floorColor(look, lit, x, y) { return look.floor[lit ? 1 : 0][(x + y) % 2]; }
  const grain = (x, y) => (Math.imul(x + 7, 374761393) ^ Math.imul(y + 3, 668265263)) >>> 7;

  /* A solid cell away from the outer walls, separators and block boards is an object. */
  function isObject(engine, x, y) {
    const region = engine.region;
    if (region.tiles[y]?.[x] !== '#' || x <= 0 || y <= 0 || x >= region.width - 1 || y >= region.height - 1 || x % 22 === 21) return false;
    for (const p of engine.puzzles.values()) if (p.archetype === 'push_blocks') {
      const {x: ox, y: oy} = p.world.offset;
      if (x >= ox && y >= oy && y < oy + p.mechanics.board.length && x < ox + p.mechanics.board[0].length) return false;
    }
    return true;
  }
  function objects(engine, look) {
    const found = [], region = engine.region, boss = engine.spec.bosses?.[0];
    for (let y = 1; y < region.height - 1; y++) for (let x = 1; x < region.width - 1; x++) {
      if (!isObject(engine, x, y)) continue;
      if (boss && region.tiles[y][x + 1] === '#' && isObject(engine, x + 1, y)) { found.push({type: 'guardian', x, y, phase: Math.floor((x - 1) / 22)}); x++; continue; }
      const seed = hash(engine.region.title + x + ':' + y), local = (x - 1) % 22, list = local < 8 && (y < 7 || y > 14) ? look.tall : look.low;
      found.push({type: 'scenery', x, y, sprite: list[seed % list.length]});
    }
    return found;
  }

  /* The whole map is painted once at half density; frames only copy the visible part. */
  function paintGround(engine, look, lit) {
    const region = engine.region, cell = 48, layer = document.createElement('canvas');
    layer.width = region.width * cell; layer.height = region.height * cell;
    const ctx = layer.getContext('2d'), fill = (x, y, w, h, color) => { ctx.fillStyle = color; ctx.fillRect(x, y, w, h); };
    for (let y = 0; y < region.height; y++) for (let x = 0; x < region.width; x++) {
      const sx = x * cell, sy = y * cell, seed = grain(x, y), alive = lit(x, y);
      if (region.tiles[y][x] === '#' && !isObject(engine, x, y)) {
        const front = region.tiles[y + 1]?.[x] === '.' || isObject(engine, x, y + 1);
        fill(sx, sy, cell, cell, look.wall[0]); fill(sx, sy, cell, 5, look.wall[2]);
        if (front) { fill(sx, sy + 26, cell, 22, look.wall[1]); for (let i = 0; i < 3; i++) fill(sx + 3 + i * 16 + seed % 4, sy + 30 + (i % 2) * 6, 11, 5, look.wall[0]); }
        else if (seed % 3 === 0) fill(sx + 10 + seed % 20, sy + 16 + seed % 14, 9, 5, look.wall[1]);
        continue;
      }
      const floor = floorColor(look, alive, x, y);
      fill(sx, sy, cell, cell, floor);
      if (y === 9) { fill(sx, sy + 30, cell, 12, look.path[alive ? 1 : 0]); if (seed % 2) fill(sx + 12 + seed % 18, sy + 33, 10, 3, floor); }
      else if (seed % 5 === 0) { const tone = look.wall[alive ? 2 : 0], ox = 10 + seed % 26, oy = 24 + seed % 15; fill(sx + ox, sy + oy, 2, 5, tone); fill(sx + ox + 4, sy + oy - 2, 2, 7, tone); }
      else if (alive && seed % 7 === 1) { const ox = 10 + seed % 24, oy = 24 + seed % 14; fill(sx + ox, sy + oy, 6, 6, look.bloom[seed % 3]); fill(sx + ox + 2, sy + oy + 6, 2, 5, look.wall[2]); }
    }
    return layer;
  }
  /* Colour filters are costly per frame, so each tinted copy is made once. */
  const tints = new Map();
  function tinted(image, filter) {
    if (filter === 'none') return image;
    const key = filter + image.src;
    if (!tints.has(key)) {
      const copy = document.createElement('canvas'); copy.width = image.naturalWidth; copy.height = image.naturalHeight;
      const ctx = copy.getContext('2d'); ctx.filter = filter; ctx.drawImage(image, 0, 0); tints.set(key, copy);
    }
    return tints.get(key);
  }

  function person(ctx, name, x, y, time, still) {
    const who = PEOPLE[name] || PEOPLE.Luna, unit = 3, bob = still ? 0 : Math.round(Math.sin(time * 2.2 + hash(name) % 6)) ;
    const tone = c => who[c] || c;
    const part = (px, py, w, h, color, dy = 0) => { ctx.fillStyle = tone(color); ctx.fillRect(Math.round(x) + px * unit, Math.round(y) + py * unit + dy, w * unit, h * unit); };
    part(5, 19, 2, 4, 'legs'); part(9, 19, 2, 4, 'legs'); part(4, 22, 3, 1, '#1a1a22'); part(9, 22, 3, 1, '#1a1a22');
    part(4, 11, 8, 8, 'coat', bob); part(7, 11, 2, 7, 'trim', bob); part(2, 12, 2, 5, 'coat', bob); part(12, 12, 2, 5, 'coat', bob); part(2, 17, 2, 1, 'skin', bob); part(12, 17, 2, 1, 'skin', bob);
    part(4, 3, 8, 8, 'skin', bob); part(4, 2, 8, 3, 'hair', bob); part(3, 3, 1, 4, 'hair', bob); part(12, 3, 1, 4, 'hair', bob);
    part(6, 7, 1, 1, '#1a1a22', bob); part(9, 7, 1, 1, '#1a1a22', bob); part(7, 9, 2, 1, '#8c4a42', bob);
    for (const [px, py, w, h, color] of who.extra) part(px, py, w, h, color, bob);
  }
  function portrait(name) {
    // The same drawing as in the world, as an inline picture for the dialogue box.
    const who = PEOPLE[name] || PEOPLE.Luna, tone = c => who[c] || c;
    const base = [[4, 11, 8, 5, 'coat'], [7, 11, 2, 5, 'trim'], [2, 12, 2, 4, 'coat'], [12, 12, 2, 4, 'coat'], [4, 3, 8, 8, 'skin'], [4, 2, 8, 3, 'hair'], [3, 3, 1, 4, 'hair'], [12, 3, 1, 4, 'hair'], [6, 7, 1, 1, '#1a1a22'], [9, 7, 1, 1, '#1a1a22'], [7, 9, 2, 1, '#8c4a42']];
    const parts = [...base, ...who.extra].map(([x, y, w, h, c]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${tone(c)}"/>`).join('');
    return 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">${parts}</svg>`);
  }

  /* Where the story continues: who to talk to, what to check or which way to leave. */
  function goal(engine) {
    const find = test => [...engine.entities.values()].find(test);
    for (const p of engine.puzzles.values()) {
      if (engine.state.puzzles[p.id].solved) continue;
      return engine.active(p.id) ? {entity: engine.entities.get(p.world.anchorEntity), kind: 'check'} : {entity: find(e => e.type === 'npc' && e.puzzleId === p.id), kind: 'talk'};
    }
    return {entity: find(e => e.type === 'exit'), kind: 'leave'};
  }
  /* Drawn as vector shapes beside the world, so it never hides anything in it. */
  function minimap(engine) {
    const {width, height} = engine.region, {player} = engine.state, target = goal(engine).entity;
    const box = (x, y, width, height, fill) => ({x, y, width, height, fill});
    const places = [...engine.puzzles.keys()].map((id, i) => box(i * 22 + 1, 1, 20, height - 2, engine.state.puzzles[id].solved ? '#5fa27a' : engine.active(id) ? '#a3803f' : '#3a555e'));
    return {viewBox: `0 0 ${width} ${height}`, shapes: [...places, ...(target ? [box(target.x - .5, target.y - .5, 2.4, 2.4, '#f0c777')] : []), box(player.x - .5, player.y - .5, 2.4, 2.4, '#ffffff')]};
  }
  const api = {scenery: {ART, PLACES, PEOPLE, place, floorColor, isObject, objects, paintGround, tinted, person, portrait, goal, minimap, district, hash}};
  Object.assign(root.MindCraftedWorld ||= {}, api);
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window === 'undefined' ? globalThis : window);
