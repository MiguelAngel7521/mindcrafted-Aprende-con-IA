"""Negative tests: secrets, untrusted addresses, paths and damaged data stay contained."""
import json
from pathlib import Path
import re
import subprocess

from fastapi.testclient import TestClient
import httpx
import pytest

from mindcrafted import server

ROOT = Path(__file__).resolve().parents[1]
SECRET = "sk-test-never-shown-0002"


@pytest.fixture
def client(monkeypatch, tmp_path):
    for name in ("COURSES_DIR", "JOBS_DIR", "REPORTS_DIR"):
        monkeypatch.setattr(server, name, tmp_path / name)
        (tmp_path / name).mkdir()
    monkeypatch.setattr(server, "REGISTRY", tmp_path / "courses.json")
    monkeypatch.setattr(server, "API_KEY", "")
    return TestClient(server.app)


def provider(monkeypatch, handler):
    monkeypatch.setattr(server, "_get_ai_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def ask(client, **body):
    return client.post("/api/ai-chat", json={"api_key": SECRET, "base_url": "https://provider.test/v1", "model": "m",
                                             "messages": [{"role": "user", "content": "hola"}], **body})


@pytest.mark.parametrize("status,expected", [(401, 401), (402, 402), (403, 403), (404, 404), (429, 429), (400, 502), (500, 502), (302, 502)])
def test_provider_errors_are_explained_without_echoing_their_text(client, monkeypatch, capsys, status, expected):
    provider(monkeypatch, lambda request: httpx.Response(status, text=f"bad key {request.headers['authorization']} internal-host"))
    answer = ask(client)
    assert answer.status_code == expected and SECRET not in answer.text and "internal-host" not in answer.text
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err


@pytest.mark.parametrize("payload", [b"not json", b"{}", b'{"choices": []}', b'{"choices": [{"message": null}]}', b"[]"])
def test_unreadable_answers_and_network_failures_are_controlled(client, monkeypatch, payload):
    provider(monkeypatch, lambda request: httpx.Response(200, content=payload))
    assert ask(client).status_code == 502

    def broken(request):
        raise httpx.ConnectError(f"failed with {SECRET}")
    provider(monkeypatch, broken)
    answer = ask(client)
    assert answer.status_code == 502 and SECRET not in answer.text

    def slow(request):
        raise httpx.ReadTimeout("slow")
    provider(monkeypatch, slow)
    assert ask(client).status_code == 504


@pytest.mark.parametrize("url", ["http://provider.test/v1", "http://8.8.8.8/v1", "http://169.254.169.254/latest", "https://169.254.169.254/",
                                 "http://0.0.0.0/v1", "http://[fe80::1]/v1", "ftp://provider.test", "file:///etc/passwd", "https://user:pw@provider.test", "https://"])
def test_a_key_is_never_sent_to_an_unsafe_address(client, monkeypatch, url):
    provider(monkeypatch, lambda request: pytest.fail("no debe enviarse"))
    assert ask(client, base_url=url).status_code == 400


@pytest.mark.parametrize("url", ["http://localhost:11434/v1", "http://127.0.0.1:1234/v1", "http://192.168.1.20/v1", "https://provider.test/v1/"])
def test_local_models_and_https_providers_are_accepted(url):
    assert server._validate_ai_base_url(url) == url.rstrip("/")


@pytest.mark.parametrize("messages", ["hola", [], ["hola"], [{"role": "tool", "content": "x"}], [{"role": "user", "content": {"a": 1}}],
                                      [{"role": "user", "content": "x" * 100_001}], [{"role": "user", "content": "x"}] * 21])
def test_malformed_conversations_are_rejected(client, monkeypatch, messages):
    provider(monkeypatch, lambda request: pytest.fail("no debe enviarse"))
    assert ask(client, messages=messages).status_code == 400


def test_public_configuration_never_reveals_the_server_key(client, monkeypatch):
    monkeypatch.setattr(server, "API_KEY", SECRET)
    answer = client.get("/api/config")
    assert answer.json()["has_api_key"] is True and SECRET not in answer.text


@pytest.mark.parametrize("course", ["..", "../secreto", "..%2fsecreto", "%2e%2e%2fsecreto", "a%5c..%5cb", ".git", "a%00b"])
def test_course_identifiers_cannot_leave_their_folder(client, course):
    (server.COURSES_DIR.parent / "secreto").mkdir(exist_ok=True)
    (server.COURSES_DIR.parent / "secreto/course-manifest.json").write_text('{"dato": "privado"}')
    for method, path in (("GET", f"/api/courses/{course}/manifest"), ("GET", f"/api/v2/campaigns/{course}/package"), ("DELETE", f"/api/courses/{course}")):
        answer = client.request(method, path)
        assert answer.status_code in (400, 404, 405, 422), (method, path, answer.status_code)
        assert "privado" not in answer.text
    assert (server.COURSES_DIR.parent / "secreto/course-manifest.json").exists()


def test_damaged_files_do_not_reveal_internals(client):
    folder = server.COURSES_DIR / "roto"
    folder.mkdir()
    (folder / "course-manifest.json").write_text("{broken")
    answer = client.get("/api/courses/roto/manifest")
    assert answer.status_code == 500 and "Expecting" not in answer.text and str(server.COURSES_DIR) not in answer.text


def test_runtime_never_executes_generated_text():
    """No evaluator, dynamic function or HTML sink exists in the code that plays a world."""
    forbidden = re.compile(r"\beval\s*\(|new\s+Function\b|\.innerHTML\s*=|insertAdjacentHTML|document\.write|<iframe|setTimeout\(\s*['\"]")
    files = [*(ROOT / "mindcrafted/engine/world").glob("*.*"), ROOT / "mindcrafted/engine/bkt.js", *(ROOT / "mindcrafted/static").glob("studio.*")]
    assert len(files) > 6
    assert {path.name: forbidden.findall(path.read_text(encoding="utf-8")) for path in files if forbidden.search(path.read_text(encoding="utf-8"))} == {}


def test_tracked_files_contain_no_credentials():
    pattern = r"sk-(or-v1|proj|ant)-[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    found = subprocess.run(["git", "grep", "-lIE", "-e", pattern], cwd=ROOT, text=True, capture_output=True)
    assert found.returncode in (0, 1), found.stderr
    assert found.stdout.split() == []
    tracked = subprocess.run(["git", "ls-files", "--", ".env", "*.env"], cwd=ROOT, text=True, capture_output=True, check=True)
    assert tracked.stdout.split() == []


def test_embedded_packages_cannot_close_their_script_tag():
    """Generated text placed in a standalone page stays data."""
    from mindcrafted.generator.world_package import render_html
    package = json.loads((ROOT / "mindcrafted/demo/bosque.pkg.json").read_text(encoding="utf-8"))
    package["title"] = "</script><script>window.hacked=1</script>"
    page = render_html(package)
    assert "<script>window.hacked" not in page
