"""The shipped adventure: reproducible, honest about its origin and playable to its ending."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import pytest

from mindcrafted import server
from mindcrafted.generator import demo_campaign as demo
from mindcrafted.generator.world import validate_world, world_hash
from mindcrafted.generator.world_campaign import campaign_hash
from mindcrafted.generator.world_continuity import install_continuity_guard
from mindcrafted.generator.world_package import CHECKS
from test_world_native_routing import Player

ROOT = Path(__file__).resolve().parents[1]
READY = "window.worldEngine && document.getElementById('loading').hidden"


@pytest.fixture(scope="module")
def shipped():
    return json.loads(demo.PACKAGE.read_text(encoding="utf-8"))


def test_the_shipped_package_is_exactly_what_the_notes_produce(shipped):
    regions, levels = demo.worlds()
    assert [r["world"] for r in shipped["campaign"]["regions"]] == regions
    assert {v["level"]: v["world"] for v in shipped["campaign"]["regions"][2]["adaptive"]["variants"]} == levels
    assert [r["worldHash"] for r in shipped["campaign"]["regions"]] == [world_hash(w) for w in regions]
    assert shipped["config"]["worldHash"] == campaign_hash(shipped["campaign"])


def test_it_covers_the_promised_experience_without_claiming_an_ai_verdict(shipped):
    worlds = [r["world"] for r in shipped["campaign"]["regions"]]
    kinds = [p["archetype"] for w in worlds for p in w["puzzles"]]
    assert {"classification_zones", "timeline_path", "node_connect", "resource_balance"} <= set(kinds)
    assert len(worlds[-1]["bosses"]) == 1 and len(worlds[-1]["bosses"][0]["phases"]) == 3
    assert {e["label"] for w in worlds for e in w["regions"][0]["entities"] if e["type"] == "npc"} == {"Nilo", "Alma", "Iris", "Bruno"}
    assert shipped["developmentDemo"] is True and shipped["authorship"]["aiJudge"] == "not_run"
    for report in shipped["regionQuality"]:
        assert all(report["checks"][name] is True for name in CHECKS) and not report["errors"]
        assert report["approved"] is False and report.get("judge") in (None, {}, "not_run")
    for world in worlds:
        assert validate_world(world, demo.SOURCE)["ok"]


def test_the_server_offers_it_without_key_or_course(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "COURSES_DIR", tmp_path)
    monkeypatch.setattr(server, "API_KEY", "")
    client = TestClient(server.app)
    page = client.get("/play?demo=1")
    assert page.status_code == 200 and "/engine/world/runtime.js" in page.text
    package = client.get("/api/v2/demo/package")
    assert package.status_code == 200 and package.json()["title"] == demo.TITLE
    assert client.get("/art/forest-oak.png").headers["content-type"] == "image/png"


def test_another_data_folder_keeps_art_fonts_and_the_repository_clean(tmp_path):
    script = """
from fastapi.testclient import TestClient
from mindcrafted import server
client = TestClient(server.app)
for path in ("/play?demo=1", "/art/forest-oak.png", "/assets/fonts/PixelifySans.ttf", "/api/v2/demo/package"):
    assert client.get(path).status_code == 200, path
