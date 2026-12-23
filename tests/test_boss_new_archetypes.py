"""The two V2.8 mechanics compose with the existing boss system, coupled or sequential."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess

import pytest

from mindcrafted.generator import classification_zones_demo, resource_balance_demo, timeline_path_demo
from mindcrafted.generator.world import validate_world
from mindcrafted.generator.world_boss import compile_boss, solve_boss

ROOT = Path(__file__).resolve().parents[1]
TRANSFER = ('La prueba automática permite una capacidad de cuatro unidades en Rápido; '
            'la prueba manual permite cinco unidades en Rápido mediante su reserva adicional.')
BRANCH = """El despliegue de un servicio es un proceso con etapas.
La escritura ocurre antes de la compilación.
La compilación ocurre antes de la prueba automática.
La compilación ocurre antes de la prueba manual.
La prueba automática ocurre antes de la entrega.
La prueba manual ocurre antes de la entrega.
La entrega ocurre antes de la vigilancia.
""" + TRANSFER + "\n"
LINES = BRANCH.splitlines()


def rule(key, line, skill):
    return {'id': key, 'skill': skill, 'description': line, 'evidence': line}


def stage(key, label, optional=False, duration=1):
    return {'id': key, 'label': label, 'optional': optional, 'duration': duration}


def before(a, b, key):
    return {'kind': 'precedence', 'before': a, 'after': b, 'ruleId': key}


def puzzle(pid, concept, stages, rules, goal, educational):
    return {'id': pid, 'title': concept, 'objective': concept, 'introduction': 'El servicio espera.', 'reflection': 'Funciona.',
            'hint': 'Sigue las dependencias.', 'role': 'challenge',
            'knowledge': {'concept': concept, 'learning_action': 'Recorrer el proceso.', 'requiredRules': educational},
            'mechanics': {'archetype': 'timeline_path', 'schemaVersion': 1, 'stages': stages, 'timelineRules': rules,
                          'goals': [{'kind': 'complete', 'stages': goal, 'order': 'strict', 'ruleId': pid + '_all'}]}}


def coupled():
    first = puzzle('deploy', 'Despliegue', [stage('write', 'Escritura'), stage('compile', 'Compilación'), stage('auto', 'Prueba automática', True),
                                          stage('manual', 'Prueba manual', True), stage('ship', 'Entrega'), stage('watch', 'Vigilancia')],
                   [before('write', 'compile', 'd1'), before('compile', 'auto', 'd2'), before('compile', 'manual', 'd3'),
                    before('auto', 'ship', 'd4'), before('manual', 'ship', 'd5'), before('ship', 'watch', 'd6'),
                    {'kind': 'one_of', 'stages': ['auto', 'manual'], 'ruleId': 'choice'}], ['write', 'compile', 'ship', 'watch'],
                   [rule(f'd{i}', LINES[i], 'deploy') for i in range(1, 7)] + [rule('choice', LINES[7], 'tradeoff'), rule('deploy_all', LINES[1], 'deploy')])
    second = deepcopy(resource_balance_demo.blueprint()['puzzles'][0])
    third = deepcopy(classification_zones_demo.blueprint()['puzzles'][0])
    phases = [{'id': 'one', 'next': 'two', 'puzzle': first, 'bindings': [],
               'exports': [{'variable': 'budget', 'kind': 'stage_visited', 'controlId': 'auto', 'ruleId': 'choice', 'evidence': TRANSFER,
                            'cases': [{'when': True, 'value': 4}, {'when': False, 'value': 5}]}]},
              {'id': 'two', 'next': 'three', 'puzzle': second, 'exports': [],
               'bindings': [{'variable': 'budget', 'kind': 'resource_capacity', 'ruleId': 'capacity', 'targetId': 'fast', 'evidence': TRANSFER}]},
              {'id': 'three', 'next': None, 'puzzle': third, 'bindings': [], 'exports': []}]
    return (boss(phases, [{'id': 'budget', 'label': 'Capacidad de Rápido', 'values': [4, 5]}]),
            BRANCH + resource_balance_demo.SOURCE + classification_zones_demo.SOURCE)


def boss(phases, shared):
    return {'schemaVersion': 1, 'id': 'encounter', 'title': 'Encuentro', 'introduction': 'Todo falla a la vez.',
            'requiredSkills': sorted({r['skill'] for p in phases for r in p['puzzle']['knowledge']['requiredRules']}),
            'requiredConcepts': [p['puzzle']['knowledge']['concept'] for p in phases], 'sharedState': shared, 'phases': phases,
            'failurePolicy': 'retry_current', 'hintPolicy': 'current_phase',
            'completion': {'flag': 'encounter_done', 'xpBonus': 100, 'description': 'El sistema vuelve a funcionar.'}}


def sequential():
    phases = [{'id': 'a', 'next': 'b', 'bindings': [], 'exports': [], 'puzzle': deepcopy(classification_zones_demo.blueprint()['puzzles'][0])},
              {'id': 'b', 'next': None, 'bindings': [], 'exports': [], 'puzzle': deepcopy(timeline_path_demo.blueprint()['puzzles'][0])}]
    return boss(phases, []), classification_zones_demo.SOURCE + timeline_path_demo.SOURCE


def test_route_choice_changes_the_capacity_available_later():
    design, source = coupled()
    world = compile_boss(design, source, prior_skills=design['requiredSkills'])
    report = validate_world(world, source)
    assert report['ok'], report['errors']
    proof = solve_boss(world['bosses'][0], {p['id']: p for p in world['puzzles']}, source, world['priorSkills'])
    assert {v['shared']['budget'] for v in proof['variantProofs'] if v['phaseId'] == 'two'} == {4, 5}
    assert proof['causalityWitnesses'][0]['variable'] == 'budget' and len(proof['route']) == 3


def test_browser_engine_applies_the_same_transfer():
    design, source = coupled()
    world = compile_boss(design, source, prior_skills=design['requiredSkills'])
    script = """
    const {WorldEngine} = require('./mindcrafted/engine/world/core.js');
    const world = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
    for (const branch of ['auto', 'manual']) {
      const e = new WorldEngine(world), p = e.puzzles.get('deploy');
      e.state.quests[e.quest('deploy').id] = 'active'; e.state.puzzles.deploy.configuration = ['write', 'compile', branch, 'ship', 'watch'];
      const {timelinePath} = require('./mindcrafted/engine/world/timeline-path.js');
      e.assess(p, timelinePath.result(p.mechanics, e.state.puzzles.deploy.configuration));
      const saved = e.snapshot(), again = new WorldEngine(world); again.restore(saved);
      out[branch] = [e.state.bosses.encounter.shared.budget, again.state.bosses.encounter.shared.budget,
        again.puzzles.get('balance').mechanics.allocationRules.find(r => r.kind === 'capacity').limits.find(l => l.target === 'fast').max];
    }
    process.stdout.write(JSON.stringify(out));"""
    result = subprocess.run(['node', '-e', script], input=json.dumps(world), text=True, capture_output=True, cwd=ROOT, check=True)
    assert json.loads(result.stdout) == {'auto': [4, 4, 4], 'manual': [5, 5, 5]}


def test_material_without_quantities_uses_distinct_mechanics_in_sequence():
    design, source = sequential()
    world = compile_boss(design, source, prior_skills=design['requiredSkills'])
    assert validate_world(world, source)['ok'] and world['bosses'][0]['sharedState'] == []
    repeated = deepcopy(design)
    repeated['phases'][1]['puzzle'] = dict(deepcopy(design['phases'][0]['puzzle']), id='again')
    repeated['requiredSkills'] = sorted({r['skill'] for r in design['phases'][0]['puzzle']['knowledge']['requiredRules']})
    repeated['requiredConcepts'] = repeated['requiredConcepts'][:1] * 2
    with pytest.raises(ValueError, match='BOSS_SHARED_STATE_ERROR'):
        compile_boss(repeated, source, prior_skills=design['requiredSkills'])


def test_untaught_skill_is_still_rejected():
    design, source = sequential()
    with pytest.raises(ValueError, match='BOSS_CONCEPT_NOT_PREVIOUSLY_INTRODUCED'):
        compile_boss(design, source, prior_skills=design['requiredSkills'][1:])
