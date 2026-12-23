import pytest

from mindcrafted.generator.world import compile_world
from mindcrafted.generator.world_demo import SOURCE, demo_blueprint


@pytest.fixture(scope="session")
def compiled_world():
    return compile_world(demo_blueprint(("route_network", "switch_sequence", "push_blocks")), SOURCE)


@pytest.fixture
def world_spec(compiled_world):
    from copy import deepcopy
    return deepcopy(compiled_world)


@pytest.fixture
def studio(monkeypatch, tmp_path):
    """The real application on a free local port, with isolated data and no AI key."""
    import threading
    import time

    import uvicorn

    from mindcrafted import server
    for name in ("COURSES_DIR", "JOBS_DIR", "REPORTS_DIR"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(server, name, tmp_path / name)
    monkeypatch.setattr(server, "REGISTRY", tmp_path / "courses.json")
    monkeypatch.setattr(server, "API_KEY", "")
    app = uvicorn.Server(uvicorn.Config(server.app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=app.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not app.started and time.monotonic() < deadline:
        time.sleep(.02)
    assert app.started, "El servidor de prueba no arrancó"
    yield f"http://127.0.0.1:{app.servers[0].sockets[0].getsockname()[1]}"
    app.should_exit = True
    thread.join(timeout=10)
