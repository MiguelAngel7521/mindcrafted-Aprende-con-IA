"""Variety is measured over grounded materials; fit always outranks novelty."""
from copy import deepcopy
import json
from pathlib import Path
import random

import pytest

from mindcrafted.generator import (classification_zones_demo, machine_configuration_demo, node_connect_demo,
                                   resource_balance_demo, timeline_path_demo)
from mindcrafted.generator.archetypes import MODULES, NAMES, schema_version
from mindcrafted.generator.diversity import measure, select_corpus, verify
from mindcrafted.generator.knowledge_features import (LearningObjective, build_structure_graph, extract_features,
                                                     membership, precedence)
from mindcrafted.generator.mechanic_selector import MechanicSelector, PROFILE_BY_ID, eligibility

MATERIALS = json.loads((Path(__file__).parent / 'fixtures/diversity/materials.json').read_text())
FIXTURES = {'node_connect': node_connect_demo, 'resource_balance': resource_balance_demo,
            'machine_configuration': machine_configuration_demo, 'classification_zones': classification_zones_demo,
            'timeline_path': timeline_path_demo}


def select(source, **kwargs):
    history = kwargs.pop('history', ())
    return MechanicSelector().select(build_structure_graph(source), source,
                                     LearningObjective('objective', 'Comprender', **kwargs), history=history)


@pytest.mark.parametrize('material', MATERIALS, ids=lambda m: m['id'])
def test_each_material_selects_the_mechanic_its_structure_supports(material):
    result = select(material['source'])
    assert (result['status'], result['selectedMechanic']) == (material['expectedStatus'], material['expectedMechanic'])


def test_corpus_is_varied_without_randomness_or_forced_novelty():
    rows = select_corpus(MATERIALS)
    metrics = verify(measure(rows))
    assert rows == select_corpus(deepcopy(MATERIALS))
    assert metrics['distinctMechanics'] == 5 and metrics['dominantShare'] < .5
    assert metrics['meanEducationalFit'] >= .8
    # Consecutive repeats remain when they are the best teaching option.
    assert metrics['longestConsecutiveRun'] >= 3 and metrics['avoidableRepeats'] == []
    assert set(metrics['withoutMechanic']) == {m['id'] for m in MATERIALS if m['expectedStatus'] == 'NO_ELIGIBLE_MECHANIC'}


@pytest.mark.parametrize('seed', [1, 2, 3])
def test_order_of_materials_only_changes_exact_ties(seed):
    shuffled = random.Random(seed).sample(MATERIALS, len(MATERIALS))
    expected = {m['id']: m['expectedMechanic'] for m in MATERIALS}
    for row in select_corpus(shuffled):
        if row['margin'] != 0:
            assert row['selected'] == expected[row['id']]
    verify(measure(select_corpus(shuffled)))


def test_collapsed_corpus_is_reported_as_a_defect():
    rows = [dict(select_corpus(MATERIALS[:1])[0], id=f'm{i}') for i in range(10)]
    with pytest.raises(ValueError, match='DIVERSITY_ERROR'):
        verify(measure(rows))


def test_history_never_beats_better_educational_fit():
    source = classification_zones_demo.SOURCE
    assert select(source, history=['classification_zones'] * 8)['selectedMechanic'] == 'classification_zones'
    tie = next(m for m in MATERIALS if m['id'] == 'ambiguo')['source']
    assert select(tie)['selectedMechanic'] is None
    assert select(tie, history=['machine_configuration'] * 2)['selectedMechanic'] == 'resource_balance'


def test_registry_profiles_modules_and_fixtures_cover_the_same_five_mechanics():
    assert set(NAMES) == set(PROFILE_BY_ID) == set(FIXTURES) == set(MODULES) and len(NAMES) == 5
    assert len({schema_version(n) for n in NAMES}) == 5
    for name, module in FIXTURES.items():
        assert select(module.SOURCE)['selectedMechanic'] == name
        assert MODULES[name].eligibility(module.SOURCE) == eligibility(module.SOURCE, name)


@pytest.mark.parametrize('quote,category,members,reason', [
    ('La ballena es un mamífero porque amamanta a sus crías', 'mamífero', ['ballena'], 'amamanta a sus crías'),
    ('Leones y tigres pertenecen a los felinos', 'felinos', ['Leones', 'tigres'], None),
    ('Los metales incluyen a hierro, cobre y zinc', 'metales', ['hierro', 'cobre', 'zinc'], None),
    ('Tipos de energía: solar, eólica y nuclear', 'energía', ['solar', 'eólica', 'nuclear'], None),
    ('RAM is a type of volatile memory', 'volatile memory', ['RAM'], None),
    ('A whale is a mammal because it nurses its calves', 'mammal', ['whale'], 'it nurses its calves')])
def test_taxonomy_grammar_reads_literal_labels(quote, category, members, reason):
    assert membership(quote) == {'category': category, 'members': members, 'reason': reason}


@pytest.mark.parametrize('quote,before,after', [
    ('La siembra ocurre antes de la cosecha', 'siembra', 'cosecha'),
    ('La cosecha ocurre después de la siembra', 'siembra', 'cosecha'),
    ('Después de la siembra, se riega el campo', 'siembra', 'se riega el campo'),
    ('Antes de la cosecha, se afilan las hoces', 'se afilan las hoces', 'cosecha'),
    ('La lluvia da paso a la infiltración', 'lluvia', 'infiltración'),
    ('The seed is followed by the sprout', 'seed', 'sprout'),
    ('The harvest follows the summer', 'summer', 'harvest')])
def test_sequence_grammar_keeps_direction(quote, before, after):
    assert precedence(quote) == {'before': before, 'after': after}


@pytest.mark.parametrize('quote', ['El sistema funciona bien', 'La fotosíntesis es un proceso', 'Un mundo de colores y sonidos',
                                   'Hay que pensar antes de actuar en cualquier circunstancia que la vida nos presente cada mañana sin aviso alguno'])
def test_unsupported_prose_yields_nothing(quote):
    assert membership(quote) is None and precedence(quote) is None


def test_numbered_lists_need_a_process_cue_and_keep_exact_evidence():
    steps = 'Pasos del algoritmo:\n1. Leer datos\n2. Validar datos\n3. Ordenar datos\n4. Guardar datos\n'
    graph = build_structure_graph(steps)
    assert [r['order'] for r in graph['relations']] == [
        {'before': 'Leer datos', 'after': 'Validar datos'}, {'before': 'Validar datos', 'after': 'Ordenar datos'},
        {'before': 'Ordenar datos', 'after': 'Guardar datos'}]
    for r in graph['relations']:
        assert steps[r['evidence']['start']:r['evidence']['end']] == r['evidence']['quote']
    assert build_structure_graph('Frutas favoritas\n1. Pera dulce\n2. Uva verde\n3. Kiwi maduro\n')['relations'] == []


def test_cycle_in_the_source_is_not_presented_as_a_process():
    source = next(m for m in MATERIALS if m['id'] == 'orden_contradictorio')['source']
    features = extract_features(build_structure_graph(source), source, LearningObjective('o', 'x'))
    assert features['sequenceCount'] == 4 and features['sequenceDepth'] == 0
