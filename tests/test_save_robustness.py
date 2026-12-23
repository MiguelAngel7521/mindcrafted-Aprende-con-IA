"""Seeded damage to saves: a bad file may cost progress, never invent it or break the game."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PRELUDE = """
const {WorldEngine, SaveSystem, sequenceResult} = require('./mindcrafted/engine/world/core.js');
const {CampaignSession} = require('./mindcrafted/engine/world/campaign.js');
const {createTracker} = require('./mindcrafted/engine/bkt.js');
const assert = require('assert');
const campaign = JSON.parse(require('fs').readFileSync('mindcrafted/demo/bosque.pkg.json', 'utf8')).campaign;
let seed = 20261222;
const random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
const pick = list => list[Math.floor(random() * list.length)];
const memory = (items = {}) => ({items, getItem: k => items[k] ?? null, setItem: (k, v) => { items[k] = String(v); }, removeItem: k => { delete items[k]; }});
"""


def node(body):
    result = subprocess.run(["node", "-e", PRELUDE + body], text=True, capture_output=True, cwd=ROOT, timeout=110)
    assert result.returncode == 0, result.stderr[-3000:]
    return result.stdout


def test_random_damage_never_grants_progress_or_crashes():
    report = json.loads(node("""
    const world = campaign.regions[0].world, clean = new WorldEngine(world), honest = clean.snapshot();
    const junk = [null, -1, 1e308, 'x', '__proto__', [], {}, true, [null], {x: 'y'}, '<img src=x>', NaN];
    const paths = (value, path = []) => value && typeof value === 'object' ? [path, ...Object.entries(value).flatMap(([k, v]) => paths(v, [...path, k]))] : [path];
    let accepted = 0, rejected = 0;
    for (let round = 0; round < 1500; round++) {
      const raw = JSON.parse(JSON.stringify(honest));
      for (let n = 0; n < 1 + Math.floor(random() * 4); n++) {
        const path = pick(paths(raw).filter(p => p.length)); let at = raw;
        if (!path) break;
        for (const key of path.slice(0, -1)) at = at?.[key];
        if (at && typeof at === 'object') at[path.at(-1)] = structuredClone(pick(junk));
      }
      // Forge every shortcut at once: none is a solution.
      for (const p of Object.values(raw.puzzles || {})) if (p && typeof p === 'object' && !Array.isArray(p)) p.solved = true;
      Object.assign(raw, {completed: true, xp: 99999});
      const engine = new WorldEngine(world);
      if (engine.restore(raw) === false) { rejected++; continue; }
      accepted++;
      const s = engine.state;
      assert.equal(Object.values(s.puzzles).some(p => p.solved), false);
      assert.equal(s.completed, false); assert.equal(s.xp, 0);
      assert(engine.tileFree(s.player.x, s.player.y) && ['up', 'down', 'left', 'right'].includes(s.player.direction), JSON.stringify(s.player));
      engine.move('right'); engine.interact(); engine.snapshot();
    }
    process.stdout.write(JSON.stringify({accepted, rejected}));"""))
    assert report["accepted"] + report["rejected"] == 1500 and report["accepted"] > 100


def test_a_damaged_campaign_save_leaves_the_session_untouched():
    node("""
    const session = new CampaignSession(campaign), before = JSON.stringify(session.snapshot());
    const good = session.snapshot();
    const attacks = [null, [], 'x', 7, {}, {...good, version: 1}, {...good, version: 3}, {...good, currentRegion: 3}, {...good, currentRegion: -1},
      {...good, currentRegion: .5}, {...good, regions: []}, {...good, regions: [...good.regions].reverse()},
      {...good, regions: good.regions.map(r => ({...r, worldHash: '0'.repeat(64)}))}, {...good, regions: good.regions.map(r => ({...r, state: null}))}];
    for (const raw of attacks) {
      assert.equal(session.restore(raw), false, JSON.stringify(raw)?.slice(0, 90));
      assert.equal(JSON.stringify(session.snapshot()), before);
    }
    assert.notEqual(session.restore(good), false);""")


def test_other_versions_and_unavailable_storage_start_clean():
    node("""
    const world = campaign.regions[0].world, engine = new WorldEngine(world), store = memory();
    const saves = new SaveSystem(store, 'curso', 'h');
    engine.move('right'); assert(saves.save(engine));
    const [key] = Object.keys(store.items), saved = JSON.parse(store.items[key]);
    const load = value => { store.items[key] = value; const e = new WorldEngine(world); return [saves.load(e), e.state.player.x]; };
    for (const value of ['', '{', 'null', JSON.stringify({...saved, version: 1}), JSON.stringify({...saved, version: 3}), JSON.stringify({...saved, hash: 'otro'})])
      assert.deepEqual(load(value), [false, new WorldEngine(world).state.player.x]);
    assert.notEqual(load(JSON.stringify(saved))[0], false);
    const blocked = {getItem() { throw Error('denied'); }, setItem() { throw Error('full'); }, removeItem() { throw Error('denied'); }};
    for (const storage of [blocked, null]) {
      const none = new SaveSystem(storage, 'curso', 'h');
      assert.equal(none.save(engine), false); assert.equal(none.load(new WorldEngine(world)), false); none.clear();
    }""")


def test_damaged_learning_records_stay_probabilities():
    node("""
    const junk = [null, 'x', -5, 9, {}, [], '1e999', true];
    for (let round = 0; round < 400; round++) {
      const store = memory(), tracker = createTracker({scope: 'curso', storage: store});
      tracker.observe('regla', true, {label: 'Regla'});
      const [key] = Object.keys(store.items), state = JSON.parse(store.items[key]), record = Object.values(state.skills)[0];
      for (const field of ['mastery', 'attempts', 'correct', 'label']) if (random() < .6) record[field] = pick(junk);
      if (random() < .1) state.skills['curso::regla'] = pick(junk);
      store.items[key] = JSON.stringify(state);
      tracker.observe('regla', random() < .5, {label: 'Regla'});
      const now = tracker.get('regla');
      assert(Number.isFinite(now.mastery) && now.mastery > 0 && now.mastery < 1, JSON.stringify([record, now]));
      assert(Number.isInteger(now.attempts) && now.attempts >= 1 && Number.isInteger(now.correct) && now.correct <= now.attempts, JSON.stringify([record, now]));
    }""")
