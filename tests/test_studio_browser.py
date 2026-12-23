"""The student's path in a real browser: notes, review, creation and the first steps in the world."""
from pathlib import Path
import shutil

import pytest
from playwright.sync_api import expect, sync_playwright

NOTES = Path(__file__).parent / "fixtures/material/apuntes.md"
JARGON = ("QualityGate", "Schema", "schema", "KnowledgeGraph", "blueprint", "archetype", "JSON", "BKT", "solver")


@pytest.fixture
def page():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=shutil.which("chromium") or shutil.which("chromium-browser"))
        page = browser.new_page(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
        page.set_default_timeout(15000)
        yield page
        browser.close()


def test_notes_become_a_playable_adventure_without_an_ai_key(studio, page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(studio)
    page.locator("#review").click()
    expect(page.locator("#file-status")).to_contain_text("Primero sube un archivo")
    page.set_input_files("#file", {"name": "tesis.docx", "mimeType": "application/octet-stream", "buffer": b"x"})
    expect(page.locator("#file-status")).to_contain_text("Usa PDF")
    page.set_input_files("#file", str(NOTES))
    expect(page.locator("#file-status")).to_contain_text("apuntes.md")
    page.locator("#review").click()
    expect(page.locator("#h-review")).to_be_focused()
    expect(page.locator("#review-summary")).to_contain_text("3 retos en 2 lugares")
    page.get_by_text("Ver de dónde sale").first.click()
    expect(page.locator("#review-goals blockquote").first).to_contain_text("La encina es un productor")
    assert not [word for word in JARGON if word in page.locator("body").inner_text()]
    page.locator("#title").fill("Mi bosque")
    page.locator("#create").click()
    play = page.get_by_role("link", name="Entrar en el mundo")
    expect(play).to_be_visible(timeout=90000)
    expect(page.locator("#build-status")).to_contain_text("3 lugares y 6 retos, con una gran prueba al final")
    play.click()
    page.wait_for_function("document.getElementById('loading')?.hidden")
    assert page.locator("canvas").count() == 1 and page.locator("iframe").count() == 0
    page.goto(studio)
    page.locator("#tab-library").click()
    expect(page.locator("#library")).to_contain_text("Mi bosque")
    page.on("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Eliminar Mi bosque").click()
    expect(page.locator("#library")).to_contain_text("Todavía no has creado ninguna")
    assert not errors, errors


def test_material_without_structure_explains_what_is_missing(studio, page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(studio)
    page.locator("#notes").fill("La tarde cae despacio sobre el río. Nadie recuerda ya la canción que cantaban los barcos al volver a casa.")
    page.locator("#review").click()
    expect(page.locator("#review-summary")).to_contain_text("Todavía no hay suficiente")
    expect(page.locator("#review-limits")).to_contain_text("un proceso de cuatro pasos")
    expect(page.locator("#create")).to_be_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
