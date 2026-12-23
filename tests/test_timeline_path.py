"""timeline_path: contract, diagnosis, branches, proof, parity and recovery."""
from copy import deepcopy
import json
from pathlib import Path
import random
import subprocess

import pytest

from mindcrafted.generator import timeline_path as timeline
from mindcrafted.generator.timeline_path_demo import SOURCE, blueprint
from mindcrafted.generator.world import compile_world, validate_world
from mindcrafted.generator.world_schema import TimelinePath
from mindcrafted.generator.world_solver import solve_puzzle

ROOT = Path(__file__).resolve().parents[1]
ORDER = ['luz', 'agua', 'atp', 'carbono', 'glucosa']


@pytest.fixture
def mechanics():
    return deepcopy(blueprint()['puzzles'][0]['mechanics'])


@pytest.fixture
def branching():
    """A process with a prerequisite, an alternative and a time budget."""
    return {'archetype': 'timeline_path', 'schemaVersion': 1,
            'stages': [{'id': 'plan', 'label': 'Plan', 'optional': False, 'duration': 1},
                       {'id': 'build', 'label': 'Construcción', 'optional': False, 'duration': 2},
                       {'id': 'manual', 'label': 'Prueba manual', 'optional': True, 'duration': 5},
                       {'id': 'auto', 'label': 'Prueba automática', 'optional': True, 'duration': 1},
                       {'id': 'release', 'label': 'Entrega', 'optional': False, 'duration': 1}],
            'timelineRules': [{'kind': 'precedence', 'before': 'plan', 'after': 'build', 'ruleId': 'r1'},
                              {'kind': 'prerequisite', 'stage': 'release', 'requires': ['build'], 'ruleId': 'r2'},
                              {'kind': 'precedence', 'before': 'auto', 'after': 'release', 'ruleId': 'r3'},
                              {'kind': 'precedence', 'before': 'build', 'after': 'auto', 'ruleId': 'r6'},
                              {'kind': 'one_of', 'stages': ['manual', 'auto'], 'ruleId': 'r4'},
                              {'kind': 'duration', 'max': 6, 'unit': 'días', 'ruleId': 'r5'}],
            'goals': [{'kind': 'complete', 'stages': ['plan', 'build', 'release'], 'order': 'strict', 'ruleId': 'g'}]}


def rule_ids(m):
    return {r['ruleId'] for r in m['timelineRules'] + m['goals']}


PARITY = """
const {timelinePath: t} = require('./mindcrafted/engine/world/timeline-path.js');
const {m, states, walks} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const run = walk => { let s = t.initial(m); const seen = []; for (const a of walk) { s = t.transition(m, s, a); seen.push(s); } return seen; };
process.stdout.write(JSON.stringify({results: states.map(s => t.result(m, s)), walks: walks.map(run)}));
"""


def test_schema_export_matches_python_contract():
    path = ROOT / 'mindcrafted/engine/world/timeline-path.schema.json'
    assert json.loads(path.read_text()) == TimelinePath.model_json_schema()


def test_fixture_has_one_order_and_every_dependency_is_causal():
    puzzle = compile_world(blueprint(), SOURCE, difficulty='hard')['puzzles'][0]
    proof = solve_puzzle(puzzle)
    assert proof['solution'] == ORDER and proof['solutionCount'] == 1
    assert set(proof['ablationWitnesses']) == rule_ids(puzzle['mechanics'])
    assert proof['randomSuccessProbability'] <= .01


def test_branches_prerequisites_and_duration_decide_the_route(branching):
    timeline.validate(branching, rule_ids(branching))
    ok = lambda path: timeline.simulate(branching, path)
    assert ok(['plan', 'build', 'auto', 'release'])['ok']
    slow = ok(['plan', 'build', 'manual', 'release'])
    assert not slow['ok'] and [f['kind'] for f in slow['failures']] == ['duration'] and slow['duration'] == 9
    assert 'one_of' in [f['kind'] for f in ok(['plan', 'build', 'release'])['failures']]
    assert 'prerequisite' in [f['kind'] for f in ok(['plan', 'release', 'build', 'auto'])['failures']]
    assert 'complete' in [f['kind'] for f in ok(['plan', 'build', 'auto'])['failures']]