"""
    registry = (ROOT / "courses.json").read_bytes()
    result = subprocess.run([sys.executable, "-c", script], cwd=ROOT, text=True, capture_output=True, env={**os.environ, "MINDCRAFTED_HOME": str(tmp_path / "datos")})
    assert result.returncode == 0, result.stderr[-2000:]
    assert (tmp_path / "datos/courses").is_dir() and (ROOT / "courses.json").read_bytes() == registry


def test_the_choice_of_irrigation_changes_what_can_be_shared_later(shipped):
    script = """
    const {WorldEngine, timelinePath} = require('./mindcrafted/engine/world/core.js');
    const world = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
    for (const route of ['canal', 'goteo']) {
      const e = new WorldEngine(world), p = e.puzzles.get('sequia');
      e.state.quests[e.quest('sequia').id] = 'active';
      e.assess(p, timelinePath.result(p.mechanics, e.state.puzzles.sequia.configuration = ['alerta', 'embalse', route, 'reparto', 'humedad']));
      const again = new WorldEngine(world); again.restore(e.snapshot());
      out[route] = again.puzzles.get('reserva').mechanics.allocationRules.find(r => r.kind === 'capacity').limits.find(l => l.target === 'manantial').max;
    }
    process.stdout.write(JSON.stringify(out));"""
    result = subprocess.run(["node", "-e", script], input=json.dumps(shipped["campaign"]["regions"][-1]["world"]), text=True, capture_output=True, cwd=ROOT, check=True)
    assert json.loads(result.stdout) == {"canal": 4, "goteo": 5}


@pytest.fixture
def adventure(studio):
    """The live application. Only the test hooks are switched on in the served package."""
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=shutil.which("chromium") or shutil.which("chromium-browser"))
        try:
            def open_page(**options):
                page = browser.new_page(**{"viewport": {"width": 1360, "height": 1050}, "reduced_motion": "reduce", **options})
                page.on("pageerror", lambda error: errors.append(str(error)))

                def expose(route):
                    package = route.fetch().json()
                    package["config"]["debug"] = True
                    route.fulfill(json=package)
                page.route("**/api/v2/demo/package", expose)
                page.goto(studio + "/play?demo=1")
                page.wait_for_function(READY)
                return page
            yield open_page
            assert not errors, errors
        finally:
            browser.close()


def reload(page):
    page.reload()
    page.wait_for_function(READY)
    install_continuity_guard(page)


@pytest.mark.parametrize("struggling", [False, True])
def test_the_whole_adventure_adapts_persists_and_ends(adventure, struggling, tmp_path):
    page = adventure()
    assert page.locator("#menu").is_visible() and page.locator("#restart").is_hidden()
    install_continuity_guard(page)
    # The clock of an open puzzle keeps running between two readings; everything else must match.
    campaign = lambda: json.loads(page.evaluate("JSON.stringify(__MINDCRAFTED_TEST__.getCampaign(), (key, value) => key === 'elapsed' ? undefined : value)"))
    bkt = lambda: page.evaluate("__MINDCRAFTED_TEST__.getBKT()")
    for index in range(4):
        if index:
            page.evaluate("__WORLD_CONTINUITY__.enterRegion()")
        assert campaign()["currentRegion"] == index
        world = page.evaluate("worldEngine.spec")
        player, helped = Player(page, world), set()
        if index == 2:
            decision = page.evaluate("worldEngine.difficultyDecision")
            assert decision["selectedDifficulty"] == ("EASY" if struggling else "HARD"), decision
            frozen = campaign()
            reload(page)
            assert campaign() == frozen and page.evaluate("worldEngine.spec") == world
        for action in validate_world(world, demo.SOURCE)["walkthrough"]:
            if action["type"] == "move":
                page.keyboard.press("Arrow" + action["direction"].capitalize())
                continue
            page.keyboard.press("e")
            ready = next((p for p in world["puzzles"] if p["id"] in ("fichas", "vitrina") and p["id"] not in helped
                          and page.evaluate("id => worldEngine.active(id) && !worldEngine.state.dialogue", p["id"])), None)
            if struggling and ready:  # Two wrong checks, two hints and a retry before solving it.
                pid = ready["id"]
                helped.add(pid)
                origin = player.state()["player"]
                player.approach(pid + "_console")
                for key in "eehhr":
                    page.keyboard.press(key)
                assert ready["hint"] not in page.locator("#feedback").inner_text()
                state = player.state()["puzzles"][pid]
                assert (state["errors"], state["hintsUsed"], state["restarts"], state["solved"]) == (2, 2, 1, False)
                before = campaign(), bkt()
                reload(page)
                assert (campaign(), bkt()) == before
                player.approach(pid + "_mentor")
                page.keyboard.press("e")
                assert "sin perder" in page.locator("#dialogue-text").inner_text()
                player.finish_dialogue()
                player.walk({(origin["x"], origin["y"])})
        page.evaluate("__WORLD_CONTINUITY__.check({pixels: true})") if index == 3 else None
        page.screenshot(path=str(tmp_path / f"zona-{index + 1}.png"), full_page=True)
    ending = page.locator("#completion")
    assert ending.is_visible() and demo.TITLE in ending.inner_text() and "Ahí está. Ha vuelto." in ending.inner_text()
    assert page.locator("#memories li").count() == 9 and page.locator("canvas").count() == 1
    final, learned = campaign(), bkt()
    assert all(r["state"]["completed"] for r in final["regions"])
    page.reload()
    page.wait_for_function(READY)
    assert campaign() == final and bkt() == learned and ending.is_visible() and page.locator("#menu").is_hidden()
    page.locator("#again").click()
    page.wait_for_function(READY + " && !document.getElementById('menu').hidden")
    assert campaign()["currentRegion"] == 0 and bkt()["records"] == [] and not any(p["solved"] for p in campaign()["regions"][0]["state"]["puzzles"].values())


def test_menu_pause_and_new_game_never_lose_progress_by_accident(adventure):
    page = adventure()
    position = lambda: page.evaluate("worldEngine.state.player.x")
    page.locator("#start").press("Enter")
    assert page.locator("#menu").is_hidden() and page.evaluate("document.activeElement.id") == "stage"
    page.keyboard.press("ArrowRight")
    page.keyboard.press("e")
    introduction = page.locator("#dialogue-text").inner_text()
    assert introduction == page.evaluate("worldEngine.spec.puzzles[0].introduction")
    page.keyboard.press("e")
    here = position()
    page.keyboard.press("Escape")
    assert page.locator("#menu").is_visible() and "En pausa" in page.locator("#menu").inner_text()
    for key in ("ArrowLeft", "e", "r"):
        page.keyboard.press(key)
    assert position() == here and page.locator("#menu").is_visible()
    page.locator("#restart").click()
    assert "No se puede deshacer" in page.locator("#restart-confirm").inner_text()
    page.locator("#restart-no").click()
    page.keyboard.press("Escape")
    assert page.locator("#menu").is_hidden() and position() == here
    page.reload()
    page.wait_for_function(READY)
    assert page.locator("#start").inner_text() == "Continuar" and position() == here
    assert page.evaluate("Object.values(worldEngine.state.quests)[0]") == "active"
    page.locator("#restart").click()
    page.locator("#restart-yes").click()
    page.wait_for_function(READY + " && document.getElementById('start').textContent === 'Comenzar'")
    assert position() == 2 and page.evaluate("Object.keys(worldEngine.state.completedDialogues).length") == 0


def test_a_phone_can_play_with_touch_only(adventure):
    page = adventure(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#start").tap()
    page.get_by_role("button", name="Mover derecha").tap()
    page.locator("#interact").tap()
    assert page.locator("#dialogue").is_visible()
    page.locator("#advance").tap()
    assert page.locator("#dialogue").is_hidden() and page.evaluate("worldEngine.active('fichas')")
    page.locator("#hint").tap()
    assert page.evaluate("worldEngine.state.puzzles.fichas.hintsUsed") == 1
    small = page.evaluate("[...document.querySelectorAll('button')].filter(b => b.offsetParent && b.getBoundingClientRect().height < 38).map(b => b.id)")
    assert small == []


def test_a_damaged_save_or_package_never_breaks_the_start(adventure, monkeypatch, tmp_path):
    page = adventure()
    page.evaluate("for (const key of Object.keys(localStorage)) localStorage.setItem(key, '{broken')")
    page.evaluate("Object.keys(localStorage).forEach(key => key)")
    page.evaluate("window.addEventListener('pagehide', event => event.stopImmediatePropagation(), true)")
    page.goto("about:blank")
    page.go_back()
    page.wait_for_function(READY)
    assert page.evaluate("worldEngine.state.player.x") == 2
    broken = deepcopy(json.loads(demo.PACKAGE.read_text(encoding="utf-8")))
    broken["campaign"]["title"] = "Alterada"
    (tmp_path / "x.json").write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(server.HTTPException) as rejected:
        server._read_campaign_package("demo_bosque", tmp_path / "x.json")
    assert rejected.value.status_code == 500 and "Hash" not in str(rejected.value.detail)
