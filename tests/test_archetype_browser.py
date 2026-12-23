"""Keyboard-only journeys for classification_zones and timeline_path in the real page."""
from contextlib import contextmanager
import shutil

import pytest
from playwright.sync_api import sync_playwright

from mindcrafted.generator import classification_zones_demo, timeline_path_demo
from mindcrafted.generator.world import compile_world
from mindcrafted.generator.world_continuity import install_continuity_guard
from mindcrafted.generator.world_package import make_package, render_html
from test_world_native_routing import Player

SORTED = {'ballena': 'sala_mamiferos', 'murcielago': 'sala_mamiferos', 'pinguino': 'sala_aves',
          'avestruz': 'sala_aves', 'tortuga': 'sala_reptiles', 'serpiente': 'sala_reptiles'}
ORDER = ['luz', 'agua', 'atp', 'carbono', 'glucosa']


@contextmanager
def journey(module):
    world = compile_world(module.blueprint(), module.SOURCE, difficulty='hard')
    package = make_package(world, module.SOURCE)
    package['config']['debug'] = True
    html, errors = render_html(package), []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=shutil.which('chromium') or shutil.which('chromium-browser'))
        try:
            page = browser.new_page(viewport={'width': 1360, 'height': 1050}, reduced_motion='reduce')
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.route('**/*', lambda route: route.fulfill(body=html, content_type='text/html')
                       if route.request.url == 'http://mindcrafted.test/' else route.abort())
            page.goto('http://mindcrafted.test/')
            page.wait_for_function("window.worldEngine && document.getElementById('loading').hidden")
            install_continuity_guard(page)
            yield page, Player(page, world), world['puzzles'][0]
            assert not errors, errors
        finally:
            browser.close()


def tools(page, player, puzzle):
    pid = puzzle['id']
    state = lambda: player.state()['puzzles'][pid]
    bkt = lambda: page.evaluate('__MINDCRAFTED_TEST__.getBKT()')

    def touch(control):
        player.approach(f'{pid}_{control}')
        player.press('e')
    return pid, state, bkt, touch


def test_objects_are_carried_undone_reloaded_and_classified():
    with journey(classification_zones_demo) as (page, player, puzzle):
        pid, state, bkt, touch = tools(page, player, puzzle)
        # Without the mission, objects stay in place.
        touch('ballena')
        assert state()['carrying'] is None and 'Nilo' in page.locator('#feedback').inner_text()
        touch('mentor')
        player.finish_dialogue()
        player.approach(f'{pid}_ballena')
        assert 'Amamanta a sus crías' in page.locator('#interaction').inner_text()
        player.press('e')
        assert state()['carrying'] == 'ballena'
        # An object in hand survives a reload.
        player.reload()
        assert state()['carrying'] == 'ballena'
        touch('sala_aves')
        assert state()['configuration']['ballena'] == 'sala_aves' and state()['carrying'] is None
        player.press('z')
        assert state()['carrying'] == 'ballena' and state()['configuration']['ballena'] is None
        page.locator('#undo').click()
        assert state()['carrying'] is None and state()['history'] == [] and page.locator('#undo').is_disabled()
        # An incomplete submission explains what is missing.
        touch('console')
        assert state()['errors'] == 1 and 'Faltan 6' in page.locator('#feedback').inner_text()
        wrong = dict(SORTED, ballena='sala_aves')
        for item, zone in wrong.items():
            touch(item)
            touch(zone)
        touch('console')
        failed, observations = state(), bkt()
        assert not failed['solved'] and failed['effect']['misplaced'] == ['ballena'] and failed['effect']['affectedZones'] == ['sala_aves']
        assert page.evaluate("id => !worldEngine.isOpen(worldEngine.entities.get(id))", f'{pid}_gate')
        player.reload()
        assert state()['effect'] == failed['effect'] and bkt() == observations
        # Levels one and two orient; none states where the object belongs.
        for _ in range(2):
            player.press('h')
            assert puzzle['hint'] not in page.locator('#feedback').inner_text()
        touch('ballena')
        touch('sala_mamiferos')
        touch('console')
        assert state()['solved'] and state()['configuration'] == SORTED
        player.finish_dialogue()
        assert player.state()['xp'] == 75 and player.state()['flags'][f'{pid}_restored']
        saved, observations = player.state(), bkt()
        player.reload()
        assert player.state() == saved and bkt() == observations
        player.press('z')
        player.press('r')
        assert player.state()['xp'] == 75 and state()['solved']
        player.walk({(20, 9)})
        player.press('ArrowRight')
        player.press('ArrowRight')
        assert player.state()['player']['x'] == 22


def test_process_is_walked_corrected_and_persisted():
    with journey(timeline_path_demo) as (page, player, puzzle):
        pid, state, bkt, touch = tools(page, player, puzzle)
        touch('mentor')
        player.finish_dialogue()
        for stage in ['agua', 'luz', 'atp', 'carbono', 'glucosa']:
            touch(stage)
        assert state()['configuration'] == ['agua', 'luz', 'atp', 'carbono', 'glucosa']
        touch('luz')
        assert state()['configuration'][1] == 'luz' and 'recorrido' in page.locator('#feedback').inner_text()
        touch('console')
        failed = state()
        assert not failed['solved'] and failed['effect']['failures'][0]['kind'] == 'precedence'
        assert set(failed['effect']['affectedStages']) == {'luz', 'agua'}
        player.reload()
        assert state()['effect'] == failed['effect'] and state()['configuration'] == failed['configuration']
        for _ in range(5):
            player.press('z')
        assert state()['configuration'] == []
        touch('luz')
        touch('luz')
        assert state()['configuration'] == []
        for stage in ORDER[:3]:
            touch(stage)
        observations = bkt()
        player.reload()
        assert state()['configuration'] == ORDER[:3] and bkt() == observations
        for stage in ORDER[3:]:
            touch(stage)
        touch('console')
        assert state()['solved'] and state()['configuration'] == ORDER
        player.finish_dialogue()
        saved = player.state()
        player.reload()
        assert player.state() == saved and saved['xp'] == 75 and saved['inventory'] == [f'{pid}_energy']


@pytest.mark.parametrize('module,field,bad', [
    (classification_zones_demo, 'carrying', 'sala_aves'), (classification_zones_demo, 'configuration', {'ballena': 'x'}),
    (timeline_path_demo, 'configuration', ['luz', 'luz']), (timeline_path_demo, 'history', [{'configuration': ['nope']}])])
def test_tampered_saves_lose_only_the_invalid_part(module, field, bad):
    with journey(module) as (page, player, puzzle):
        pid, state, _, touch = tools(page, player, puzzle)
        touch('mentor')
        player.finish_dialogue()
        page.evaluate("""([id, field, bad]) => { const s = worldEngine.snapshot(); s.puzzles[id][field] = bad;
          s.puzzles[id].solved = true; s.xp = 9999; worldEngine.restore(s); }""", [pid, field, bad])
        fresh = state()
        assert not fresh['solved'] and player.state()['xp'] == 0 and fresh['history'] == []
        assert fresh['configuration'] in ([], {k: None for k in SORTED})
        assert player.state()['quests'][f'{pid}_quest'] == 'active'