@pytest.mark.parametrize('mutate,error', [
    (lambda m: m['timelineRules'][3].update(before='carbono', after='luz'), 'CYCLIC_SEQUENCE'),
    (lambda m: m['timelineRules'][0].update(before='agua'), 'CYCLIC_SEQUENCE'),
    (lambda m: m['timelineRules'][0].update(before='oxigeno'), 'MISSING_PREREQUISITE'),
    (lambda m: m['timelineRules'][0].update(before='luz', after='atp'), 'AMBIGUOUS_REQUIRED_ORDER'),
    (lambda m: m['goals'][0].update(stages=ORDER[:4]), 'REFERENCE_ERROR'),
    (lambda m: m['stages'][1].update(id='luz'), 'REFERENCE_ERROR'),
    (lambda m: m['stages'].__delitem__(slice(3, None)), 'SCHEMA_ERROR'),
    (lambda m: m.update(onSolve='openDoor()'), 'SCHEMA_ERROR'),
])
def test_defective_sequences_are_diagnosed(mechanics, mutate, error):
    mutate(mechanics)
    with pytest.raises(ValueError, match=error):
        timeline.validate(mechanics, rule_ids(mechanics))


def test_alternative_requiring_its_rival_is_unreachable(branching):
    branching['timelineRules'].append({'kind': 'prerequisite', 'stage': 'manual', 'requires': ['auto'], 'ruleId': 'r7'})
    with pytest.raises(ValueError, match='UNREACHABLE_STAGE'):
        timeline.validate(branching, rule_ids(branching))


def test_partial_order_accepts_several_valid_routes(mechanics):
    mechanics['timelineRules'][0].update(before='luz', after='atp')
    mechanics['goals'][0]['order'] = 'partial'
    timeline.validate(mechanics, rule_ids(mechanics))
    assert timeline.simulate(mechanics, ORDER)['ok'] and timeline.simulate(mechanics, ['agua', 'luz', 'atp', 'carbono', 'glucosa'])['ok']


def test_transition_appends_steps_back_and_ignores_middle_stages(mechanics):
    step = lambda path, stage: timeline.transition(mechanics, path, {'type': 'control', 'controlId': stage})
    path = step(step([], 'luz'), 'agua')
    assert path == ['luz', 'agua'] and step(path, 'luz') == path and step(path, 'agua') == ['luz']
    for action in ({}, {'type': 'solve'}, {'type': 'control', 'controlId': 'x'}):
        with pytest.raises(ValueError, match='ACTION_ERROR'):
            timeline.transition(mechanics, path, action)
    for state in (['luz', 'luz'], ['x'], {'luz': 1}, [1]):
        with pytest.raises(ValueError, match='STATE_ERROR'):
            timeline.simulate(mechanics, state)


@pytest.mark.parametrize('name', ['mechanics', 'branching'])
def test_python_and_browser_modules_agree_exhaustively(request, name):
    m = request.getfixturevalue(name)
    rng = random.Random(41)
    ids = [s['id'] for s in m['stages']]
    walks = [[{'type': 'control', 'controlId': rng.choice(ids)} for _ in range(25)] for _ in range(60)]
    states = timeline.states(m)
    result = subprocess.run(['node', '-e', PARITY], input=json.dumps({'m': m, 'states': states, 'walks': walks}),
                            text=True, capture_output=True, cwd=ROOT, check=True)
    answer = json.loads(result.stdout)
    assert answer['results'] == [timeline.simulate(m, s) for s in states]
    for walk, seen in zip(walks, answer['walks']):
        path = []
        for action, observed in zip(walk, seen):
            path = timeline.transition(m, path, action)
            assert path == observed


def test_any_wrong_route_can_be_walked_back(mechanics):
    rng = random.Random(9)
    for _ in range(100):
        path = rng.sample(ORDER, rng.randint(0, 5))
        while path:
            path = timeline.transition(mechanics, path, {'type': 'control', 'controlId': path[-1]})
        for stage in ORDER:
            path = timeline.transition(mechanics, path, {'type': 'control', 'controlId': stage})
        assert timeline.simulate(mechanics, path)['ok']


def test_checkpoints_are_physical_and_shuffled():
    world = compile_world(blueprint(), SOURCE, difficulty='hard')
    stages = [e for e in world['regions'][0]['entities'] if e['type'] == 'timeline_stage']
    assert {e['controlId'] for e in stages} == set(ORDER) and [e['controlId'] for e in stages] != ORDER
    assert validate_world(world, SOURCE)['ok']
