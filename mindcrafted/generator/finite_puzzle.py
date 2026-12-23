"""Small finite-domain proofs shared by deterministic selector mechanisms."""
from itertools import product
from math import prod
import random

MAX_STATES = 4096
RANDOM_SEED = 20260915
RANDOM_TRIALS = 256


def index(items, label):
    ids = [item["id"] for item in items]
    if len(ids) != len(set(ids)) or set(ids) & {"constructor", "prototype", "__proto__"}:
        raise ValueError(f"REFERENCE_ERROR: IDs duplicados o reservados en {label}")
    return {item["id"]: item for item in items}


def bounded(domains):
    if prod(map(len, domains.values())) > MAX_STATES:
        raise ValueError(f"SOLUTION_BOUNDS_ERROR: máximo {MAX_STATES} estados")


def initial(domains):
    return {key: values[0] for key, values in domains.items()}


def check_state(domains, state):
    if (not isinstance(state, dict) or set(state) != set(domains)
            or any(not any(type(value) is type(option) and value == option for option in domains[key])
                   for key, value in state.items())):
        raise ValueError("STATE_ERROR: configuración incompleta, desconocida o fuera del dominio")


def transition(domains, state, action):
    check_state(domains, state)
    if action == {"type": "reset"}:
        return initial(domains)
    if action == {"type": "submit"}:
        return dict(state)
    if (not isinstance(action, dict) or set(action) != {"type", "controlId"}
            or action["type"] != "control" or not isinstance(action["controlId"], str)
            or action["controlId"] not in domains):
        raise ValueError("ACTION_ERROR: control inexistente o acción no declarada")
    control = action["controlId"]
    choices = domains[control]
    return dict(state, **{control: choices[(choices.index(state[control]) + 1) % len(choices)]})


def states(domains):
    return [dict(zip(domains, values)) for values in product(*domains.values())]


def actions(domains, state):
    """Selector controls advance one option per interaction."""
    return [{"type": "control", "controlId": key} for key, value in state.items()
            for _ in range(domains[key].index(value))] + [{"type": "submit"}]


def prove(puzzle, domains, simulate):
    """Selector mechanisms: enumerate the product of every control domain."""
    bounded(domains)
    # Empty slots/unassigned loads must not artificially depress random success.
    return prove_states(puzzle, states(domains), initial(domains), simulate,
                        actions=lambda state: actions(domains, state),
                        complete=lambda state: all(v is not None for v in state.values()),
                        sample=lambda rng: {k: rng.choice(v) for k, v in domains.items()},
                        changes=lambda state: sum(state[k] != v[0] for k, v in domains.items()))


def prove_states(puzzle, candidates, start, simulate, *, actions, complete, sample, changes):
    """Exhaust a finite state set and demonstrate a counterexample for each removed rule."""
    valid, witnesses = [], {}
    rule_ids = {r["id"] for r in puzzle["knowledge"]["requiredRules"]}
    for state in candidates:
        result = simulate(state)
        if result["ok"]:
            valid.append(state)
        else:
            failed = [key for key, ok in result["rules"].items() if not ok]
            if len(failed) == 1 and simulate(state, failed[0])["ok"]:
                witnesses.setdefault(failed[0], state)
    kind = puzzle["mechanics"]["archetype"]
    if not valid:
        raise ValueError(f"UNSOLVABLE {kind}: no existe configuración válida")
    if start in valid:
        raise ValueError(f"EDUCATIONAL_COUPLING_ERROR {kind}: comienza resuelto")
    if rule_ids - witnesses.keys():
        raise ValueError(f"EDUCATIONAL_COUPLING_ERROR {kind}: reglas prescindibles {sorted(rule_ids - witnesses.keys())}")
    finished = [s for s in candidates if complete(s)]
    chance = max(len(valid) / len(candidates), sum(s in valid for s in finished) / max(1, len(finished)))
    if chance > puzzle.get("difficulty", {}).get("randomSuccessProbabilityMax", .1):
        raise ValueError(f"RANDOM_SUCCESS_ERROR {kind}: {chance:.4f}")
    valid.sort(key=lambda state: len(actions(state)))
    solution = valid[0]
    steps = actions(solution)
    difficulty = puzzle.get("difficulty")
    if difficulty and not difficulty["minSolutionSteps"] <= len(steps) <= difficulty["maxSolutionSteps"]:
        raise ValueError(f"DIFFICULTY_ERROR {kind}: solución fuera del límite de pasos")
    rng = random.Random(RANDOM_SEED)
    wins = sum(simulate(sample(rng))["ok"] for _ in range(RANDOM_TRIALS))
    return {"actions": steps, "steps": len(steps), "solution": solution, "solutionCount": len(valid),
            "alternativeSolutions": valid[1:4], "evaluatedStates": len(candidates),
            "minChanges": min(changes(s) for s in valid),
            "ablationWitnesses": witnesses, "recoverable": True,
            "randomSuccessProbability": chance, "randomSuccessRate": wins / RANDOM_TRIALS,
            "randomTrials": RANDOM_TRIALS, "randomSeed": RANDOM_SEED}
