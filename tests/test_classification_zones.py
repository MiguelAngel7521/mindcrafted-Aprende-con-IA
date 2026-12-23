"""classification_zones: contract, diagnosis, exhaustive proof, parity and recovery."""
from copy import deepcopy
import json
from pathlib import Path
import random
import subprocess

import pytest

from mindcrafted.generator import classification_zones as zones
from mindcrafted.generator.classification_zones_demo import SOURCE, blueprint
from mindcrafted.generator.world import compile_world, validate_world
from mindcrafted.generator.world_schema import ClassificationZones
from mindcrafted.generator.world_solver import solve_puzzle

ROOT = Path(__file__).resolve().parents[1]
SOLUTION = {'ballena': 'sala_mamiferos', 'murcielago': 'sala_mamiferos', 'pinguino': 'sala_aves',
            'avestruz': 'sala_aves', 'tortuga': 'sala_reptiles', 'serpiente': 'sala_reptiles'}


@pytest.fixture
def mechanics():
    return deepcopy(blueprint()['puzzles'][0]['mechanics'])


def rule_ids(m):
    return {r['ruleId'] for r in m['classificationRules'] + m['goals']}


def node(script, payload):
    result = subprocess.run(['node', '-e', script], input=json.dumps(payload), text=True, capture_output=True, cwd=ROOT, check=True)
    return json.loads(result.stdout)


PARITY = """
const {classificationZones: z} = require('./mindcrafted/engine/world/classification-zones.js');
const {m, states, walks} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const run = walk => { let s = {configuration: z.initial(m), carrying: null}; const seen = [];
  for (const action of walk) { s = z.transition(m, s, action); seen.push(s); } return seen; };
process.stdout.write(JSON.stringify({results: states.map(s => z.result(m, s)), walks: walks.map(run)}));
"""


def test_schema_export_matches_python_contract():
    path = ROOT / 'mindcrafted/engine/world/classification-zones.schema.json'
    assert json.loads(path.read_text()) == ClassificationZones.model_json_schema()


def test_fixture_is_uniquely_solvable_and_every_rule_is_causal():
    world = compile_world(blueprint(), SOURCE, difficulty='hard')
    puzzle = world['puzzles'][0]
    proof = solve_puzzle(puzzle)
    assert proof['solution'] == SOLUTION and proof['solutionCount'] == 1
    assert set(proof['ablationWitnesses']) == rule_ids(puzzle['mechanics'])
    assert proof['randomSuccessProbability'] <= .1 and proof['randomSuccessRate'] <= .1
    for rule, state in proof['ablationWitnesses'].items():
        assert not zones.simulate(puzzle['mechanics'], state)['ok']
        assert zones.simulate(puzzle['mechanics'], state, rule)['ok']


def test_solution_actions_replay_through_the_real_transition(mechanics):
    puzzle = compile_world(blueprint(), SOURCE, difficulty='hard')['puzzles'][0]
    state = zones.start(mechanics)
    for action in solve_puzzle(puzzle)['actions']:
        state = zones.transition(mechanics, state, action)
    assert state == {'configuration': SOLUTION, 'carrying': None}


@pytest.mark.parametrize('mutate,error', [
    (lambda m: m['items'][0].update(properties=['pulmones']), 'ITEM_WITHOUT_VALID_ZONE'),
    (lambda m: m['items'][0].update(properties=['leche', 'plumas']), 'AMBIGUOUS_CLASSIFICATION'),
    (lambda m: m['classificationRules'][0].update(excludes=['leche']), 'CONTRADICTORY_RULES'),
    (lambda m: m['classificationRules'][0].update(zone='missing'), 'REFERENCE_ERROR'),
    (lambda m: m['classificationRules'][0].update(requires=['missing']), 'REFERENCE_ERROR'),
    (lambda m: m['items'][0].update(properties=['missing']), 'REFERENCE_ERROR'),
    (lambda m: m['items'][1].update(id='ballena'), 'REFERENCE_ERROR'),
    (lambda m: m['zones'][0].update(id='__proto__'), 'SCHEMA_ERROR'),
    (lambda m: m['items'][0].update(clue='Pertenece a los Mamíferos.'), 'SPOILER_ERROR'),
    (lambda m: m['zones'].append({'id': 'vacia', 'label': 'Peces'}), 'REFERENCE_ERROR'),
    (lambda m: m.update(script='alert(1)'), 'SCHEMA_ERROR'),
    (lambda m: m['items'].__delitem__(slice(2, None)), 'SCHEMA_ERROR'),
])
def test_defective_taxonomies_are_diagnosed(mechanics, mutate, error):
    mutate(mechanics)
    with pytest.raises(ValueError, match=error):
        zones.validate(mechanics, rule_ids(mechanics))


