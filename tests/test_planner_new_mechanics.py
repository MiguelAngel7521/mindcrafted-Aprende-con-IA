"""The guarded planner can plan, practise and combine the two newest mechanics."""
import asyncio
from copy import deepcopy

import pytest

from mindcrafted.generator import classification_zones_demo, timeline_path_demo
from mindcrafted.generator.agent_provider import ScriptedProvider
from mindcrafted.generator.ai_planner import CampaignPlanner
from mindcrafted.generator.campaign_plan import validate_plan, validate_realization
from mindcrafted.generator.knowledge_features import build_structure_graph, normalized
from test_ai_planner import JUDGE
from test_boss_new_archetypes import sequential

BOSS, SOURCE = sequential()
WORLDS = [classification_zones_demo.blueprint(), timeline_path_demo.blueprint()]


def plan():
    graph, objectives, regions = build_structure_graph(SOURCE), [], []
    for index, (world, intent, stage) in enumerate(zip(WORLDS, ("classify", "order"), ("introduce", "apply"))):
        puzzle = world["puzzles"][0]
        cited = [normalized(r["evidence"]) for r in puzzle["knowledge"]["requiredRules"]]
        relations = [r for r in graph["relations"] if any(normalized(r["evidence"]["quote"]) in quote for quote in cited)]
        objectives.append({"id": f"objective_{index}", "text": puzzle["objective"], "concepts": sorted({r[k] for r in relations for k in ("subject", "object")}),
                           "relations": [r["id"] for r in relations], "evidence": [{"relationId": r["id"], **r["evidence"]} for r in relations],
                           "prerequisites": [f"objective_{index - 1}"] if index else [], "expectedMastery": .6 + index * .2, "difficulty": stage, "intent": intent})
        regions.append({"id": f"region_{index}", "narrativeTitle": world["title"], "objectives": [f"objective_{index}"],
                        "prerequisites": [f"region_{index - 1}"] if index else [],
                        "quests": [{"id": f"quest_{index}", "objectiveId": f"objective_{index}", "puzzleId": puzzle["id"], "narrativeProblem": world["introduction"],
                                    "consequence": "open_route", "mechanic": puzzle["mechanics"]["archetype"]}]})
    return {"schemaVersion": 1, "id": "naturaleza", "narrativeTitle": "El jardín dormido", "learningObjectives": objectives, "regions": regions,
            "difficultyCurve": ["introduce", "apply"], "bossPlan": {"afterRegion": "region_1", "difficulty": "boss", "phases": [
                {"objectiveId": f"objective_{i}", "mechanic": w["puzzles"][0]["mechanics"]["archetype"]} for i, w in enumerate(WORLDS)]}}


def reply(request):
    if "tool" not in request:
        return JUDGE
    tool, arguments = request["tool"], {}
    if tool == "plan_campaign":
        arguments = {"plan": plan()}
    elif tool == "select_mechanic":
        index = int(request["planBinding"]["regionId"][-1])
        objective = plan()["learningObjectives"][index]
        arguments = {"objectiveId": objective["id"], "text": objective["text"], "relationIds": objective["relations"], "intent": objective["intent"], "mode": "AUTO"}
    elif tool == "design_world":
        index = int(request["planBinding"]["regionId"][-1])
        arguments = {"objectiveId": f"objective_{index}", "blueprint": deepcopy(WORLDS[index])}
    elif tool == "design_boss":
        arguments = {"blueprint": deepcopy(BOSS)}
    return {"tool": tool, "arguments": arguments, "step": request["step"], "generationId": request["generationId"]}


def test_plan_binds_each_objective_to_its_mechanic():
    assert [q.mechanic for r in validate_plan(plan(), SOURCE).regions for q in r.quests] == ["classification_zones", "timeline_path"]
    for index, world in enumerate(WORLDS):
        assert validate_realization(plan(), SOURCE, deepcopy(world), f"region_{index}")
    wrong = plan()
    wrong["regions"][0]["quests"][0]["mechanic"] = "timeline_path"
    with pytest.raises(ValueError, match="INELIGIBLE_OR_LOWER_FIT_MECHANIC"):
        validate_plan(wrong, SOURCE)


def test_complete_agent_campaign_passes_every_gate():
    planner = CampaignPlanner(SOURCE, ScriptedProvider([reply] * 40))
    package = asyncio.run(planner.run())
    worlds = [r["world"] for r in package["campaign"]["regions"]]
    assert [[p["archetype"] for p in w["puzzles"]] for w in worlds] == [["classification_zones"], ["timeline_path"], ["classification_zones", "timeline_path"]]
    assert all(q["checks"]["e2e"] and not q["errors"] and q["approved"] is False for q in package["regionQuality"])
