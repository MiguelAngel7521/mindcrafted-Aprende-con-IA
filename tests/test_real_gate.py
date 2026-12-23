"""The live-model gate is ready, bounded and impossible to satisfy with a fixture."""
import asyncio
import json

import pytest

from mindcrafted.generator import real_gate
from mindcrafted.generator.agent_provider import ScriptedProvider
from mindcrafted.generator.agent_tools import Budgets
from mindcrafted.generator.planner_demo import SOURCE
from mindcrafted.generator.provider_response import ProviderError
from test_ai_planner import response

KEYS = ("API_KEY", "OPENROUTER_API_KEY", "OPENROUTER_API_KEY_studio", "GROQ_API_KEY", "OPENAI_API_KEY", "STUDIO_AI_PROVIDER", "STUDIO_AI_BASE_URL", "API_BASE_URL")


@pytest.fixture
def no_credentials(monkeypatch, tmp_path):
    for key in KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(real_gate, "ROOT", tmp_path)


def test_without_credentials_it_stops_before_any_request(no_credentials, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(real_gate, "run_gate", lambda *a, **k: pytest.fail("no se debe generar nada"))
    assert real_gate.main(["--output", str(tmp_path / "gate")]) == 3
    printed = capsys.readouterr().out
    assert "BLOCKED_EXTERNAL" in printed and "APPROVED" not in printed
    assert json.loads((tmp_path / "gate/real-gate.json").read_text())["status"] == "BLOCKED_EXTERNAL"


def test_the_report_never_contains_the_credential(no_credentials, monkeypatch, tmp_path):
    secret = "sk-test-do-not-leak-0001"
    monkeypatch.setenv("API_KEY", secret)
    provider, reason = real_gate.configured_provider()
    assert reason is None and provider.config.provider == "openrouter"

    async def refuse(*args, **kwargs):
        raise ProviderError("PROVIDER_AUTH_ERROR", f"rejected key {secret}")
    monkeypatch.setattr(type(provider), "respond", refuse)
    report = asyncio.run(real_gate.run_gate([SOURCE], provider, tmp_path / "gate", runs=2))
    assert report["status"] == "REJECTED" and report["metrics"]["failures"] == {"PROVIDER_AUTH_ERROR": 2}
    assert all(secret not in path.read_text() for path in (tmp_path / "gate").rglob("*.json"))


def test_a_scripted_provider_completes_but_is_never_an_ai_approval(tmp_path):
    report = asyncio.run(real_gate.run_gate([SOURCE], ScriptedProvider([response()] * 60), tmp_path / "gate", runs=1))
    row = report["runs"][0]
    assert row["failure"] is None, row
    assert report["status"] == row["status"] == "TEST_ONLY" and row["authority"] == "TEST_ONLY_JUDGE"
    assert report["metrics"]["approved"] == 0 and row["regions"] == 3 and len(set(row["mechanics"])) == 2
    package = json.loads(next((tmp_path / "gate").rglob("game.pkg.json")).read_text())
    assert package["developmentDemo"] is True and package["regionQuality"][-1]["approved"] is False


def test_repairs_are_bounded_and_nothing_broken_is_published(tmp_path):
    from copy import deepcopy
    from mindcrafted.generator.planner_demo import plan_fixture
    bad = deepcopy(plan_fixture())
    bad["learningObjectives"][0]["concepts"][0] = "inventado"
    provider = ScriptedProvider([response(bad, always_bad=True)] * 60)
    report = asyncio.run(real_gate.run_gate([SOURCE], provider, tmp_path / "gate", runs=1,
                                            budgets=Budgets(max_tool_calls=100, max_repairs=3, total_timeout=300)))
    row = report["runs"][0]
    assert report["status"] == "REJECTED" and row["failure"] == "REPAIR_BUDGET_EXHAUSTED" and row["repairs"] == 3
    assert not list((tmp_path / "gate").rglob("index.html"))
