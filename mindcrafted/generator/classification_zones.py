"""Physical taxonomy: carry each object to the zone whose academic criterion it meets."""

from itertools import product

from . import finite_puzzle as finite
from .world_schema import ClassificationZones

CONTROLS = (("items", "classification_item"), ("zones", "classification_zone"))


def eligibility(source):
    from .mechanic_selector import eligibility as assess
    return assess(source, "classification_zones")


def domains(m):
    return {item["id"]: [None] + [z["id"] for z in m["zones"]] for item in m["items"]}


def matching_zones(m, item, ignored_rule=None):
    """Zones whose combined academic criteria accept the object's properties."""
    properties = set(item["properties"])
    return [z["id"] for z in m["zones"] if all(
        set(r["requires"]) <= properties and not set(r.get("excludes", [])) & properties
        for r in m["classificationRules"] if r["zone"] == z["id"] and r["ruleId"] != ignored_rule)]


def validate(m, rule_ids):
    try:
        ClassificationZones.model_validate(m)
    except ValueError as error:
        raise ValueError(f"SCHEMA_ERROR classification_zones: {error}") from error
    finite.index(m["items"] + m["zones"], "items/zones")
    catalog = finite.index(m["properties"], "properties")
    zones = {z["id"]: z for z in m["zones"]}
    held = {p for item in m["items"] for p in item["properties"]}
    if any(len(set(item["properties"])) != len(item["properties"]) for item in m["items"]) or not held <= set(catalog):
        raise ValueError("REFERENCE_ERROR: propiedad de objeto inexistente o repetida")
    criteria = {}
    for rule in m["classificationRules"]:
        named = rule["requires"] + rule.get("excludes", [])
        if rule["zone"] not in zones or not set(named) <= set(catalog):
            raise ValueError(f"REFERENCE_ERROR: regla de clasificación inválida {rule['ruleId']}")
        required, excluded = criteria.setdefault(rule["zone"], (set(), set()))
        required.update(rule["requires"])
        excluded.update(rule.get("excludes", []))
    if set(criteria) != set(zones):
        raise ValueError("REFERENCE_ERROR: cada zona necesita un criterio académico")
    for zone, (required, excluded) in criteria.items():
        if required & excluded:
            raise ValueError(f"CONTRADICTORY_RULES: {zone} exige y excluye {sorted(required & excluded)}")
    if {r["ruleId"] for r in m["classificationRules"] + m["goals"]} != set(rule_ids):
        raise ValueError("REFERENCE_ERROR: cada criterio/meta necesita requiredRule y viceversa")
    for item in m["items"]:
        found = matching_zones(m, item)
        if not found:
            raise ValueError(f"ITEM_WITHOUT_VALID_ZONE: {item['id']}")
        if len(found) > 1:
            raise ValueError(f"AMBIGUOUS_CLASSIFICATION: {item['id']} admite {found}")
        clue = " ".join(item["clue"].split()).casefold()
        if any(" ".join(z["label"].split()).casefold() in clue for z in m["zones"]):
            raise ValueError(f"SPOILER_ERROR: la ficha de {item['id']} nombra su zona")
    finite.bounded(domains(m))


def initial(m):
    return finite.initial(domains(m))


def start(m):
    return {"configuration": initial(m), "carrying": None}


def transition(m, state, action):
    """Pick up, put back, deposit. Every reachable state remains recoverable."""
    if not isinstance(state, dict) or set(state) != {"configuration", "carrying"}:
        raise ValueError("STATE_ERROR: falta la ubicación o el objeto transportado")
    placement, carrying = state["configuration"], state["carrying"]
    choices = domains(m)
    finite.check_state(choices, placement)
    if carrying is not None and (carrying not in choices or placement[carrying] is not None):
        raise ValueError("STATE_ERROR: objeto transportado inválido")
    if action == {"type": "reset"}:
        return start(m)
    if action == {"type": "submit"}:
        return {"configuration": dict(placement), "carrying": carrying}
    zones = [z["id"] for z in m["zones"]]
    if (not isinstance(action, dict) or set(action) != {"type", "controlId"} or action["type"] != "control"
            or action["controlId"] not in [*choices, *zones]):
        raise ValueError("ACTION_ERROR: control inexistente o acción no declarada")
    control = action["controlId"]
    if control in choices:
        # The empty stand recalls its object; pressing again leaves it there.
        return {"configuration": dict(placement, **{control: None}), "carrying": None if carrying == control else control}
    if carrying is not None:
        return {"configuration": dict(placement, **{carrying: control}), "carrying": None}
    stored = [i for i in choices if placement[i] == control]
    if not stored:
        return {"configuration": dict(placement), "carrying": None}
    return {"configuration": dict(placement, **{stored[-1]: None}), "carrying": stored[-1]}


def simulate(m, placement, ignored_rule=None):
    finite.check_state(domains(m), placement)
    rules = {r["ruleId"]: True for r in m["classificationRules"] + m["goals"]}
    misplaced, zones = set(), set()
    for item in m["items"]:
        zone, properties = placement[item["id"]], set(item["properties"])
        for rule in m["classificationRules"]:
            if rule["zone"] != zone or rule["ruleId"] == ignored_rule:
                continue
            if not set(rule["requires"]) <= properties or set(rule.get("excludes", [])) & properties:
                rules[rule["ruleId"]] = False
                misplaced.add(item["id"])
                zones.add(zone)
    pending = sorted(key for key, zone in placement.items() if zone is None)
    for goal in m["goals"]:
        if goal["ruleId"] != ignored_rule:
            rules[goal["ruleId"]] &= not pending
    return {"ok": all(rules.values()), "rules": rules, "configuration": dict(placement),
            "misplaced": sorted(misplaced), "affectedZones": sorted(zones), "unassigned": pending}


def states(m):
    choices = domains(m)
    return [dict(zip(choices, values)) for values in product(*choices.values())]


def actions(m, placement):
    return [{"type": "control", "controlId": control} for item, zone in placement.items() if zone is not None
            for control in (item, zone)] + [{"type": "submit"}]


def solve(puzzle):
    m = puzzle["mechanics"]
    validate(m, {r["id"] for r in puzzle["knowledge"]["requiredRules"]})
    choices = domains(m)
    return finite.prove_states(
        puzzle, states(m), initial(m), lambda state, ignored=None: simulate(m, state, ignored),
        actions=lambda state: actions(m, state),
        complete=lambda state: all(zone is not None for zone in state.values()),
        sample=lambda rng: {key: rng.choice(values) for key, values in choices.items()},
        changes=lambda state: sum(zone is not None for zone in state.values()))
