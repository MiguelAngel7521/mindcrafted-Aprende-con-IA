"""Causal processes walked in order: checkpoints, optional branches and prerequisites."""

from itertools import permutations

from . import finite_puzzle as finite
from .world_schema import TimelinePath

CONTROLS = (("stages", "timeline_stage"),)


def eligibility(source):
    from .mechanic_selector import eligibility as assess
    return assess(source, "timeline_path")


def _dependencies(m):
    """Directed (earlier, later) pairs asserted by the academic rules."""
    pairs = [(r["before"], r["after"]) for r in m["timelineRules"] if r["kind"] == "precedence"]
    return pairs + [(earlier, r["stage"]) for r in m["timelineRules"] if r["kind"] == "prerequisite"
                    for earlier in r["requires"]]


def _cycle(ids, pairs):
    remaining = set(ids)
    while remaining:
        free = {s for s in remaining if not any(b == s and a in remaining for a, b in pairs)}
        if not free:
            return sorted(remaining)
        remaining -= free
    return []


def states(m):
    ids = [s["id"] for s in m["stages"]]
    return [list(path) for size in range(len(ids) + 1) for path in permutations(ids, size)]


def validate(m, rule_ids):
    try:
        TimelinePath.model_validate(m)
    except ValueError as error:
        raise ValueError(f"SCHEMA_ERROR timeline_path: {error}") from error
    stages = finite.index(m["stages"], "stages")
    for rule in m["timelineRules"]:
        if rule["kind"] == "precedence":
            named = [rule["before"], rule["after"]]
        elif rule["kind"] == "prerequisite":
            named = [rule["stage"], *rule["requires"]]
        else:
            named = rule.get("stages", [])
        missing = sorted(set(named) - set(stages))
        if missing:
            raise ValueError(f"MISSING_PREREQUISITE: {rule['ruleId']} necesita etapas inexistentes {missing}")
        if len(set(named)) != len(named):
            raise ValueError(f"CYCLIC_SEQUENCE: {rule['ruleId']} relaciona una etapa consigo misma")
        if rule["kind"] == "one_of" and any(not stages[s].get("optional") for s in named):
            raise ValueError(f"REFERENCE_ERROR: las alternativas de {rule['ruleId']} deben ser opcionales")
    cycle = _cycle(stages, _dependencies(m))
    if cycle:
        raise ValueError(f"CYCLIC_SEQUENCE: {cycle}")
    required = [s["id"] for s in m["stages"] if not s.get("optional")]
    goal = m["goals"][0]
    if set(goal["stages"]) != set(required) or len(goal["stages"]) != len(required):
        raise ValueError("REFERENCE_ERROR: la meta debe enumerar exactamente las etapas obligatorias")
    if {r["ruleId"] for r in m["timelineRules"] + m["goals"]} != set(rule_ids):
        raise ValueError("REFERENCE_ERROR: cada restricción/meta necesita requiredRule y viceversa")
    paths = states(m)
    if len(paths) > finite.MAX_STATES:
        raise ValueError(f"SOLUTION_BOUNDS_ERROR: máximo {finite.MAX_STATES} estados")
    # A stage is reachable when it can appear without breaking order, needs or branches.
    structural = [r["ruleId"] for r in m["timelineRules"] if r["kind"] in ("precedence", "prerequisite")]
    branches = [set(r["stages"]) for r in m["timelineRules"] if r["kind"] == "one_of"]
    reachable = set()
    for path in paths:
        if reachable >= set(path) or any(len(b & set(path)) > 1 for b in branches):
            continue
        rules = simulate(m, path)["rules"]
        if all(rules[r] for r in structural):
            reachable.update(path)
    if reachable != set(stages):
        raise ValueError(f"UNREACHABLE_STAGE: {sorted(set(stages) - reachable)}")
    if goal["order"] == "strict":
        orders = {tuple(s for s in path if s in set(required)) for path in paths if simulate(m, path)["ok"]}
        if len(orders) > 1:
            raise ValueError(f"AMBIGUOUS_REQUIRED_ORDER: el material admite {len(orders)} órdenes")


def initial(m):
    return []


def check_state(m, path):
    ids = {s["id"] for s in m["stages"]}
    if (not isinstance(path, list) or any(not isinstance(s, str) for s in path)
            or len(set(path)) != len(path) or not set(path) <= ids):
        raise ValueError("STATE_ERROR: recorrido con etapas desconocidas o repetidas")


def transition(m, path, action):
    """Append a checkpoint, or step back from the last one."""
    check_state(m, path)
    if action == {"type": "reset"}:
        return []
    if action == {"type": "submit"}:
        return list(path)
    if (not isinstance(action, dict) or set(action) != {"type", "controlId"} or action["type"] != "control"
            or action["controlId"] not in {s["id"] for s in m["stages"]}):
        raise ValueError("ACTION_ERROR: control inexistente o acción no declarada")
    stage = action["controlId"]
    if stage not in path:
        return [*path, stage]
    return list(path[:-1]) if path[-1] == stage else list(path)


def simulate(m, path, ignored_rule=None):
    check_state(m, path)
    rules = {r["ruleId"]: True for r in m["timelineRules"] + m["goals"]}
    position = {stage: i for i, stage in enumerate(path)}
    duration = sum(s.get("duration", 1) for s in m["stages"] if s["id"] in position)
    failures, affected = [], set()
    for rule in m["timelineRules"] + m["goals"]:
        if rule["ruleId"] == ignored_rule:
            continue
        kind = rule["kind"]
        if kind == "precedence":
            involved = [rule["before"], rule["after"]]
            ok = not (set(involved) <= set(position) and position[rule["before"]] > position[rule["after"]])
        elif kind == "prerequisite":
            involved = [rule["stage"], *rule["requires"]]
            ok = rule["stage"] not in position or all(
                s in position and position[s] < position[rule["stage"]] for s in rule["requires"])
        elif kind == "one_of":
            involved = list(rule["stages"])
            ok = sum(s in position for s in involved) == 1
        elif kind == "duration":
            involved = [s["id"] for s in m["stages"] if s["id"] in position]
            ok = duration <= rule["max"]
        else:
            involved = [s for s in rule["stages"] if s not in position]
            ok = not involved
        rules[rule["ruleId"]] &= ok
        if not ok:
            affected.update(involved)
            failures.append({"kind": kind, "ruleId": rule["ruleId"], "stages": involved})
    return {"ok": all(rules.values()), "rules": rules, "configuration": list(path), "failures": failures,
            "affectedStages": sorted(affected), "duration": duration}


def actions(m, path):
    return [{"type": "control", "controlId": stage} for stage in path] + [{"type": "submit"}]


def solve(puzzle):
    m = puzzle["mechanics"]
    validate(m, {r["id"] for r in puzzle["knowledge"]["requiredRules"]})
    ids = [s["id"] for s in m["stages"]]
    required = set(m["goals"][0]["stages"])
    return finite.prove_states(
        puzzle, states(m), [], lambda state, ignored=None: simulate(m, state, ignored),
        actions=lambda path: actions(m, path), complete=lambda path: required <= set(path),
        sample=lambda rng: rng.sample(ids, rng.randint(1, len(ids))), changes=len)