def test_exclusion_rule_disambiguates_and_is_enforced(mechanics):
    # "Vive en el agua" alone would accept whales; the exclusion encodes the academic exception.
    mechanics['classificationRules'][2]['excludes'] = ['leche']
    zones.validate(mechanics, rule_ids(mechanics))
    mechanics['items'][4]['properties'].append('leche')
    with pytest.raises(ValueError, match='CONTRADICTORY_RULES|ITEM_WITHOUT|AMBIGUOUS'):
        mechanics['classificationRules'][0]['excludes'] = ['escamas']
        zones.validate(mechanics, rule_ids(mechanics))


def test_unlinked_educational_rule_is_rejected():
    design = blueprint()
    design['puzzles'][0]['knowledge']['requiredRules'].append(
        dict(design['puzzles'][0]['knowledge']['requiredRules'][0], id='decorativa'))
    with pytest.raises(ValueError, match='REFERENCE_ERROR'):
        compile_world(design, SOURCE, difficulty='hard')


def test_invented_evidence_is_rejected():
    design = blueprint()
    design['puzzles'][0]['knowledge']['requiredRules'][0]['evidence'] = 'Los peces son mamíferos.'
    with pytest.raises(ValueError, match='evidencia'):
        compile_world(design, SOURCE, difficulty='hard')


@pytest.mark.parametrize('action', [{}, {'type': 'solve'}, {'type': 'control'}, {'type': 'control', 'controlId': 'x'},
                                    {'type': 'control', 'controlId': 'ballena', 'zone': 'sala_mamiferos'}])
def test_undeclared_actions_never_change_state(mechanics, action):
    state = zones.start(mechanics)
    with pytest.raises(ValueError, match='ACTION_ERROR'):
        zones.transition(mechanics, state, action)
    assert state == zones.start(mechanics)


def test_python_and_browser_modules_agree_on_every_state_and_random_walk(mechanics):
    rng = random.Random(77)
    states = rng.sample(zones.states(mechanics), 700)
    controls = [c['id'] for c in mechanics['items'] + mechanics['zones']]
    walks = [[{'type': 'control', 'controlId': rng.choice(controls)} if rng.random() < .95 else {'type': 'reset'}
              for _ in range(40)] for _ in range(60)]
    answer = node(PARITY, {'m': mechanics, 'states': states, 'walks': walks})
    assert answer['results'] == [zones.simulate(mechanics, s) for s in states]
    for walk, seen in zip(walks, answer['walks']):
        state = zones.start(mechanics)
        for action, observed in zip(walk, seen):
            state = zones.transition(mechanics, state, action)
            assert state == observed


def test_every_reachable_state_recovers_without_reset(mechanics):
    rng = random.Random(2026)
    controls = [c['id'] for c in mechanics['items'] + mechanics['zones']]
    for _ in range(100):
        state = zones.start(mechanics)
        for _ in range(rng.randint(0, 30)):
            state = zones.transition(mechanics, state, {'type': 'control', 'controlId': rng.choice(controls)})
        for item, zone in SOLUTION.items():
            if state['configuration'][item] == zone:
                continue
            if state['carrying'] != item:
                state = zones.transition(mechanics, state, {'type': 'control', 'controlId': item})
            state = zones.transition(mechanics, state, {'type': 'control', 'controlId': zone})
        assert zones.simulate(mechanics, state['configuration'])['ok']


def test_world_places_every_object_and_never_reveals_the_answer_by_position():
    world = compile_world(blueprint(), SOURCE, difficulty='hard')
    entities = world['regions'][0]['entities']
    stands = sorted((e for e in entities if e['type'] == 'classification_item'), key=lambda e: (e['y'], e['x']))
    assert {e['controlId'] for e in stands} == set(SOLUTION)
    assert [e['controlId'] for e in stands] != list(SOLUTION)
    assert validate_world(world, SOURCE)['ok']
    # A control of another mechanic, a missing stand and a duplicate all break the contract.
    for mutate in (lambda w: next(e for e in w['regions'][0]['entities'] if e['type'] == 'classification_item').update(type='switch'),
                   lambda w: w['regions'][0]['entities'].remove(next(e for e in w['regions'][0]['entities'] if e['type'] == 'classification_zone'))):
        broken = deepcopy(world)
        mutate(broken)
        assert not validate_world(broken, SOURCE)['ok']
